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
