"""Tests for the extended analytics: weekly trends, recurring locations, resolution time and the weekly report
(run: python -m pytest -q tests/test_analytics.py)."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import agent, analytics, db, main, pipeline

UTC = timezone.utc
HARASSMENT = "Someone keeps harassing me near Room 7 Block B"     # triaged as confidential, location Room 7 Block B


def new(text, email="ali@student.edu.pk"):
    return pipeline.submit(text, "web", "Ali", email, background=False)


def iso(d: datetime) -> str:
    return d.astimezone(UTC).isoformat(timespec="seconds")


def set_fields(cid, **fields):
    """Rewrite stored timestamps directly so durations and weeks are known."""
    cols = ", ".join(f"{k} = ?" for k in fields)
    db.execute(f"UPDATE complaints SET {cols} WHERE id = ?", (*fields.values(), cid))


def login(username, password):
    client = TestClient(main.app)
    r = client.post("/login", data={"username": username, "password": password}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/dashboard"
    return client


def confidential():
    cid = new(HARASSMENT, "victim@x.pk")
    c = db.get_complaint(cid)
    assert c["sensitive"] == 1 and c["location"] == "Room 7 Block B"   # precondition for the exclusion checks
    return cid


# ------------------------------------------------------------------ ISO weeks
def test_week_helpers_use_pakistan_time():
    monday_0030_pkt = datetime(2026, 11, 29, 19, 30, tzinfo=UTC)       # still Sunday in UTC
    assert analytics.week_key(monday_0030_pkt) == "2026-W49"
    assert analytics.week_start("2026-W49") == datetime(2026, 11, 29, 19, 0, tzinfo=UTC)
    assert analytics.last_full_week(datetime(2026, 12, 6, 12, 0, tzinfo=UTC)) == "2026-W48"
    for bad in ("2026-48", "W48", "2026-W60", ""):
        with pytest.raises(ValueError):
            analytics.week_start(bad)


# ------------------------------------------------------------------ trends
def test_weekly_trends_counts_and_change():
    now = datetime.now(UTC)
    new("AC not working in Room 5 Block A", "a@x.pk")
    new("Library wifi is down", "b@x.pk")
    last_week = new("The fan in room 5, block a is broken", "c@x.pk")
    three_weeks_ago = new("Projector not working in Lab 3", "d@x.pk")
    set_fields(last_week, created_at=iso(now - timedelta(days=7)))
    set_fields(three_weeks_ago, created_at=iso(now - timedelta(days=21)))
    confidential()                                                       # never counted

    t = analytics.weekly_trends(weeks=4)
    weeks = {w["week"]: w for w in t["weeks"]}
    this, prev = analytics.week_key(now), analytics.week_key(now - timedelta(days=7))
    assert len(t["weeks"]) == 4 and t["weeks"][-1]["week"] == this and t["weeks"][-1]["partial"]
    assert weeks[this]["total"] == 2 and weeks[prev]["total"] == 1
    assert weeks[this]["change"] == 1 and weeks[this]["change_pct"] == 100.0
    assert t["total"] == 4 and t["max"] == 2
    cats = {c["category"]: c for c in t["categories"]}
    assert set(cats) == {"maintenance", "it_network"}                   # the confidential one is excluded
    assert cats["it_network"]["counts"] == [1, 0, 0, 1] and cats["it_network"]["change"] == 1
    assert cats["maintenance"]["counts"] == [0, 0, 1, 1] and cats["maintenance"]["change"] == 0


# ------------------------------------------------------------------ recurring locations
def test_recurring_locations_normalised_windowed_and_confidential_excluded(handler):
    a = new("AC not working in Room 5 Block A", "a@x.pk")
    b = new("The fan in room 5, block a is broken", "b@x.pk")      # same place, different spelling
    h1 = new("Hostel 4 mein kal raat se bijli nahi hai", "h1@x.pk")
    h2 = new("Hostel 4 me bjli nai hai kal raat se", "h2@x.pk")     # linked duplicate of h1
    new("Library wifi is down", "c@x.pk")                           # one report only
    old = [new("Projector not working in Lab 3", "d@x.pk"), new("Lab 3 computers are not working", "e@x.pk")]
    for cid in old:
        set_fields(cid, created_at=iso(datetime.now(UTC) - timedelta(days=40)))
    agent.assign(a, "maintenance", [], "admin", "admin", "x")
    pipeline.resolve(a, handler, "fixed")
    s = db.get_complaint(new("Someone keeps harassing me near Room 5 Block A", "victim@x.pk"))
    assert s["sensitive"] == 1 and s["location"] == "Room 5 Block A"   # confidential, same place

    rec = {r["location"]: r for r in analytics.recurring_locations()}
    assert set(rec) == {"Room 5 Block A", "Hostel 4"}
    room = rec["Room 5 Block A"]
    assert room["ids"] == [a, b] and room["count"] == 2 and room["open"] == 1
    assert room["categories"] == [("maintenance", 2)] and room["issues"] == 0
    hostel = rec["Hostel 4"]
    assert hostel["ids"] == [h1, h2] and hostel["issues"] == 1 and hostel["linked"] == 2
    assert "3 lab" in {r["key"] for r in analytics.recurring_locations(days=60)}   # older reports, wider window


# ------------------------------------------------------------------ resolution time
def test_resolution_time_per_department(handler):
    resolved_at = datetime.now(UTC) - timedelta(hours=1)
    ids = [new(f"AC not working in Room {n} Block A", f"r{n}@x.pk") for n in (1, 2, 3)]
    for cid, hours, met in zip(ids, (2, 4, 10), (True, True, False)):
        agent.assign(cid, "maintenance", [], "admin", "admin", "x")
        pipeline.resolve(cid, handler, "fixed")
        set_fields(cid, created_at=iso(resolved_at - timedelta(hours=hours)), resolved_at=iso(resolved_at),
                   dept_assigned_at=iso(resolved_at - timedelta(hours=1)),
                   sla_due=iso(resolved_at + timedelta(hours=1 if met else -1)))
    late = new("AC not working in Room 9 Block A", "late@x.pk")
    agent.assign(late, "maintenance", [], "admin", "admin", "x")
    set_fields(late, sla_due=iso(datetime.now(UTC) - timedelta(hours=1)))      # open and past its deadline
    agent.assign(new("Library wifi is down", "w@x.pk"), "it_network", [], "admin", "admin", "x")   # open, on time
    officer = db.one("SELECT * FROM users WHERE username = 'officer'")
    pipeline.resolve(confidential(), officer, "handled")                       # resolved, but confidential

    r = analytics.resolution_by_department()
    deps = {d["key"]: d for d in r["departments"]}
    assert set(deps) == {"maintenance"}                # IT has nothing resolved/overdue; confidential is excluded
    m = deps["maintenance"]
    assert m["resolved"] == 3 and m["median_h"] == 4.0 and m["p90_h"] == 8.8   # p90 of 2, 4, 10 (interpolated)
    assert m["median_from_assign_h"] == 1.0
    assert (m["sla_met"], m["sla_late"], m["sla_pct"]) == (2, 1, 66.7)
    assert m["overdue"] == 1 and r["overall"]["resolved"] == 3
    # only complaints resolved inside the window count
    assert analytics.resolution_by_department(start=resolved_at + timedelta(minutes=1))["overall"]["resolved"] == 0


# ------------------------------------------------------------------ weekly report
def test_weekly_report_contents(office, handler):
    now = datetime.now(UTC)
    week = analytics.week_key(now)
    a = new("AC not working in Room 5 Block A", "a@x.pk")
    b = new("The fan in room 5, block a is broken", "b@x.pk")
    set_fields(new("Library wifi is down", "c@x.pk"), created_at=iso(now - timedelta(days=7)))
    agent.assign(a, "maintenance", [], "admin", "admin", "x")
    pipeline.resolve(a, handler, "fixed")
    pipeline.correct(b, office, "urgency", "high")
    officer = db.one("SELECT * FROM users WHERE username = 'officer'")
    pipeline.correct(confidential(), officer, "urgency", "high")           # correction on a confidential case

    r = analytics.weekly_report(week)
    assert r["week"] == week and r["partial"] and r["next_week"] is None
    assert (r["total"], r["prev_total"], r["change"], r["open"]) == (2, 1, 1, 1)
    assert r["by_category"] == [("maintenance", 2)]
    assert r["by_urgency"] == [("high", 1), ("medium", 1)]                # current (staff-corrected) urgency
    assert [x["location"] for x in r["new_recurring"]] == ["Room 5 Block A"]
    assert r["resolution"]["overall"]["resolved"] == 1
    assert r["corrections"]["total"] == 1 and r["corrections"]["pairs"] == [(("urgency", "medium", "high"), 1)]
    md = analytics.weekly_report_markdown(r)
    assert md.startswith(f"# GrievanceDesk weekly report {week}")
    assert "| Room 5 Block A | 2 | 1 |" in md and "Room 7" not in md

    p = analytics.weekly_report(r["prev_week"])
    assert (p["total"], p["new_recurring"], p["next_week"]) == (1, [], week)


def test_analytics_routes_access_and_formats():
    new("AC not working in Room 5 Block A", "a@x.pk")
    new("The fan in room 5, block a is broken", "b@x.pk")
    confidential()
    week = analytics.week_key(datetime.now(UTC))
    office = login("office", "office123")

    page = office.get("/analytics")
    assert page.status_code == 200
    assert "Complaints per week" in page.text and "Recurring locations" in page.text
    assert "Resolution time by department" in page.text and 'href="/analytics/weekly-report"' in page.text
    assert "Room 5 Block A" in page.text and "Room 7 Block B" not in page.text   # confidential place never shown

    r = office.get(f"/analytics/weekly-report?week={week}")
    assert r.status_code == 200 and f"Weekly report · {week}" in r.text and "Room 7 Block B" not in r.text
    md = office.get(f"/analytics/weekly-report?week={week}&format=md")
    assert md.status_code == 200 and md.headers["content-type"].startswith("text/markdown")
    assert md.text.startswith(f"# GrievanceDesk weekly report {week}")
    default = office.get("/analytics/weekly-report")
    assert default.status_code == 200 and analytics.last_full_week() in default.text
    assert office.get("/analytics/weekly-report?week=not-a-week").status_code == 400

    assert login("admin", "admin123").get("/analytics/weekly-report").status_code == 200
    handler = login("maintenance", "maintenance123")
    assert handler.get("/analytics/weekly-report").status_code == 403
    assert handler.get(f"/analytics/weekly-report?week={week}&format=md").status_code == 403
    assert handler.get("/analytics").status_code == 403
    assert login("officer", "officer123").get("/analytics/weekly-report").status_code == 403
    anon = TestClient(main.app).get("/analytics/weekly-report", follow_redirects=False)
    assert anon.status_code == 303 and anon.headers["location"] == "/login"
