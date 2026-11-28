"""Administrative analytics. Confidential (sensitive) complaints are always excluded."""
from collections import Counter, defaultdict
from datetime import datetime, timezone

from . import config, db, lifecycle


def _hours(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600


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
