# GrievanceDesk labelling guideline (v1.0)

Used to label every evaluation set and to define the AI's task. Categories map one-to-one to departments
(`data/policy/categories.json`). The taxonomy was drafted by the team from the university's department structure and
is to be confirmed with the complaint office; changes are versioned here.

## 1. Category (exactly one primary + optional secondary)

| Category | Department | Includes | Does NOT include |
|---|---|---|---|
| maintenance | Estate & Maintenance | electricity, wiring, water supply, plumbing, AC, fans, lifts, furniture, gas leaks, building damage — **anywhere, including hostels** | IT equipment (projectors, PCs) |
| it_network | IT Services | WiFi/internet, LMS, student portal, email accounts, lab PCs, software, printers, projectors, smart boards | marks shown wrongly *because of a teacher* (academics) |
| hostel | Hostel Administration | allocation, warden decisions, hostel rules, roommates, hostel fees, **hostel mess food** | physical repairs in hostel rooms (maintenance) |
| cafeteria | Cafeteria Management | campus cafeteria/canteen food, prices, hygiene, seating, billing | hostel mess (hostel) |
| transport | Transport Office | university buses/vans, routes, drivers, timings, bus condition, bus passes | — |
| academics | Academic Office | grades, marks, courses, instructors, timetable, exams, attendance | portal *outage* (it_network) |
| security | Campus Security | theft, intruders, guards/gates, CCTV, safety threats, medical emergencies on campus | — |
| other | Complaint Office | anything else (finance, admissions, sports, vague complaints) | — |

**Secondary categories** are added only when another department must act (e.g. a wrong hostel fee that blocks
course registration: `hostel` + `academics`). The router CCs those departments and sends the case to staff review.

**Vague complaints** ("nobody listens", "masla hal nahi hua") are labelled `other`, urgency `low`.

## 2. Urgency

| Level | Definition | Examples |
|---|---|---|
| critical | Immediate danger to safety or life, or an ongoing threat | sparks/smoke/fire, gas smell, electric shock, person stuck in lift, ongoing harassment, someone unconscious |
| high | Essential service down for many people; health impact; a theft that happened; safety hazard that is not immediate; a deadline within 48 h is blocked | no water in a whole hostel, food poisoning, bus did not come, stolen laptop, LMS down before a deadline |
| medium | A service is degraded or one person's problem needs action, no deadline pressure | one room's fan broken, slow WiFi, wrong quiz marks |
| low | Suggestions, comfort, pricing, minor inconvenience | more chairs, tea price, music in the bus |

Rule of thumb: decide **who is harmed and how soon**. When torn between two levels, choose the higher one only if a
person's safety or a hard deadline is involved. Code enforces a floor: safety words (spark, smoke, gas, current,
behosh …) are always at least critical.

## 3. Sensitivity (independent of urgency)

`sensitive = true` for harassment (incl. sexual), stalking, threats against a person, discrimination, bullying/ragging,
misconduct by staff/faculty towards a student (incl. bribery, insults), mental-health and medical emergencies, and
other personal matters. Sensitive complaints go only to the confidential cases officer — never to department queues,
duplicate grouping, analytics or AI reply drafting. When in doubt, label sensitive (recall first).

Not sensitive: ordinary rudeness about a service (e.g. "the driver is rude"), theft without a personal threat.

## 4. Duplicate vs related

- **Duplicate** — same problem **and** same exact place, both still open (wording/language may differ). Linked under
  one issue; each complaint keeps its own ID, complainant and status.
- **Related** — same place but a different problem, **or** the same problem at a different place
  (e.g. WiFi down in the library vs. in Hostel 4). Shown to staff, handled separately.
- **Unrelated** — neither.
- Different room/route/gate numbers ⇒ never duplicate.

## 5. Required fields (asked at most once each, max 2 requests)

| Category | Required | Notes |
|---|---|---|
| maintenance | location | building + room/floor |
| it_network | system or place | e.g. LMS, portal, WiFi in which building |
| transport | route | |
| academics | course | |
| security | location | |
| others | — | |

Critical complaints are never held back for missing information.

## 6. Extraction fields

`location` (place in English, e.g. "Room 214, Block C"), `route`, `course`, `system`. Use null when not stated —
do not guess. Services (LMS, portal) are systems, not locations.

## 7. Agreement

Two annotators label 20% of each set independently; Cohen's kappa is reported per field (target ≥ 0.7);
disagreements are resolved by discussion and this guideline is updated before the remainder is labelled.
