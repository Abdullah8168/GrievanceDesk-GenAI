"""Complaint lifecycle: states, valid transitions and who may perform them.

SUBMITTED -> TRIAGED -> PENDING_REVIEW / AWAITING_INFO / ASSIGNED -> IN_PROGRESS -> RESOLVED -> CLOSED
                                                                       ^                 |
                                                                       +---- REOPENED <--+
ESCALATED, SENSITIVE and LINKED are flags (sla_level, sensitive, issue_id), not states."""
from . import db

STATES = ["SUBMITTED", "TRIAGED", "AWAITING_INFO", "PENDING_REVIEW", "ASSIGNED", "IN_PROGRESS", "RESOLVED",
          "CLOSED", "REOPENED"]
OPEN_STATES = {"SUBMITTED", "TRIAGED", "AWAITING_INFO", "PENDING_REVIEW", "ASSIGNED", "IN_PROGRESS", "REOPENED"}
ACTIVE_SLA_STATES = {"PENDING_REVIEW", "ASSIGNED", "IN_PROGRESS", "REOPENED"}

STAFF = {"admin", "complaint_office", "dept_handler", "sensitive_officer"}
OFFICE = {"admin", "complaint_office", "sensitive_officer"}

# (from, to) -> roles allowed. "system" = automated pipeline, "complainant" = via tracking portal / email.
TRANSITIONS: dict[tuple[str, str], set[str]] = {
    ("SUBMITTED", "TRIAGED"): {"system"},
    ("TRIAGED", "PENDING_REVIEW"): {"system"},
    ("TRIAGED", "AWAITING_INFO"): {"system"},
    ("TRIAGED", "ASSIGNED"): {"system"},
    ("AWAITING_INFO", "TRIAGED"): {"system", "complainant"},          # complainant supplied the info
    ("AWAITING_INFO", "PENDING_REVIEW"): {"system"} | OFFICE,        # request limit reached / office takes over
    ("PENDING_REVIEW", "ASSIGNED"): OFFICE,
    ("PENDING_REVIEW", "AWAITING_INFO"): OFFICE,
    ("PENDING_REVIEW", "CLOSED"): OFFICE,                            # e.g. spam / not a complaint
    ("ASSIGNED", "ASSIGNED"): OFFICE,                                # reassignment
    ("ASSIGNED", "IN_PROGRESS"): STAFF,
    ("ASSIGNED", "RESOLVED"): STAFF,
    ("ASSIGNED", "PENDING_REVIEW"): STAFF,                          # handler returns a wrongly routed case
    ("ASSIGNED", "AWAITING_INFO"): STAFF,
    ("IN_PROGRESS", "RESOLVED"): STAFF,
    ("IN_PROGRESS", "AWAITING_INFO"): STAFF,
    ("IN_PROGRESS", "PENDING_REVIEW"): STAFF,
    ("IN_PROGRESS", "ASSIGNED"): OFFICE,                             # reassignment
    ("RESOLVED", "CLOSED"): {"complainant", "system"} | OFFICE,     # confirmed fixed / auto-close
    ("RESOLVED", "REOPENED"): {"complainant"} | OFFICE,             # "still not fixed"
    ("REOPENED", "IN_PROGRESS"): STAFF,
    ("REOPENED", "RESOLVED"): STAFF,
    ("REOPENED", "ASSIGNED"): OFFICE,
    ("CLOSED", "REOPENED"): OFFICE,
}


class TransitionError(ValueError):
    pass


def allowed_targets(state: str, role: str) -> list[str]:
    return [to for (fr, to), roles in TRANSITIONS.items() if fr == state and role in roles and to != fr]


def transition(cid: int, to: str, actor_role: str, actor: str, reason: str = "", **fields) -> dict:
    c = db.get_complaint(cid)
    if not c:
        raise TransitionError("complaint not found")
    fr = c["status"]
    roles = TRANSITIONS.get((fr, to))
    if roles is None or actor_role not in roles:
        raise TransitionError(f"transition {fr} -> {to} not allowed for role '{actor_role}'")
    ts = db.now_iso()
    if to == "RESOLVED":
        fields.setdefault("resolved_at", ts)
    if to == "CLOSED":
        fields.setdefault("closed_at", ts)
    if to == "REOPENED":
        fields["reopen_count"] = (c["reopen_count"] or 0) + 1
        fields.setdefault("resolved_at", None)
    db.update_complaint(cid, status=to, **fields)
    db.audit(cid, actor, f"status:{fr}->{to}", reason, public=True)
    # SLA bookkeeping lives in sla.py; imported lazily to avoid cycles
    from . import sla
    sla.on_transition(cid, fr, to)
    return db.get_complaint(cid)
