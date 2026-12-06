"""Administrative analytics. Confidential (sensitive) complaints are always excluded.

Time conventions of the trend / weekly-report helpers: timestamps are stored in UTC; weeks are ISO weeks
(Monday-Sunday) in Pakistan time (PKT, UTC+5), labelled "YYYY-Www"; a complaint belongs to the week of its
submission time (complaints.created_at)."""
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from . import config, db, lifecycle, linking
from .sla import PKT

UTC = timezone.utc


def _hours(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600


def _dt(ts: str) -> datetime:
    """Stored ISO timestamp -> aware datetime (naive values are treated as UTC)."""
    d = datetime.fromisoformat(ts)
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _iso(d: datetime) -> str:
    """Same format as db.now_iso(), so it can be compared with stored timestamps in SQL."""
    return d.astimezone(UTC).isoformat(timespec="seconds")


def _monday(d: datetime) -> datetime:
    """Start (Monday 00:00 PKT) of the ISO week containing d."""
    local = d.astimezone(PKT)
    return (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def week_key(d: datetime) -> str:
    y, w, _ = d.astimezone(PKT).isocalendar()
    return f"{y}-W{w:02d}"


def week_start(key: str) -> datetime:
    """Monday 00:00 PKT of an ISO week given as 'YYYY-Www'. Raises ValueError if malformed or out of range."""
    m = re.fullmatch(r"(\d{4})-W(\d{1,2})", (key or "").strip())
    if not m:
        raise ValueError(f"week must look like 2026-W48, got {key!r}")
    return datetime.fromisocalendar(int(m[1]), int(m[2]), 1).replace(tzinfo=PKT)


def weekly_trends(weeks: int = 8, now: datetime | None = None) -> dict:
    """Non-confidential complaints submitted per ISO week for the last `weeks` weeks (the current, still running
    week is the last one and is flagged `partial`), overall and per category, with week-over-week change."""
    now, weeks = now or datetime.now(UTC), max(1, weeks)
    current = _monday(now)
    starts = [current - timedelta(weeks=i) for i in range(weeks, -1, -1)]   # one extra week: change of the first
    keys = [week_key(s) for s in starts]
    rows = db.query("SELECT created_at, category FROM complaints WHERE sensitive = 0 AND created_at >= ?",
                    (_iso(starts[0]),))
    total, per_cat = Counter(), defaultdict(Counter)
    for r in rows:
        k = week_key(_dt(r["created_at"]))
        if k in keys:
            total[k] += 1
            per_cat[r["category"] or "pending"][k] += 1
    out = []
    for prev, k, s in zip(keys, keys[1:], starts[1:]):
        n, p = total[k], total[prev]
        out.append({"week": k, "start": s.date().isoformat(), "end": (s + timedelta(days=6)).date().isoformat(),
                    "total": n, "prev": p, "change": n - p,
                    "change_pct": round(100 * (n - p) / p, 1) if p else None, "partial": s == current})
    shown = keys[1:]
    cats = [{"category": c, "counts": [cnt[k] for k in shown], "total": sum(cnt[k] for k in shown),
             "change": cnt[keys[-1]] - cnt[keys[-2]]} for c, cnt in per_cat.items()]
    cats = sorted((c for c in cats if c["total"]), key=lambda c: (-c["total"], c["category"]))
    return {"weeks": out, "categories": cats, "total": sum(w["total"] for w in out),
            "max": max([w["total"] for w in out] + [1]),
            "cat_max": max([n for c in cats for n in c["counts"]] + [1])}


def location_key(loc: str | None) -> str:
    """Normalised place key, using the same tokens as duplicate linking: case, punctuation, word order and filler
    words ("near", "the", "floor", ...) are ignored, so "Room 5, Block A" == "block a room 5"."""
    return " ".join(sorted(linking.loc_tokens(loc)))


def recurring_locations(days: int = 30, min_count: int = 2, now: datetime | None = None) -> list[dict]:
    """Places with at least `min_count` non-confidential complaints submitted in the `days` days up to `now`.
    `open` uses the current status; `issues` = distinct linked-duplicate issues among those complaints."""
    now = now or datetime.now(UTC)
    rows = db.query("SELECT id, created_at, location, category, status, issue_id FROM complaints "
                    "WHERE sensitive = 0 AND location IS NOT NULL AND created_at >= ? AND created_at <= ?",
                    (_iso(now - timedelta(days=days)), _iso(now)))
    groups = defaultdict(list)
    for r in rows:
        if k := location_key(r["location"]):
            groups[k].append(r)
    out = []
    for k, rs in groups.items():
        if len(rs) < min_count:
            continue
        names = Counter(r["location"].strip().title() for r in rs)
        out.append({"key": k, "location": names.most_common(1)[0][0], "count": len(rs),
                    "open": sum(r["status"] in lifecycle.OPEN_STATES for r in rs),
                    "categories": Counter(r["category"] or "pending" for r in rs).most_common(),
                    "first_seen": min(r["created_at"] for r in rs), "last_seen": max(r["created_at"] for r in rs),
                    "issues": len({r["issue_id"] for r in rs if r["issue_id"]}),
                    "linked": sum(1 for r in rs if r["issue_id"]), "ids": sorted(r["id"] for r in rs)})
    return sorted(out, key=lambda x: (-x["count"], -x["open"], x["location"]))


RESOLUTION_DEFINITION = (
    "Resolution time = resolved_at - created_at: from submission to the latest RESOLVED transition, in calendar hours "
    "(time spent reopened counts). 'From assignment' starts at dept_assigned_at, the latest (re)assignment to the "
    "department. SLA met = resolved_at on or before sla_due, the deadline in force when it was resolved (pauses while "
    "awaiting the complainant already extend it). Overdue = still open in an SLA state (pending review, assigned, in "
    "progress, reopened) and past sla_due or escalated (sla_level >= 2), as of now.")


def _dept(c: dict) -> str:
    return c["department"] or c["recommended_department"] or "unrouted"


def _percentile(values: list[float], p: float) -> float | None:
    """Linearly interpolated percentile, p in [0, 1]; None for an empty list."""
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _round(v: float | None) -> float | None:
    return round(v, 1) if v is not None else None


def _resolution_stats(rows: list[dict]) -> dict:
    sub = [max(0.0, _hours(r["created_at"], r["resolved_at"])) for r in rows]
    asg = [max(0.0, _hours(r["dept_assigned_at"], r["resolved_at"])) for r in rows if r["dept_assigned_at"]]
    with_due = [r for r in rows if r["sla_due"]]
    met = sum(_dt(r["resolved_at"]) <= _dt(r["sla_due"]) for r in with_due)
    return {"resolved": len(rows), "median_h": _round(_percentile(sub, 0.5)), "p90_h": _round(_percentile(sub, 0.9)),
            "median_from_assign_h": _round(_percentile(asg, 0.5)), "sla_met": met, "sla_late": len(with_due) - met,
            "sla_pct": round(100 * met / len(with_due), 1) if with_due else None}


def resolution_by_department(start: datetime | None = None, end: datetime | None = None,
                             now: datetime | None = None) -> dict:
    """Median / 90th percentile resolution time, SLA compliance and open overdue count per department, for
    non-confidential complaints resolved in [start, end) (all time by default). See RESOLUTION_DEFINITION."""
    now = now or datetime.now(UTC)
    where, params = "sensitive = 0 AND resolved_at IS NOT NULL", []
    if start:
        where, params = where + " AND resolved_at >= ?", params + [_iso(start)]
    if end:
        where, params = where + " AND resolved_at < ?", params + [_iso(end)]
    resolved = db.query("SELECT department, recommended_department, created_at, dept_assigned_at, resolved_at, sla_due "
                        f"FROM complaints WHERE {where}", tuple(params))
    placeholders = ",".join("?" * len(lifecycle.ACTIVE_SLA_STATES))
    active = db.query("SELECT department, recommended_department, sla_due, sla_level FROM complaints "
                      f"WHERE sensitive = 0 AND status IN ({placeholders})", tuple(lifecycle.ACTIVE_SLA_STATES))
    by_dept, overdue = defaultdict(list), Counter()
    for r in resolved:
        by_dept[_dept(r)].append(r)
    for r in active:
        if (r["sla_due"] and _dt(r["sla_due"]) < now) or (r["sla_level"] or 0) >= 2:
            overdue[_dept(r)] += 1
    deps = config.departments()
    rows = [{"key": k, "name": deps.get(k, {}).get("name", k), **_resolution_stats(by_dept[k]), "overdue": overdue[k]}
            for k in set(by_dept) | set(overdue)]
    rows.sort(key=lambda d: (-d["resolved"], -d["overdue"], d["name"]))
    return {"departments": rows, "overall": {**_resolution_stats(resolved), "overdue": sum(overdue.values())},
            "definition": RESOLUTION_DEFINITION}


def last_full_week(now: datetime | None = None) -> str:
    return week_key(_monday(now or datetime.now(UTC)) - timedelta(days=7))


def weekly_report(week: str | None = None, days: int = 30, now: datetime | None = None) -> dict:
    """Summary of one ISO week (default: the last full week). Confidential complaints are excluded.
    New recurring location = at least 2 complaints in the `days` days before the week ends, but fewer than 2 in the
    `days` days before it started (so a complaint of this week made it recurring). Raises ValueError for a bad week."""
    now = now or datetime.now(UTC)
    start = week_start(week or last_full_week(now))
    end = start + timedelta(days=7)
    rows = db.query("SELECT category, urgency, status, department, recommended_department FROM complaints "
                    "WHERE sensitive = 0 AND created_at >= ? AND created_at < ?", (_iso(start), _iso(end)))
    prev = db.one("SELECT COUNT(*) n FROM complaints WHERE sensitive = 0 AND created_at >= ? AND created_at < ?",
                  (_iso(start - timedelta(days=7)), _iso(start)))["n"]
    before = {r["key"] for r in recurring_locations(days, now=start - timedelta(seconds=1))}
    new_recurring = [r for r in recurring_locations(days, now=end - timedelta(seconds=1)) if r["key"] not in before]
    corr = db.query("SELECT k.field, k.ai_value, k.new_value FROM corrections k JOIN complaints c "
                    "ON c.id = k.complaint_id WHERE c.sensitive = 0 AND k.ts >= ? AND k.ts < ?",
                    (_iso(start), _iso(end)))
    deps, by_urg = config.departments(), Counter(r["urgency"] or "pending" for r in rows)
    return {"week": week_key(start), "start": start.date().isoformat(),
            "end": (end - timedelta(days=1)).date().isoformat(), "partial": end > now,
            "prev_week": week_key(start - timedelta(days=7)), "next_week": week_key(end) if end <= now else None,
            "total": len(rows), "prev_total": prev, "change": len(rows) - prev,
            "open": sum(r["status"] in lifecycle.OPEN_STATES for r in rows),
            "by_category": Counter(r["category"] or "pending" for r in rows).most_common(),
            "by_urgency": [(u, by_urg[u]) for u in [*reversed(config.URGENCIES), "pending"] if by_urg[u]],
            "by_department": [(deps.get(k, {}).get("name", k), n)
                              for k, n in Counter(_dept(r) for r in rows).most_common()],
            "new_recurring": new_recurring, "recurring_days": days,
            "resolution": resolution_by_department(start, end, now),
            "corrections": {"total": len(corr), "per_field": Counter(r["field"] for r in corr).most_common(),
                            "pairs": Counter((r["field"], r["ai_value"], r["new_value"])
                                             for r in corr).most_common(10)},
            "generated_at": _iso(now)}


def _md(v) -> str:
    return "-" if v is None else str(v).replace("|", "\\|").replace("\n", " ")


def _md_table(head: list[str], rows: list) -> list[str]:
    if not rows:
        return ["_None._", ""]
    return ["| " + " | ".join(head) + " |", "|" + " --- |" * len(head),
            *("| " + " | ".join(_md(v) for v in row) + " |" for row in rows), ""]


def _signed(n: int) -> str:
    return f"+{n}" if n > 0 else str(n)


def weekly_report_markdown(r: dict) -> str:
    """The weekly report as Markdown, for pasting into an email."""
    res, corr = r["resolution"], r["corrections"]
    o = res["overall"]
    lines = [f"# GrievanceDesk weekly report {r['week']}", "",
             f"{r['start']} to {r['end']} (Monday-Sunday, Pakistan time)"
             f"{', week still running' if r['partial'] else ''}. Confidential complaints are excluded.", "",
             "## Totals", "",
             f"- Complaints submitted: {r['total']} (previous week {r['prev_total']}, {_signed(r['change'])})",
             f"- Still open from this week: {r['open']}",
             f"- Resolved during the week: {o['resolved']}" + (
                 f" (median {o['median_h']} h, 90th percentile {o['p90_h']} h, SLA met {_md(o['sla_pct'])}%)"
                 if o["resolved"] else ""),
             f"- Open and overdue now: {o['overdue']}",
             f"- New recurring locations: {len(r['new_recurring'])}", "",
             "## By category", "", *_md_table(["Category", "Complaints"], r["by_category"]),
             "## By urgency", "", *_md_table(["Urgency", "Complaints"], r["by_urgency"]),
             "## By department", "", *_md_table(["Department", "Complaints"], r["by_department"]),
             f"## New recurring locations (2+ complaints in {r['recurring_days']} days)", "",
             *_md_table(["Location", "Complaints", "Open", "Categories", "Linked issues", "Last report (UTC)"],
                        [[x["location"], x["count"], x["open"], ", ".join(f"{c} ({n})" for c, n in x["categories"]),
                          x["issues"], x["last_seen"][:16].replace("T", " ")] for x in r["new_recurring"]]),
             "## Resolution time by department (resolved this week)", "",
             *_md_table(["Department", "Resolved", "Median h", "P90 h", "Median h from assignment", "SLA met %",
                         "Open overdue now"],
                        [[d["name"], d["resolved"], d["median_h"], d["p90_h"], d["median_from_assign_h"], d["sla_pct"],
                          d["overdue"]] for d in res["departments"]]),
             f"## Staff corrections of AI output ({corr['total']})", "",
             *_md_table(["Field", "AI said", "Staff changed to", "Times"],
                        [[f, ai, new, n] for (f, ai, new), n in corr["pairs"]]),
             "---", f"Definitions: {res['definition']}", ""]
    return "\n".join(lines)


def summary() -> dict:
    rows = db.list_complaints("sensitive = 0", limit=100000)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    deps = config.departments()
    by_dept, by_cat, by_status, by_lang, locs = Counter(), Counter(), Counter(), Counter(), Counter()
    res_hours, overdue, escalated = defaultdict(list), Counter(), Counter()
    for c in rows:
        d = c["department"] or c["recommended_department"] or "unrouted"
        by_dept[d] += 1
        by_cat[c["category"] or "pending"] += 1
        by_status[c["status"]] += 1
        by_lang[c["language"] or "?"] += 1
        if c["location"]:
            locs[c["location"].strip().title()] += 1
        if c["resolved_at"]:
            res_hours[d].append(_hours(c["created_at"], c["resolved_at"]))
        if c["status"] in lifecycle.ACTIVE_SLA_STATES and c["sla_due"] and c["sla_due"] < now:
            overdue[d] += 1
        if (c["sla_level"] or 0) >= 2:
            escalated[d] += 1
    issues = db.query("""SELECT i.id, i.title, i.location, i.status, COUNT(c.id) n FROM issues i
                         JOIN complaints c ON c.issue_id = i.id GROUP BY i.id HAVING n > 1 ORDER BY n DESC LIMIT 10""")
    dept_rows = [{"key": k, "name": deps.get(k, {}).get("name", k), "total": n, "overdue": overdue[k],
                  "escalated": escalated[k],
                  "avg_resolution_h": round(sum(res_hours[k]) / len(res_hours[k]), 1) if res_hours[k] else None}
                 for k, n in by_dept.most_common()]
    corr = db.query("SELECT field, COUNT(*) n FROM corrections GROUP BY field ORDER BY n DESC")
    auto = db.one("SELECT COUNT(*) n FROM complaints WHERE sensitive = 0 AND route_mode IN ('auto', 'auto_critical')")
    review = db.one("SELECT COUNT(*) n FROM complaints WHERE sensitive = 0 AND route_mode = 'review'")
    return {"total": len(rows), "by_dept": dept_rows, "by_cat": by_cat.most_common(), "by_status": by_status,
            "by_lang": by_lang.most_common(), "top_locations": locs.most_common(10), "issues": issues,
            "corrections": corr, "auto_routed": auto["n"], "reviewed": review["n"],
            "sensitive_count": db.one("SELECT COUNT(*) n FROM complaints WHERE sensitive = 1")["n"]}


def corrections_report() -> dict:
    rows = db.query("SELECT * FROM corrections ORDER BY id DESC")
    pairs = Counter((r["field"], r["ai_value"], r["new_value"]) for r in rows)
    triaged = db.one("SELECT COUNT(*) n FROM complaints WHERE category IS NOT NULL")["n"] or 1
    per_field = Counter(r["field"] for r in rows)
    corrected_ids = defaultdict(set)
    for r in rows:
        corrected_ids[r["field"]].add(r["complaint_id"])
    accuracy = {f: round(100 * (1 - len(ids) / triaged), 1) for f, ids in corrected_ids.items()}
    return {"rows": rows[:200], "pairs": pairs.most_common(20), "per_field": per_field.most_common(),
            "accuracy": accuracy, "triaged": triaged}
