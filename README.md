# GrievanceDesk

AI-powered complaint triage, routing and tracking for universities, in English, Urdu and Roman Urdu.
AI-4009 Generative AI, Pure Product track. Abdullah Tahir (21i-0708), Abdullah Shoaib (21i-0645).

## What is implemented (Assignment 3, about 65% of the product)

| Area | What works | AI / deterministic |
|---|---|---|
| Intake | Web portal with photo/PDF attachments, REST API, Gmail inbox (IMAP) | integration |
| Triage | category + secondary categories, urgency, **sensitivity**, location/route/course/system, language, summary, confidence | LLM few-shot JSON, Pydantic validation, retry, keyword fallback |
| Safety layer | sensitivity keywords, urgency floor for safety terms, prompt-injection detector, Roman Urdu spelling normalisation | deterministic |
| Confidential path | sensitive cases go only to the confidential cases officer: no department queue, no linking, no analytics, no AI drafting | deterministic + RBAC |
| Clarification | required fields per category, asked **at most once each, max 2 requests**, replies threaded into the same ticket (email `[GD-n]` tag, In-Reply-To, or tracking page) | deterministic |
| Linking | duplicate vs related, grouped under an **issue**; each complaint keeps its own ID/complainant/status; resolve the whole issue at once | multilingual embeddings + location/category rules |
| Routing | **recommend mode**: AI recommends department + CC departments, staff confirm in the review queue; critical cases assigned at once; optional auto-routing of high-confidence routine cases | LLM tool-calling agent + deterministic confidence/rules + completion fallback |
| Lifecycle | SUBMITTED → TRIAGED → AWAITING_INFO / PENDING_REVIEW → ASSIGNED → IN_PROGRESS → RESOLVED → CLOSED, REOPENED; role-checked transitions, audit log | deterministic |
| Tracking portal | private link: status, department, expected time, history, add info/photos, **confirm fixed / reopen** | |
| SLA | category × urgency table, working hours and holidays, pause while awaiting info, reassignment timer, escalation ladder 75% / 100% / 150%, auto-close | deterministic |
| Reply assistant | RAG over **current** SOP versions and staff-approved past resolutions, citation check, **promise guard** blocks unsupported timelines/commitments | LLM + RAG + deterministic check |
| Staff console | login with roles (office, department handler, confidential officer, admin), queues, assign/reassign, corrections of AI output, analytics | |
| Email safety | auto-reply/no-reply detection, loop guard, per-sender and per-recipient rate limits, per-thread cap | deterministic |
| Evaluation | stage-wise evaluation of 9 components + 28 functional tests (see below) | |

## Run

```powershell
python -m venv --system-site-packages .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # add LLM_API_KEY (free Groq key: https://console.groq.com/keys)
python -c "from app import embeddings; embeddings.embed(['warm-up'])"   # one-time model download (~470 MB)
uvicorn app.main:app --reload
```

- Complaint portal: http://localhost:8000
- Staff console: http://localhost:8000/login. Demo users: `office`/office123, `maintenance`/maintenance123
  (any department key + 123), `officer`/officer123 (confidential cases), `admin`/admin123
- Analytics: /analytics · Evaluation: /eval · API docs: /docs

Without an API key the app still runs (keyword triage + rule routing).

## Evaluate

```powershell
python -m pytest -q                      # 28 functional workflow tests
python -m eval.run_eval --no-llm         # baselines only (no API calls)
python -m eval.run_eval                  # full: LLM systems, agent, RAG drafting (cached, resumable)
```

Results: `results/eval_report.md`, `/eval` page, `results/triage_predictions.csv`.

| Data | Size | Use |
|---|---|---|
| `data/triage_test.jsonl` | 180 (60 en / 55 Roman Urdu / 50 Urdu / 15 mixed), incl. vague, multi-department, sensitive, injection | category, urgency, sensitivity, extraction, routing, RAG (60 with gold SOP section) |
| `data/link_pairs.jsonl` | 150 pairs (50 duplicate incl. 44 cross-language, 50 related, 50 unrelated) | linking |
| `data/injection_tests.jsonl` | 25 attacks in 3 languages | prompt-injection robustness |

All current sets are synthetic. Real complaints are collected with consent, anonymised with `tools/anonymize.py`
and reported **separately**. Labels follow `docs/labelling_guideline.md`.

## Policy files (edited by the university, not code)

`data/policy/categories.json` (taxonomy, required fields, auto-route eligibility), `data/policy/sla.json`
(deadlines, escalation ladder), `data/policy/holidays.json`, `data/departments.json`, `data/sops/*.md`
(each with version/effective/status metadata; superseded versions are never retrieved).

## Live demo tips

- Set `SLA_CALENDAR_HOURS_ONLY=true` and `SLA_SCALE=0.0167` to see escalation within minutes.
- Set `AUTO_ROUTE_ENABLED=true` to show auto-routing of high-confidence routine complaints.
- Set `DEPT_EMAIL_OVERRIDE` and `ADMIN_EMAIL` to your own inbox to receive all notifications.
