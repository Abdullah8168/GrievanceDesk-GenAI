"""SLA engine.

- Deadline per category x urgency (data/policy/sla.json), set by the university.
- Critical complaints use calendar hours (24/7); others use working hours (Mon-Fri 09-17 PKT, minus holidays).
- The clock PAUSES while the complaint is AWAITING_INFO (waiting on the complainant) and resumes afterwards.
- Reassignment keeps the complaint-level deadline but gives the new department a fresh first-response timer.
- Escalation ladder: 75% -> warn handler, 100% -> department head, 150% -> administration.
"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from . import config, db
from .emailer import send_email

log = logging.getLogger(__name__)
PKT = timezone(timedelta(hours=5))
MAX_DAYS = 400


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _is_workday(d: datetime) -> bool:
    wh = config.sla_policy()["working_hours"]
    return d.weekday() in wh["days"] and d.strftime("%Y-%m-%d") not in config.holidays()


def _window(d: datetime) -> tuple[datetime, datetime]:
    wh = config.sla_policy()["working_hours"]
    return (d.replace(hour=wh["start"], minute=0, second=0, microsecond=0),
            d.replace(hour=wh["end"], minute=0, second=0, microsecond=0))


def calendar_for(urgency: str) -> str:
    return "calendar" if urgency == "critical" or config.SLA_CALENDAR_HOURS_ONLY else "business"


def add_hours(start: datetime, hours: float, calendar: str) -> datetime:
    """start + hours, counting only working time when calendar == 'business'."""
    hours *= config.SLA_SCALE
    if calendar == "calendar":
        return start + timedelta(hours=hours)
    remaining = hours * 3600
    t = start.astimezone(PKT)
    for _ in range(MAX_DAYS * 2):
        ws, we = _window(t)
        if not _is_workday(t) or t >= we:
            t = (t + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            continue
        if t < ws:
            t = ws
        available = (we - t).total_seconds()
        if remaining <= available:
            return (t + timedelta(seconds=remaining)).astimezone(timezone.utc)
        remaining -= available
        t = (t + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    raise ValueError("SLA calculation exceeded range")


def seconds_between(a: datetime, b: datetime, calendar: str) -> float:
    """Signed working (or calendar) seconds from a to b, divided by SLA_SCALE (i.e. in 'policy' seconds)."""
    if b < a:
        return -seconds_between(b, a, calendar)
    if calendar == "calendar":
        return (b - a).total_seconds() / config.SLA_SCALE
    total, t, end = 0.0, a.astimezone(PKT), b.astimezone(PKT)
    for _ in range(MAX_DAYS * 2):
        if t >= end:
            break
        ws, we = _window(t)
        nxt = (t + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        if _is_workday(t):
            s, e = max(t, ws), min(we, end)
            if e > s:
                total += (e - s).total_seconds()
        t = nxt
    return total / config.SLA_SCALE


def hours_for(category: str, urgency: str) -> float:
    p = config.sla_policy()
    return float(p["category_overrides"].get(category, {}).get(urgency, p["default_hours"][urgency]))


def start(cid: int, now: datetime | None = None) -> None:
    c = db.get_complaint(cid)
    now = now or datetime.now(timezone.utc)
    cal = calendar_for(c["urgency"] or "medium")
    hours = hours_for(c["category"] or "other", c["urgency"] or "medium")
    due = add_hours(now, hours, cal)
    db.update_complaint(cid, sla_calendar=cal, sla_hours=hours, sla_start=_iso(now), sla_due=_iso(due), sla_level=0,
                        sla_paused_remaining=None)
    db.audit(cid, "sla", "sla_started", {"hours": hours, "calendar": cal, "due": _iso(due)}, public=True)


def remaining_hours(c: dict, now: datetime | None = None) -> float | None:
    if not c.get("sla_due"):
        return c.get("sla_paused_remaining")
    now = now or datetime.now(timezone.utc)
    return seconds_between(now, _parse(c["sla_due"]), c["sla_calendar"] or "business") / 3600


def on_transition(cid: int, fr: str, to: str) -> None:
    c = db.get_complaint(cid)
    now = datetime.now(timezone.utc)
    if to == "AWAITING_INFO" and c["sla_due"]:
        rem = max(0.0, remaining_hours(c, now))
        db.update_complaint(cid, sla_paused_remaining=rem, sla_due=None)
        db.audit(cid, "sla", "sla_paused", {"remaining_hours": round(rem, 2)})
        return
    if fr == "AWAITING_INFO" and c["sla_paused_remaining"] is not None:
        due = add_hours(now, c["sla_paused_remaining"], c["sla_calendar"])
        db.update_complaint(cid, sla_due=_iso(due), sla_paused_remaining=None)
        db.audit(cid, "sla", "sla_resumed", {"due": _iso(due)})
        c = db.get_complaint(cid)
    if to in {"PENDING_REVIEW", "ASSIGNED"} and not c["sla_start"]:
        start(cid, now)
    if to == "ASSIGNED":
        p = config.sla_policy()["department_first_response_hours"]
        h = p["critical"] if c["urgency"] == "critical" else p["default"]
        due = add_hours(now, h, calendar_for(c["urgency"] or "medium"))
        db.update_complaint(cid, dept_assigned_at=_iso(now), dept_response_due=_iso(due), first_response_at=None)
    if to == "IN_PROGRESS" and not c["first_response_at"]:
        db.update_complaint(cid, first_response_at=_iso(now))
    if to == "REOPENED":
        start(cid, now)


def _notify(c: dict, target: str, label: str) -> None:
    deps = config.departments()
    dept = deps.get(c["department"] or "", {})
    to = {"handler": config.DEPT_EMAIL_OVERRIDE or dept.get("email", ""),
          "head": config.DEPT_EMAIL_OVERRIDE or dept.get("head_email", ""),
          "admin": config.ADMIN_EMAIL}.get(target, "")
    if c["status"] == "PENDING_REVIEW":
        to = config.ADMIN_EMAIL
    send_email(to, f"[GD-{c['id']}] {label}",
               f"Complaint #{c['id']} ({c['category']}, {c['urgency']}) is in state {c['status']}.\n"
               f"Department: {dept.get('name', 'unassigned')}\nDeadline: {c['sla_due']}\n\nSummary: {c['summary']}",
               cid=c["id"], kind="staff")


def check_once(now: datetime | None = None) -> list[tuple[int, int]]:
    """Apply the escalation ladder and auto-close. Returns (complaint_id, new_level) pairs."""
    from . import lifecycle
    now = now or datetime.now(timezone.utc)
    changed = []
    ladder = sorted(config.sla_policy()["escalation_ladder"], key=lambda s: s["fraction"])
    placeholders = ",".join("?" * len(lifecycle.ACTIVE_SLA_STATES))
    for c in db.list_complaints(f"status IN ({placeholders}) AND sla_due IS NOT NULL",
                                tuple(lifecycle.ACTIVE_SLA_STATES), limit=5000):
        hours = c["sla_hours"] or 1
        fraction = (hours - remaining_hours(c, now)) / hours
        for step in ladder:
            if fraction >= step["fraction"] and (c["sla_level"] or 0) < step["level"]:
                db.update_complaint(c["id"], sla_level=step["level"])
                db.audit(c["id"], "sla_monitor", "escalation", {"level": step["level"], "label": step["label"],
                                                                "fraction": round(fraction, 2)},
                         public=step["level"] >= 2)
                _notify(c, step["notify"], step["label"])
                c["sla_level"] = step["level"]
                changed.append((c["id"], step["level"]))
    # auto-close resolved complaints the complainant never answered
    limit_h = config.sla_policy()["auto_close_after_working_hours"]
    for c in db.list_complaints("status = 'RESOLVED' AND resolved_at IS NOT NULL", limit=5000):
        if seconds_between(_parse(c["resolved_at"]), now, "business") / 3600 >= limit_h:
            lifecycle.transition(c["id"], "CLOSED", "system", "sla_monitor", "auto-closed: no response from complainant")
    return changed


def start_monitor() -> None:
    def loop():
        while True:
            try:
                check_once()
            except Exception as e:  # noqa: BLE001
                log.exception("SLA check failed: %s", e)
            time.sleep(config.SLA_CHECK_SECONDS)

    threading.Thread(target=loop, daemon=True, name="sla-monitor").start()
