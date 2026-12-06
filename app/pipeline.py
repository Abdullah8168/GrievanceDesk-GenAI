"""End-to-end workflows: new complaint, complainant reply, sensitive path, staff actions, resolution."""
import threading
import traceback

from . import agent, classifier, config, db, lifecycle, linking, observability, rag
from .emailer import send_email

PROCESS_LOCK = threading.Lock()   # SQLite + sequential processing keeps duplicate linking consistent


# ------------------------------------------------------------------------------------------------ triage
def _apply_triage(cid: int, text: str, keep_sensitive: bool = False) -> dict:
    t, meta = classifier.triage(text)
    c = db.get_complaint(cid)
    sensitive = bool(t.sensitive or (keep_sensitive and c["sensitive"]))
    fields = dict(language=t.language, category=t.category, secondary_categories=t.secondary_categories,
                  urgency=t.urgency, location=t.location, extracted=t.extracted(), summary=t.summary,
                  sensitive=int(sensitive), sensitivity_reason=t.sensitivity_reason,
                  injection_flag=int(bool(meta.get("injection"))), llm_confidence=t.confidence,
                  keyword_category=meta["keyword_category"], required_missing=classifier.missing_required(t),
                  triage_method=meta["method"], triage_model=meta.get("model"),
                  triage_latency_ms=meta.get("latency_ms"))
    db.update_complaint(cid, **fields)
    db.audit(cid, "llm" if meta["method"] == "llm" else "system", "triaged",
             {**t.model_dump(), **{k: v for k, v in meta.items() if k != "keyword_category"},
              "required_missing": fields["required_missing"]})
    if meta.get("injection"):
        db.audit(cid, "system", "injection_suspected", {"match": meta["injection"]})
    return db.get_complaint(cid)


def _sensitive_path(cid: int) -> None:
    """Confidential handling: no department queue, no linking, no analytics, immediate officer alert."""
    c = db.get_complaint(cid)
    db.execute("DELETE FROM embeddings WHERE complaint_id = ?", (cid,))
    agent.assign(cid, config.SENSITIVE_DEPARTMENT, [], "system", "system",
                 f"confidential path ({c['sensitivity_reason'] or 'sensitive'})", route_mode="sensitive")
    officer = config.departments()[config.SENSITIVE_DEPARTMENT]
    send_email(config.DEPT_EMAIL_OVERRIDE or officer["email"], "CONFIDENTIAL complaint requires immediate attention",
               f"A confidential complaint (urgency {c['urgency']}) was received.\n"
               f"Open it here (restricted access): {config.PUBLIC_BASE_URL}/ticket/{cid}", cid=cid, kind="staff")
    send_email(c["sender_email"], "Complaint received (confidential)",
               f"Dear {c['sender_name'] or 'Student'},\n\nYour complaint has been received (ticket GD-{cid}) and "
               f"has been passed directly to the university's confidential cases officer. Only authorised staff "
               f"can see it.\n\nTrack it here: {agent.tracking_link(c)}\n\nGrievanceDesk", cid=cid)
    db.audit(cid, "system", "confidential_routing", "restricted to sensitive_officer role", public=False)


def _draft(cid: int) -> None:
    c = db.get_complaint(cid)
    dept = c["department"] or c["recommended_department"]
    if c["sensitive"] or not dept:
        return
    try:
        draft, sources, flags, _ = rag.draft_reply(c["full_text"], c["summary"], dept, category=c["category"])
        db.update_complaint(cid, draft_reply=draft.reply, draft_flags=flags,
                            draft_sources=[{**s, "used": s["id"] in draft.citations} for s in sources])
        db.audit(cid, "llm", "reply_drafted", {"citations": draft.citations, "promise_flags": flags,
                                               "no_relevant_source": draft.no_relevant_source})
    except Exception as e:  # noqa: BLE001
        db.audit(cid, "system", "draft_error", str(e)[:300])


def process_new(cid: int) -> None:
    with PROCESS_LOCK, observability.observe("complaint.process", metadata={"complaint_id": cid}):
        try:
            c = _apply_triage(cid, db.get_complaint(cid)["full_text"])
            lifecycle.transition(cid, "TRIAGED", "system", "system")
            if c["sensitive"]:
                _sensitive_path(cid)
                return
            linking.index_complaint(cid)
            links = linking.find_links(cid)
            if links["duplicate_of"]:
                linking.attach_to_issue(cid, links["duplicate_of"], links["duplicate_score"], links["duplicate_reason"])
            linking.record_related(cid, links["related"])
            r = agent.route(cid)
            db.audit(cid, "system", "routing_done", {"method": r["method"], "steps": r.get("steps"),
                                                     "latency_ms": r.get("latency_ms")})
            if db.get_complaint(cid)["status"] in {"ASSIGNED", "PENDING_REVIEW"}:
                _draft(cid)
        except Exception as e:  # noqa: BLE001
            db.audit(cid, "system", "processing_error", f"{e}\n{traceback.format_exc()[-1200:]}")


def submit(text: str, source: str = "web", sender_name: str = "", sender_email: str = "", message_id: str = "",
           background: bool = True) -> int:
    cid = db.create_complaint(text.strip(), source, sender_name, sender_email)
    db.add_message(cid, "in", "email" if source == "email" else "portal", text.strip(), sender=sender_email,
                   message_id=message_id)
    if background:
        threading.Thread(target=process_new, args=(cid,), daemon=True).start()
    else:
        process_new(cid)
    return cid


# ------------------------------------------------------------------------------------------------ replies
def process_reply(cid: int, text: str, sender: str = "", message_id: str = "", channel: str = "portal",
                  background: bool = False) -> str:
    """A complainant reply never creates a new ticket. If we were waiting for information, it is merged into the
    complaint and the complaint is re-triaged and re-routed; otherwise the handler is notified."""
    c = db.get_complaint(cid)
    if not c:
        return "unknown complaint"
    trusted = channel == "portal" or (sender and c["sender_email"] and sender.lower() == c["sender_email"].lower())
    db.add_message(cid, "in", channel, text, sender=sender, message_id=message_id)
    db.audit(cid, "complainant", "reply_received", {"channel": channel, "trusted_sender": bool(trusted)}, public=True)
    if not trusted:
        db.audit(cid, "system", "reply_from_unknown_sender", {"sender": sender})
        return "stored (unverified sender)"
    if c["status"] != "AWAITING_INFO":
        if c["department"]:
            send_email(agent.dept_email(c["department"]), "Complainant added information",
                       f"GD-{cid}: {text[:1000]}", cid=cid, kind="staff")
        return "stored"

    def work():
        with PROCESS_LOCK:
            try:
                db.update_complaint(cid, full_text=f"{c['full_text']}\n[Additional information]: {text}")
                lifecycle.transition(cid, "TRIAGED", "complainant", "complainant", "information provided")
                c2 = _apply_triage(cid, db.get_complaint(cid)["full_text"], keep_sensitive=True)
                if c2["sensitive"]:
                    _sensitive_path(cid)
                    return
                linking.index_complaint(cid)
                agent.route(cid)
                if db.get_complaint(cid)["status"] in {"ASSIGNED", "PENDING_REVIEW"}:
                    _draft(cid)
            except Exception as e:  # noqa: BLE001
                db.audit(cid, "system", "processing_error", f"{e}\n{traceback.format_exc()[-1200:]}")

    if background:
        threading.Thread(target=work, daemon=True).start()
    else:
        work()
    return "merged"


def handle_email_reply(cid: int, text: str, sender: str, message_id: str, channel: str = "email") -> None:
    process_reply(cid, text, sender, message_id, channel, background=True)


def handle_email_new(text: str, source: str, sender_name: str, sender_email: str, message_id: str = "") -> int:
    return submit(text, source, sender_name, sender_email, message_id)


# ------------------------------------------------------------------------------------------------ staff actions
def staff_reply(cid: int, user: dict, body: str, acknowledged_flags: bool) -> str | None:
    c = db.get_complaint(cid)
    if c["draft_flags"] and body.strip() == (c["draft_reply"] or "").strip() and not acknowledged_flags:
        return "The draft contains unsupported promises. Edit them or tick the review box before sending."
    flags = rag.promise_guard(body, [s["text"] for s in c["draft_sources"] if s.get("used")])
    if flags and not acknowledged_flags:
        db.update_complaint(cid, draft_flags=flags, draft_reply=body)
        return f"Reply contains {len(flags)} unsupported timeline/commitment(s). Review them and tick the box to send."
    send_email(c["sender_email"], "Update on your complaint", body, cid=cid)
    db.add_message(cid, "out", "portal", body, sender=user["username"], public=True)
    db.audit(cid, user["username"], "reply_sent", {"chars": len(body), "flags_acknowledged": bool(flags)},
             public=True)
    if not c["first_response_at"]:
        db.update_complaint(cid, first_response_at=db.now_iso())
    return None


def resolve(cid: int, user: dict, note: str, whole_issue: bool = False) -> list[int]:
    c = db.get_complaint(cid)
    targets = [cid]
    if whole_issue and c["issue_id"]:
        targets = [m["id"] for m in linking.issue_members(c["issue_id"]) if m["status"] in lifecycle.OPEN_STATES]
        db.execute("UPDATE issues SET status = 'RESOLVED' WHERE id = ?", (c["issue_id"],))
    done = []
    for t in targets:
        m = db.get_complaint(t)
        try:
            if m["status"] == "PENDING_REVIEW":
                continue
            lifecycle.transition(t, "RESOLVED", _role(user), user["username"],
                                 note if t == cid else f"resolved with linked issue (GD-{cid}): {note}")
        except lifecycle.TransitionError:
            if t == cid:
                raise
            continue
        send_email(m["sender_email"], "Your complaint has been marked resolved",
                   f"Dear {m['sender_name'] or 'Student'},\n\n{note or 'The department has marked your complaint '}"
                   f"\n\nIs the problem actually fixed? Please confirm or reopen it on your tracking page:\n"
                   f"{agent.tracking_link(m)}\n\nIf we don't hear from you, it will close automatically.",
                   cid=t)
        done.append(t)
    return done


def _role(user: dict) -> str:
    return user["role"]


def complainant_confirm(token: str, fixed: bool, comment: str = "") -> str:
    c = db.get_by_token(token)
    if not c or c["status"] != "RESOLVED":
        return "This complaint is not waiting for confirmation."
    if comment:
        db.add_message(c["id"], "in", "portal", comment, sender="complainant")
    if fixed:
        lifecycle.transition(c["id"], "CLOSED", "complainant", "complainant", "confirmed fixed")
        return "Thank you. Your complaint is now closed."
    lifecycle.transition(c["id"], "REOPENED", "complainant", "complainant", comment or "problem not fixed")
    if c["department"]:
        send_email(agent.dept_email(c["department"]), "Complaint REOPENED by complainant",
                   f"GD-{c['id']} was reopened: {comment or 'problem not fixed'}", cid=c["id"], kind="staff")
    return "Your complaint has been reopened and sent back to the department."


CORRECTABLE = {"category", "urgency", "location", "department", "sensitive"}


def correct(cid: int, user: dict, field: str, value: str) -> None:
    """Staff correction of an AI output. Stored for accuracy tracking and applied immediately."""
    if field not in CORRECTABLE:
        raise ValueError("field not correctable")
    if field == "department" and user["role"] == "dept_handler":
        raise ValueError("department handlers return wrongly routed cases to the complaint office instead")
    c = db.get_complaint(cid)
    old = c[field]
    if field == "sensitive":
        value = int(value in {"1", "true", "yes", "on"})
    if str(old) == str(value):
        return
    ai_value = old
    prev = db.one("SELECT ai_value FROM corrections WHERE complaint_id = ? AND field = ? ORDER BY id LIMIT 1",
                  (cid, field))
    if prev:   # keep the ORIGINAL AI value when a field is corrected twice
        ai_value = prev["ai_value"]
    db.execute("INSERT INTO corrections (complaint_id, ts, username, field, ai_value, new_value) VALUES (?,?,?,?,?,?)",
               (cid, db.now_iso(), user["username"], field, str(ai_value), str(value)))
    db.audit(cid, user["username"], f"corrected:{field}", {"from": old, "to": value})
    if field == "department":
        if c["status"] in {"ASSIGNED", "IN_PROGRESS", "REOPENED"}:
            agent.assign(cid, value, c["cc_departments"], user["role"], user["username"], "reassigned after correction")
        else:
            db.update_complaint(cid, recommended_department=value)
        return
    db.update_complaint(cid, **{field: value})
    if field == "sensitive" and value == 1:
        db.update_complaint(cid, issue_id=None)
        db.execute("DELETE FROM links WHERE a_id = ? OR b_id = ?", (cid, cid))
        if c["status"] in {"PENDING_REVIEW", "ASSIGNED", "IN_PROGRESS"}:
            agent.assign(cid, config.SENSITIVE_DEPARTMENT, [], "admin", user["username"], "marked sensitive by staff",
                         route_mode="sensitive")
    if field == "category":
        cats = config.categories()
        db.update_complaint(cid, recommended_department=cats.get(value, cats["other"])["department"])
