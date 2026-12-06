"""FastAPI app: public complaint portal + tracking page, staff console (role-based), REST API, analytics, eval."""
import json
import logging
import re
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from . import agent, analytics, auth, config, db, demo, emailer, lifecycle, linking, observability, pipeline, sla

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    config.check_production_settings()
    db.init_db()
    auth.seed_users()
    config.UPLOAD_DIR.mkdir(exist_ok=True)
    sla.start_monitor()
    emailer.start_inbox_poller(pipeline.handle_email_new, pipeline.handle_email_reply)
    demo.seed_in_background()
    log.info("startup: LLM configured=%s (%s); auto-routing=%s; email=%s", config.llm_configured(),
             config.LLM_MODEL, config.AUTO_ROUTE_ENABLED, config.EMAIL_ENABLED)
    log.info("AI tracing: %s", "Langfuse" if observability.enabled() else "off")
    yield
    observability.flush()


app = FastAPI(title="GrievanceDesk", version=config.APP_VERSION, lifespan=lifespan)
templates = Jinja2Templates(directory=str(config.ROOT / "app" / "templates"))
templates.env.globals.update(departments=config.departments, dept_name=agent.dept_name, categories=config.CATEGORIES,
                             urgencies=config.URGENCIES, states=lifecycle.STATES)


@app.exception_handler(HTTPException)
async def http_exc(request: Request, exc: HTTPException):
    if exc.status_code == 303:
        return RedirectResponse(exc.headers["Location"], status_code=303)
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    return templates.TemplateResponse(request, "message.html", {"title": f"Error {exc.status_code}",
                                                                "msg": exc.detail, "user": None},
                                      status_code=exc.status_code)


def render(request: Request, name: str, ctx: dict, user: dict | None = None):
    return templates.TemplateResponse(request, name, {"user": user or auth.current_user(request), **ctx})


async def save_attachments(cid: int, files: list[UploadFile]) -> list[str]:
    errors = []
    for f in files or []:
        if not f or not f.filename:
            continue
        data = await f.read()
        if f.content_type not in config.ALLOWED_UPLOAD_TYPES:
            errors.append(f"{f.filename}: type {f.content_type} not allowed")
            continue
        if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
            errors.append(f"{f.filename}: larger than {config.MAX_UPLOAD_MB} MB")
            continue
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", f.filename)[-80:]
        folder = config.UPLOAD_DIR / str(cid)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{uuid.uuid4().hex[:8]}_{safe}"
        path.write_bytes(data)
        db.execute("INSERT INTO attachments (complaint_id, ts, filename, path, content_type, size) VALUES (?,?,?,?,?,?)",
                   (cid, db.now_iso(), f.filename, str(path), f.content_type, len(data)))
        db.audit(cid, "complainant", "attachment_added", {"file": f.filename, "type": f.content_type}, public=True)
    return errors


# =============================================================== public portal
@app.get("/", response_class=HTMLResponse)
def form_page(request: Request):
    return render(request, "submit.html", {})


@app.post("/submit")
async def submit_form(text: str = Form(...), name: str = Form(""), email: str = Form(""),
                      files: list[UploadFile] = File(default=[])):
    if len(text.strip()) < 5:
        raise HTTPException(400, "Complaint text is too short.")
    cid = db.create_complaint(text.strip(), "web", name.strip(), email.strip())
    db.add_message(cid, "in", "portal", text.strip(), sender=email.strip())
    await save_attachments(cid, files)
    import threading
    threading.Thread(target=pipeline.process_new, args=(cid,), daemon=True).start()
    return RedirectResponse(f"/track/{db.get_complaint(cid)['tracking_token']}?new=1", status_code=303)


def _public_view(c: dict) -> dict:
    hours_left = sla.remaining_hours(c) if c["status"] in lifecycle.ACTIVE_SLA_STATES else None
    return {"c": c, "timeline": db.audit_for(c["id"], public_only=True),
            "messages": db.messages_for(c["id"], public_only=True), "hours_left": hours_left,
            "field_labels": agent.FIELD_LABELS,
            "pending_fields": [f for f in c["asked_fields"] if f in (c["required_missing"] or [])]}


@app.get("/track/{token}", response_class=HTMLResponse)
def track(request: Request, token: str, new: int = 0, msg: str = ""):
    c = db.get_by_token(token)
    if not c:
        raise HTTPException(404, "Tracking link not found.")
    return render(request, "track.html", {**_public_view(c), "new": new, "msg": msg})


@app.post("/track/{token}/reply")
async def track_reply(token: str, text: str = Form(...), files: list[UploadFile] = File(default=[])):
    c = db.get_by_token(token)
    if not c:
        raise HTTPException(404)
    await save_attachments(c["id"], files)
    pipeline.process_reply(c["id"], text.strip(), channel="portal", background=True)
    return RedirectResponse(f"/track/{token}?msg=Thank+you,+your+information+was+added+to+GD-{c['id']}",
                            status_code=303)


@app.post("/track/{token}/confirm")
def track_confirm(token: str, fixed: str = Form(...), comment: str = Form("")):
    msg = pipeline.complainant_confirm(token, fixed == "yes", comment.strip())
    return RedirectResponse(f"/track/{token}?msg={msg.replace(' ', '+')}", status_code=303)


# =============================================================== auth
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: str = ""):
    return render(request, "login.html", {"error": error, "default_demo_passwords": not config.DEMO_PASSWORD})


@app.post("/login")
def login(username: str = Form(...), password: str = Form(...)):
    cookie = auth.login(username.strip(), password)
    if not cookie:
        return RedirectResponse("/login?error=Invalid+username+or+password", status_code=303)
    r = RedirectResponse("/dashboard", status_code=303)
    r.set_cookie(auth.COOKIE, cookie, httponly=True, samesite="lax", max_age=auth.SESSION_SECONDS)
    return r


@app.get("/logout")
def logout():
    r = RedirectResponse("/login", status_code=303)
    r.delete_cookie(auth.COOKIE)
    return r


# =============================================================== staff console
QUEUES = {
    "review": ("Review queue", "status = 'PENDING_REVIEW'"),
    "open": ("Open", "status IN ('ASSIGNED','IN_PROGRESS','REOPENED')"),
    "awaiting": ("Awaiting info", "status = 'AWAITING_INFO'"),
    "overdue": ("Escalated", "sla_level >= 2 AND status IN ('PENDING_REVIEW','ASSIGNED','IN_PROGRESS','REOPENED')"),
    "resolved": ("Resolved / closed", "status IN ('RESOLVED','CLOSED')"),
    "all": ("All", "1=1"),
}


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, queue: str = "", category: str = "", q: str = ""):
    user = auth.require_user(request)
    vis, vparams = auth.visibility_sql(user)
    if not queue:
        queue = "review" if user["role"] in {"complaint_office", "admin"} else "open"
    counts = {k: db.one(f"SELECT COUNT(*) n FROM complaints WHERE ({vis}) AND {w}", vparams)["n"]
              for k, (_, w) in QUEUES.items()}
    where, params = f"({vis}) AND {QUEUES.get(queue, QUEUES['all'])[1]}", list(vparams)
    if category:
        where += " AND category = ?"
        params.append(category)
    if q:
        where += " AND (full_text LIKE ? OR summary LIKE ? OR location LIKE ?)"
        params += [f"%{q}%"] * 3
    rows = db.list_complaints(where, tuple(params), order="CASE urgency WHEN 'critical' THEN 0 WHEN 'high' THEN 1 "
                                                         "WHEN 'medium' THEN 2 ELSE 3 END, id DESC", limit=300)
    return render(request, "dashboard.html", {"rows": rows, "counts": counts, "queues": QUEUES, "queue": queue,
                                              "category": category, "q": q, "llm": config.llm_configured(),
                                              "model": config.LLM_MODEL, "auto": config.AUTO_ROUTE_ENABLED}, user)


def _load(request: Request, cid: int) -> tuple[dict, dict]:
    user = auth.require_user(request)
    c = db.get_complaint(cid)
    if not c:
        raise HTTPException(404, "Complaint not found")
    if not auth.can_view(user, c):
        db.audit(cid, user["username"], "access_denied", {"role": user["role"]})
        raise HTTPException(403, "You do not have access to this complaint.")
    return user, c


@app.get("/ticket/{cid}", response_class=HTMLResponse)
def ticket(request: Request, cid: int, err: str = "", ok: str = ""):
    user, c = _load(request, cid)
    members = [m for m in linking.issue_members(c["issue_id"]) if m["id"] != cid] if c["issue_id"] else []
    return render(request, "ticket.html", {
        "c": c, "audit": db.audit_for(cid), "messages": db.messages_for(cid), "links": linking.links_for(cid),
        "issue_members": members, "attachments": db.query("SELECT * FROM attachments WHERE complaint_id = ?", (cid,)),
        "targets": lifecycle.allowed_targets(c["status"], user["role"]), "err": err, "ok": ok,
        "hours_left": sla.remaining_hours(c), "corrections": db.query(
            "SELECT * FROM corrections WHERE complaint_id = ? ORDER BY id", (cid,))}, user)


def _back(cid: int, err: str = "", ok: str = "") -> RedirectResponse:
    from urllib.parse import quote
    return RedirectResponse(f"/ticket/{cid}?err={quote(err)}&ok={quote(ok)}", status_code=303)


@app.post("/ticket/{cid}/assign")
def ticket_assign(request: Request, cid: int, department: str = Form(...), cc: list[str] = Form(default=[]),
                  note: str = Form("")):
    user, c = _load(request, cid)
    if user["role"] not in lifecycle.OFFICE:
        return _back(cid, "Only the complaint office can assign.")
    if department not in config.departments():
        return _back(cid, "Unknown department.")
    try:
        if c["recommended_department"] and department != c["recommended_department"] and \
                c["status"] == "PENDING_REVIEW":   # staff overrode the AI recommendation -> record a correction
            db.execute("INSERT INTO corrections (complaint_id, ts, username, field, ai_value, new_value) "
                       "VALUES (?,?,?,?,?,?)", (cid, db.now_iso(), user["username"], "department",
                                                 c["recommended_department"], department))
        agent.assign(cid, department, [d for d in cc if d != department], user["role"], user["username"],
                     note or ("confirmed AI recommendation" if department == c["recommended_department"]
                              else "assigned by staff"), route_mode="manual" if c["route_mode"] == "review" else
                     c["route_mode"])
        if c["status"] == "PENDING_REVIEW":
            agent.RoutingTools(cid, actor=user["username"]).send_acknowledgement()
    except lifecycle.TransitionError as e:
        return _back(cid, str(e))
    return _back(cid, ok="Assigned.")


@app.post("/ticket/{cid}/transition")
def ticket_transition(request: Request, cid: int, to: str = Form(...), note: str = Form("")):
    user, c = _load(request, cid)
    try:
        if to == "RESOLVED":
            pipeline.resolve(cid, user, note)
        elif to == "AWAITING_INFO":
            lifecycle.transition(cid, to, user["role"], user["username"], note)
            agent.send_email(c["sender_email"], "Question about your complaint",
                             f"{note}\n\nPlease reply to this email or use your tracking page: "
                             f"{agent.tracking_link(c)}", cid=cid)
            db.add_message(cid, "out", "portal", note, sender=user["username"])
        else:
            lifecycle.transition(cid, to, user["role"], user["username"], note)
    except lifecycle.TransitionError as e:
        return _back(cid, str(e))
    return _back(cid, ok=f"Status changed to {to}.")


@app.post("/ticket/{cid}/resolve-issue")
def ticket_resolve_issue(request: Request, cid: int, note: str = Form("")):
    user, c = _load(request, cid)
    try:
        done = pipeline.resolve(cid, user, note, whole_issue=True)
    except lifecycle.TransitionError as e:
        return _back(cid, str(e))
    return _back(cid, ok=f"Resolved {len(done)} linked complaint(s); each complainant was asked to confirm.")


@app.post("/ticket/{cid}/reply")
def ticket_reply(request: Request, cid: int, body: str = Form(...), ack: str = Form("")):
    user, c = _load(request, cid)
    err = pipeline.staff_reply(cid, user, body.strip(), ack == "on")
    return _back(cid, err or "", "" if err else "Reply sent to complainant.")


@app.post("/ticket/{cid}/correct")
def ticket_correct(request: Request, cid: int, field: str = Form(...), value: str = Form(...)):
    user, c = _load(request, cid)
    try:
        pipeline.correct(cid, user, field, value.strip())
    except (ValueError, lifecycle.TransitionError) as e:
        return _back(cid, str(e))
    return _back(cid, ok=f"Corrected {field}.")


@app.post("/ticket/{cid}/reference")
def ticket_reference(request: Request, cid: int):
    user, c = _load(request, cid)
    if c["status"] not in {"RESOLVED", "CLOSED"} or c["sensitive"]:
        return _back(cid, "Only resolved, non-confidential complaints can be used as reference.")
    db.update_complaint(cid, reference_approved=0 if c["reference_approved"] else 1)
    db.audit(cid, user["username"], "reference_toggled", {"approved": not c["reference_approved"]})
    return _back(cid, ok="Reference setting updated.")


@app.get("/attachments/{aid}")
def attachment(request: Request, aid: int):
    a = db.one("SELECT * FROM attachments WHERE id = ?", (aid,))
    if not a:
        raise HTTPException(404)
    _load(request, a["complaint_id"])
    return FileResponse(a["path"], media_type=a["content_type"], filename=a["filename"])


def _analytics_user(request: Request) -> dict:
    user = auth.require_user(request)
    if user["role"] not in {"admin", "complaint_office"}:
        raise HTTPException(403, "Analytics is available to the complaint office and administrators.")
    return user


@app.get("/analytics", response_class=HTMLResponse)
def analytics_page(request: Request):
    user = _analytics_user(request)
    return render(request, "analytics.html", {"a": analytics.summary(), "corr": analytics.corrections_report(),
                                              "trends": analytics.weekly_trends(),
                                              "recurring": analytics.recurring_locations(),
                                              "resolution": analytics.resolution_by_department()}, user)


@app.get("/analytics/weekly-report", response_class=HTMLResponse)
def weekly_report_page(request: Request, week: str = "", format: str = "html"):  # noqa: A002 (query parameter)
    user = _analytics_user(request)
    try:
        r = analytics.weekly_report(week or None)
    except ValueError:
        raise HTTPException(400, "Invalid week. Use the ISO format YYYY-Www, e.g. 2026-W48.") from None
    if format == "md":
        from fastapi.responses import Response
        return Response(analytics.weekly_report_markdown(r), media_type="text/markdown; charset=utf-8",
                        headers={"Content-Disposition": f'inline; filename="grievancedesk-{r["week"]}.md"'})
    return render(request, "weekly_report.html", {"r": r}, user)


@app.get("/eval", response_class=HTMLResponse)
def eval_page(request: Request):
    path = config.RESULTS_DIR / "eval_results.json"
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return render(request, "eval.html", {"r": results})


# =============================================================== JSON API
class ComplaintIn(BaseModel):
    text: str = Field(..., min_length=5, max_length=4000)
    sender_name: str = ""
    sender_email: str = ""


@app.post("/api/complaints")
def api_create(body: ComplaintIn):
    cid = pipeline.submit(body.text, "api", body.sender_name, body.sender_email)
    return {"id": cid, "tracking_token": db.get_complaint(cid)["tracking_token"], "status": "SUBMITTED"}


@app.get("/api/track/{token}")
def api_track(token: str):
    c = db.get_by_token(token)
    if not c:
        raise HTTPException(404, "not found")
    v = _public_view(c)
    return {"id": c["id"], "status": c["status"], "department": agent.dept_name(c["department"]),
            "sla_due": c["sla_due"], "timeline": [{k: a[k] for k in ("ts", "action", "detail")} for a in v["timeline"]]}


@app.get("/api/health")
def health():
    from . import classifier, rag
    return {"ok": True, "version": config.APP_VERSION, "environment": config.APP_ENV,
            "llm_configured": config.llm_configured(), "model": config.LLM_MODEL,
            "small_model": config.LLM_SMALL_MODEL,
            "embedding_model": config.EMBED_MODEL if config.EMBEDDINGS_ENABLED else "TF-IDF fallback",
            "prompt_versions": {
                "triage": observability.prompt_version(classifier.build_messages("")),
                "routing_agent": agent.PROMPT_VERSION,
                "draft_reply": observability.prompt_version([{"role": "system", "content": rag.DRAFT_PROMPT}, {}]),
            },
            "tracing": "langfuse" if observability.enabled() else "off",
            "email_enabled": config.EMAIL_ENABLED, "auto_route": config.AUTO_ROUTE_ENABLED}
