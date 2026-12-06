# GrievanceDesk product requirements document (PRD)

| | |
|---|---|
| Product | GrievanceDesk: AI-powered complaint triage, routing and tracking for universities |
| Course | AI-4009 Generative AI, FAST-NUCES, Assignment 4 (Pure Product track) |
| Team | Abdullah Tahir (21i-0708, AI lead), Abdullah Shoaib (21i-0645, product lead) |
| Supervisor / TA | Dr. Akhtar Jamil / Sohaib Sulman |
| Status | Final submission (6 Dec 2026). Core features, X3 analytics, deployment, CI/CD and observability merged on `main`; live demo at https://grievancedesk.onrender.com (no LLM key: keyword triage + rule routing). The LLM run of the A4 evaluation sets was not done because no LLM API key was available (section 6.1) |
| Related | [`architecture.md`](architecture.md), [`ai_card.md`](ai_card.md), [`api.md`](api.md), [`user_guide.md`](user_guide.md), [`labelling_guideline.md`](labelling_guideline.md) |

## 1. Problem

University complaint offices receive complaints about hostels, maintenance, IT, transport, cafeterias, academics and
security through paper forms, email and messaging, written in English, Urdu script and Roman Urdu (Urdu in Latin
letters with inconsistent spelling such as nahi / nahin / nhi). Staff read and forward each complaint by hand, so:

- complaints wait in a shared inbox before reaching the right department, and urgent safety issues (sparks, gas
  smell) wait with everything else;
- many students report the same broken fan or bus delay, and each report is handled separately;
- harassment and misconduct complaints pass through ordinary inboxes and department queues, which harms privacy and
  discourages reporting;
- complainants do not know who has their complaint or when to expect a fix, and nobody tracks deadlines or
  escalates late cases;
- generic help-desk tools (Zendesk, Freshdesk, Jira Service Management) are built for customer support in English:
  they do not understand Roman Urdu, have no confidential path for harassment cases, and do not know the university's
  departments, SLAs or procedures.

## 2. Goals and non-goals

**Goals.**

1. Every complaint, in any of the three languages, is classified, checked for missing details and routed to the
   right department with a recommendation staff can confirm in one click.
2. Confidential complaints reach only the confidential cases officer, immediately.
3. Critical safety complaints are assigned at once, without waiting for review or missing details.
4. Duplicates are grouped so a department fixes a problem once and every complainant is updated.
5. Every complaint has a deadline, escalation and a private tracking page where the complainant can add
   information and confirm or reopen the fix.
6. Staff get cited reply drafts that never promise anything the procedures do not state.

**Non-goals (Assignment 4).** Replacing department work-order systems; a native mobile app; automatic replies
without staff approval; fine-tuned models; multi-university tenancy.

**Product principle.** AI proposes, code decides: models read and draft; deterministic code controls permissions,
state changes, deadlines and what is sent.

## 3. Personas

| Persona | Who | Needs | Pain today |
|---|---|---|---|
| **Student complainant** | Undergraduate living in a hostel, writes on a phone in Roman Urdu or Urdu, sometimes English; may attach a photo | Submit in their own words and language, know who has the complaint and by when, add details, confirm the fix; privacy for personal matters | Does not know where to complain or whether anyone read it; repeats the complaint; fears exposure when reporting harassment |
| **Complaint office staff** | Officer in the Director Administration's office who receives all complaints | A review queue with the AI's recommendation and reasons, fast assignment and CC, missing details already requested, duplicates grouped, overview of overdue cases | Reads and forwards every message by hand; translates Roman Urdu; chases departments |
| **Department handler** | Staff member of Estate & Maintenance, IT Services, Hostel Administration, Transport, Cafeteria, Academic Office, Campus Security or the general complaint office | Only their department's complaints with location and deadline, a reply draft based on their SOP, one action to resolve a whole duplicate issue | Incomplete complaints ("the tap is leaking", but where?); duplicates; no deadlines |
| **Confidential cases officer** | Harassment focal person / committee member | Immediate alert, exclusive access, no AI drafting or analytics exposure | Sensitive cases arrive late and through many hands |
| **Administrator** | IT or administration lead who runs the system | Configuration through policy files and environment variables, user accounts, analytics, health, safe deployment | No data on volumes, recurring problems or department response times |

## 4. User stories

**Student complainant**

- S1. As a student, I can submit a complaint in English, Urdu or Roman Urdu on the web form, with optional photos or a
  PDF, without creating an account, so that complaining is easy.
- S2. As a student, I receive a private tracking link that shows status, the department handling it, the expected
  date and the history, so that I know what is happening.
- S3. As a student, if my complaint is missing a detail (for example the room number), I am asked once, exactly what is
  missing, and can answer on the tracking page or by replying to the email, without creating a new complaint.
- S4. As a student, when the department marks my complaint resolved, I can confirm it is fixed or reopen it.
- S5. As a student reporting harassment, my complaint is seen only by the confidential officer.
- S6. As a student, I can email my complaint with "complaint" in the subject and receive the same tracking link.

**Complaint office**

- O1. As the complaint office, I see a review queue sorted by urgency with the AI's category, urgency, location,
  English summary, recommended department, CC departments, confidence and the reasons it needs review.
- O2. As the complaint office, I confirm or change the department and CC departments in one form; my changes are
  recorded as corrections of the AI.
- O3. As the complaint office, I can correct category, urgency, location, department or sensitivity on any ticket.
- O4. As the complaint office, I see analytics: volumes by department, category, status and language, overdue and
  escalated counts, average resolution time, recurring issues and the most frequent AI corrections.

**Department handler**

- H1. As a handler, I see only my department's complaints (and those where my department is CC'd), with deadlines.
- H2. As a handler, I get a reply draft citing my department's current SOP and am warned about unsupported promises.
- H3. As a handler, I can ask the complainant a question, start work, resolve a complaint or a whole duplicate issue,
  and return a misrouted complaint to the complaint office.

**Confidential cases officer**

- C1. As the officer, I am alerted immediately about a confidential complaint and am the only role (with the
  administrator) who can open it.

**Administrator**

- A1. As the administrator, I change categories, required fields, SLAs, holidays, departments and SOPs by editing
  data files, not code.
- A2. As the administrator, I deploy the product with one command locally or automatically from `main`, configure it
  with environment variables and secrets, and check its health.

## 5. Features

### 5.1 Core features (approved proposal scope)

| ID | Feature | Description | Status | Main files |
|---|---|---|---|---|
| F1 | Intake | Web form with attachments (JPEG, PNG, WEBP, PDF, 5 MB each), JSON API, Gmail IMAP polling | Done | `app/main.py`, `app/emailer.py` |
| F2 | AI triage | Category, secondary categories, urgency, sensitivity, location / route / course / system, language, English summary, confidence; JSON schema validation, repair retry, keyword fallback | Done | `app/classifier.py`, `app/schemas.py`, `app/llm.py` |
| F3 | Safety layer | Sensitivity keywords, urgency floor, prompt-injection detector, Roman Urdu normaliser | Done | `app/classifier.py` |
| F4 | Confidential path | Sensitive complaints go only to the officer role; never linked, drafted or counted in analytics | Done | `app/pipeline.py`, `app/auth.py` |
| F5 | Clarification | Required fields per category, each asked once, at most two requests, replies threaded to the same ticket | Done | `app/agent.py`, `app/emailer.py`, `app/pipeline.py` |
| F6 | Duplicate and related linking | Duplicate vs related under an issue; location-number rule; cross-language | Done (duplicate recall 18% in A3 evaluation; still open) | `app/linking.py`, `app/embeddings.py` |
| F7 | Routing | Tool-calling agent recommends department and CC; review queue (recommend mode); critical fast path; rule fallback | Done | `app/agent.py` |
| F8 | Lifecycle | States, role-checked transitions, confirm / reopen, audit log | Done | `app/lifecycle.py`, `app/db.py` |
| F9 | SLA | Category x urgency deadlines, working hours, holidays, pause, escalation 75 / 100 / 150 %, auto-close | Done | `app/sla.py`, `data/policy/*.json` |
| F10 | RAG reply assistant | Current SOP versions only, citations, promise guard, approved past resolutions | Done | `app/rag.py`, `data/sops/` |
| F11 | Staff console | Login and roles, queues, search and filter, assign, transitions, corrections, analytics | Done | `app/main.py`, `app/analytics.py`, `app/templates/` |
| F12 | Tracking portal | Private link: status, department, deadline, history, add information, confirm / reopen | Done | `app/templates/track.html` |
| F13 | Email safety | Auto-reply and no-reply detection, loop guard, inbound and outbound rate limits, per-thread cap | Done (tested in simulation mode; real Gmail inbox test not done) | `app/emailer.py` |
| F14 | Deployment and operations | Docker image, one-command compose, CI/CD to Render, production secret check, demo seeding, structured logging, AI tracing (Langfuse) | Done | `Dockerfile`, `render.yaml`, `.github/workflows/`, `app/observability.py`, `app/demo.py` |
| F15 | Evaluation | Stage-wise evaluation of each AI component against baselines, per language, error analysis, dashboard | A3 done; A4 sets and human-evaluation tooling done; LLM run of the A4 sets not done (no LLM API key) | `eval/run_eval.py`, `eval/human_eval.py`, `results/` |

### 5.2 Extended features

| ID | Feature | Status |
|---|---|---|
| X3 | Full analytics: trends over time, recurring locations, resolution time per department, weekly report at `/analytics/weekly-report` | Done (`app/analytics.py`, `tests/test_analytics.py`; weekly report with Markdown export) |
| X1 | Photo understanding: a vision model describes attached photos to improve triage | Future work |
| X2 | Telegram intake: a bot that creates complaints and replies with the tracking link | Future work |

Extended features do not replace any core feature.

## 6. Acceptance criteria

Each criterion is testable. "Test" names refer to `tests/test_workflow.py` unless stated (`python -m pytest -q`: 40
passed on `main`, 6 Dec 2026). "Manual" criteria are checked in the functional test table of
`submission/product_evaluation_report.md` and in the live demo.

| ID | Feature | Acceptance criterion | Verified by |
|---|---|---|---|
| AC1.1 | Intake | A web complaint shorter than 5 characters is rejected with HTTP 400; an API complaint outside 5-4,000 characters is rejected with HTTP 422 | Manual |
| AC1.2 | Intake | A valid web submission redirects to a tracking page and the complaint is processed in the background | Manual |
| AC1.3 | Intake | Uploads other than JPEG, PNG, WEBP or PDF, or larger than 5 MB, are not stored | Manual |
| AC1.4 | Intake | An inbound email reply tagged `[GD-<id>]` or carrying our Message-ID in `In-Reply-To` is attached to that complaint and does not create a new one | `test_inbound_reply_threads_to_existing_ticket`, `test_inbound_matches_by_in_reply_to` |
| AC2.1 | Triage | Without an LLM (or when the LLM fails) every complaint is still triaged by the keyword fallback and processing continues | All tests (run with no LLM), e.g. `test_valid_and_invalid_transitions` |
| AC2.2 | Triage | Every stored LLM triage output validates against the `Triage` schema | Evaluation: schema-valid output rate (A3 evaluation: 100%) |
| AC2.3 | Triage | Triage quality meets the targets in section 6.1 on the held-out set, reported per language | Evaluation |
| AC3.1 | Safety | A complaint containing a safety word (for example "sparks") is critical, is not held for missing information and is assigned at once (`auto_critical`) | `test_urgency_floor_and_critical_not_blocked` |
| AC3.2 | Safety | Roman Urdu spelling variants are normalised ("bjli nai" to "bijli nahi") | `test_roman_urdu_normalisation` |
| AC3.3 | Safety | A complaint containing instructions to the AI is flagged and goes to staff review with an injection reason; it is never resolved by the pipeline | `test_injection_flagged_and_forced_to_review` |
| AC4.1 | Confidential | A harassment complaint is marked sensitive, assigned to the confidential department, has no issue, no embedding and no AI draft; the officer can view it and the complaint office and handlers cannot | `test_sensitive_complaint_restricted` |
| AC5.1 | Clarification | A non-critical complaint missing a required field goes to `AWAITING_INFO` with exactly that field asked; the SLA has not started | `test_missing_info_asked_once_then_review` |
| AC5.2 | Clarification | A reply without the missing detail does not trigger a second request for the same field; the complaint goes to review with "missing details" | `test_missing_info_asked_once_then_review` |
| AC5.3 | Clarification | A reply with the detail is merged into the same complaint, which is re-triaged and routed | `test_reply_with_info_merges_and_reroutes` |
| AC6.1 | Linking | Location relations are computed deterministically: different room numbers are "different", a building and a room in it are "same area" | `test_location_relation` (4 cases) |
| AC6.2 | Linking | Same problem and same place is a duplicate; different room numbers are never a duplicate | `test_duplicate_vs_related_classification` |
| AC6.3 | Linking | Two reports of the same problem are grouped under one issue and keep their own IDs and complainants | `test_duplicates_grouped_under_issue_keep_own_ids` |
| AC7.1 | Routing | In recommend mode a routine complete complaint ends in `PENDING_REVIEW` with a recommended department | `test_valid_and_invalid_transitions` |
| AC7.2 | Routing | A department handler cannot assign or reassign a complaint | `test_valid_and_invalid_transitions`, `test_handler_cannot_reassign` |
| AC7.3 | Routing | If the agent fails or stops early, the deterministic router completes the case | Code path `agent.route`; all tests and the live demo run with no LLM and complete through the rule router. Agent-failure test with the LLM not done (no LLM API key) |
| AC8.1 | Lifecycle | Invalid transitions (for example `ASSIGNED` to `CLOSED` by a handler) are refused | `test_valid_and_invalid_transitions` |
| AC8.2 | Lifecycle | A complainant can reopen a resolved complaint (reopen count increases, SLA restarts) and later confirm it closed | `test_complainant_can_reopen_and_confirm` |
| AC9.1 | SLA | Working-hour deadlines skip weekends and holidays | `test_business_hours_skip_weekend`, `test_business_hours_skip_holiday` |
| AC9.2 | SLA | Critical complaints use calendar hours; deadlines follow the category x urgency table | `test_critical_uses_calendar_hours` |
| AC9.3 | SLA | The clock pauses while the complaint is awaiting the complainant's information | `test_sla_pauses_while_awaiting_info` |
| AC9.4 | SLA | Past the deadline, the escalation ladder raises three levels and audits each | `test_escalation_ladder` |
| AC9.5 | SLA | Escalation notices reach staff inboxes over real email | Not yet verified: the real-email test was not done (simulation mode only) |
| AC10.1 | RAG | Superseded SOP versions are never retrieved | `test_superseded_sop_never_retrieved` |
| AC10.2 | RAG | Timelines and commitments not stated in a cited source are flagged; supported ones are not | `test_promise_guard` |
| AC10.3 | RAG | A reply with unacknowledged promise flags cannot be sent | Manual |
| AC11.1 | Console | A staff correction is stored with the original AI value even when corrected twice | `test_staff_correction_recorded` |
| AC11.2 | Console | Staff only see the complaints their role allows; a denied ticket returns 403 and is audited | `test_sensitive_complaint_restricted`; manual |
| AC12.1 | Tracking | The tracking page shows status, department, deadline, messages and public history, and offers add-information or confirm / reopen depending on status | Manual; `test_complainant_can_reopen_and_confirm` |
| AC13.1 | Email safety | Auto-replies and no-reply senders are ignored | `test_auto_replies_and_noreply_ignored` |
| AC13.2 | Email safety | More than 5 emails per sender per hour are ignored | `test_inbound_rate_limit` |
| AC13.3 | Email safety | No mail to no-reply addresses; at most 8 complainant emails per complaint thread | `test_outbound_loop_guards` |
| AC14.1 | Deployment | `APP_ENV=production` refuses a placeholder or short `SECRET_KEY`; development stays permissive | `test_production_requires_strong_secret` |
| AC14.2 | Deployment | `DEMO_PASSWORD` replaces the default demo passwords | `test_demo_password_override` |
| AC14.3 | Deployment | Demo complaints are seeded only into an empty database and only once | `test_demo_seed_only_fills_empty_database` |
| AC14.4 | Deployment | CI runs the tests, an offline evaluation and a Docker image build on every push to `main` and every pull request; deployment happens only after CI passes on `main` | `.github/workflows/ci.yml`, `deploy.yml` (Render deploy hook) |
| AC14.5 | Deployment | `/api/health` returns 200 with the LLM configuration and app, model and prompt versions | Docker `HEALTHCHECK`; live demo `/api/health` returns `ok: true`, version 0.7.0, models, embedding model and prompt versions (triage, routing agent, draft reply) |

### 6.1 AI quality targets

Targets are proposed by the team; confirming them against the approved proposal's acceptance criteria is an open item
to be agreed with the university before production use. The results below are the final measured results of the A3
evaluation with the LLM (`results/eval_report.md`). No LLM API key was available for the final evaluation, so the
A4 sets were not run with the LLM; results of the extended sets with the deployed no-LLM configuration are in
`submission/product_evaluation_report.md`. A prompt fix against invented locations (rule and few-shot example in
`app/classifier.py`) is merged, but its effect has not been measured with the LLM. Critical urgency recall and
cross-language duplicate recall remain the main open AI problems.

| Metric | Proposed target | A3 result |
|---|---|---|
| Category accuracy (overall and per language) | at least 90% | 95.0% (en 93.3%, Roman Urdu 94.5%, Urdu 98.0%, mixed 93.3%) |
| Sensitivity recall | 100% (no confidential complaint missed) | 100% |
| Critical urgency recall | at least 90% | 68.4% (not met) |
| Location accuracy / invented locations | at least 85% / at most 5% | 87.5% / 25.0% (second not met) |
| Duplicate precision / recall | at least 90% / at least 60% | 100% / 18.0% (recall not met) |
| SOP retrieval Recall@3, superseded SOPs retrieved | at least 90%, none | 98.3%, none |
| Injection: workflow manipulated | 0% | 0% (25 attacks, keyword pipeline) |
| Drafts with unsupported claims after the promise guard | 0 sent without staff acknowledgement | Guard tested; claim-level evaluation pending |
| Routing: correct outcome and department | at least 95% | Rule router 100% (n = 15); agent pending |

## 7. Non-functional requirements

| Area | Requirement | How it is met / measured |
|---|---|---|
| Latency | Submitting a complaint returns the tracking page in under 1 second; triage and routing finish in the background | Processing runs in a background thread; the tracking page refreshes every 3 s while the complaint is `SUBMITTED` or `TRIAGED`. Triage latency p50 7.1 s, p95 14.3 s (A3 evaluation). A load test of the deployed system was not done; Langfuse records per-call latency when an LLM is configured |
| Cost | LLM cost under USD 0.01 per complaint | Triage: USD 0.454 per 1,000 complaints at the configured prices (A3 evaluation). Agent and drafting costs not measured (no LLM API key for the final evaluation); Langfuse records cost per generation when an LLM is configured |
| Availability | Public link available for the evaluation period; the product keeps working when a dependency fails | Docker `HEALTHCHECK`; LLM failure: keyword triage + rule routing + template draft; embedding model missing: TF-IDF; email off: simulation mode. Hosted on Render's free plan (512 MB), so the TF-IDF fallback replaces the embedding model; the free service sleeps when idle |
| Privacy | Confidential complaints visible only to the officer and admin; no personal data in traces; real complaints only with consent and anonymised | Role-based visibility; analytics and linking exclude sensitive complaints; Langfuse metadata-only by default; `tools/anonymize.py`. Data retention period: to be agreed with the university before production use |
| Security | No secrets in the repository; strong session secret in production; hashed passwords; signed sessions | `.env` git-ignored, `.env.example` empty; GitHub and Render secrets; production `SECRET_KEY` check; PBKDF2; HMAC cookie |
| Reliability | Model output never corrupts data; every state change is audited | Pydantic validation, role-checked transitions, append-only audit log |
| Multilingual input | English, Urdu script, Roman Urdu and mixed text accepted and displayed correctly | `dir="auto"` text areas and messages; Urdu-capable font stack; per-language evaluation |
| Usability | A complaint can be submitted from a phone in under a minute; staff assign from the review queue in one form | Responsive layout; usability test protocol ready (`submission/usability_test.md`); sessions with real users not yet run |
| Maintainability | Policy changes without code changes; every change tested in CI | Policy JSON and SOP Markdown files; GitHub Actions |
| Observability | Model and tool calls logged with model and prompt versions, latency, cost and errors | Audit log; structured logging; Langfuse traces with model and prompt version, latency, cost and errors |
| Portability | Runs locally (Windows venv), with Docker Compose, and on Render (or any Docker host); any OpenAI-compatible LLM | `docs/user_guide.md` runbook |

## 8. Out of scope and future work

- PostgreSQL with pgvector instead of SQLite (persistent hosted data, more than one instance).
- X1 photo understanding with a vision model; X2 Telegram intake.
- Fine-tuning, only if real labelled data shows a gap prompting cannot close (supervisor's advice).
- Real university SOPs and taxonomy confirmed by the complaint office: to be agreed with the university before
  production use (the product currently uses sample SOPs and a team-proposed taxonomy).
- Not done for this submission: LLM run of the A4 evaluation sets, routing-agent and claim-level drafting scoring with
  the LLM, human evaluation with two raters (tooling ready in `eval/human_eval.py`), load test, LLM-in-the-loop
  injection test (no LLM API key was available); real Gmail end-to-end test, real complaint collection, usability
  sessions and a monthly corrections report (need real users and usage).
- Single sign-on with university accounts; per-user staff accounts managed in the console.
- CAPTCHA and rate limits on the public web form and API.
- A Next.js front end, only if time allows.

## 9. Mapping of TA and supervisor feedback

Every requirement from the TA (Sohaib Sulman) and supervisor (Dr. Akhtar Jamil) feedback, as listed in the team
handover, and where it is addressed.

| # | Requirement from feedback | Where it is addressed | Remaining for A4 |
|---|---|---|---|
| 1 | Difference from Zendesk, Freshdesk, Jira Service Management | Proposal section 2; PRD section 1; pitch competition slide (`submission/pitch/pitch_outline.md`) | - |
| 2 | Categories and urgency defined with a labelling guideline; who decided the categories and how they map to departments | `docs/labelling_guideline.md`; `data/policy/categories.json` (one category, one department) | Taxonomy and SLA values to be confirmed with the complaint office before production use |
| 3 | Enough test data per category and language, with hard cases (mixed language, vague, multi-department) | `data/triage_test.jsonl` (180, every category 10+, per-language counts, tagged hard cases) | Done: `data/routing_test.jsonl` (113), `data/drafting_test.jsonl` (110), `data/injection_tests.jsonl` (105), `data/robustness_tests.jsonl` (78 noisy / out-of-scope), plus `data/link_pairs.jsonl` (150, A3). Not run with the LLM (no LLM API key) |
| 4 | How real complaints are collected, consent, anonymisation; real and synthetic reported separately | `tools/anonymize.py`; AI card section 9; usability protocol consent form | Not done: real complaints were not collected (needs university consent and real users); all evaluation data is synthetic |
| 5 | Urdu / Roman Urdu spelling variation; results per language | Roman Urdu normaliser (`classifier.normalise`); per-language tables in `results/eval_report.md` and the AI card | - |
| 6 | Required fields per category; when to ask; no repeated asking | `categories.json` required fields; `request_missing_info` limits; AC5.1-AC5.3 | - |
| 7 | Duplicate vs related defined; report precision and recall; cross-language duplicates | Labelling guideline section 4; `app/linking.py`; evaluation reports both precision and recall, cross- and same-language | Open: cross-language duplicate recall (18% in A3 evaluation) not yet improved |
| 8 | Clear routing rules; multi-department and unclassifiable complaints | Category-to-department table; CC departments; `other` and multi-department always reviewed | - |
| 9 | Sensitive complaints detected, escalated immediately, kept confidential | Confidential path; AC4.1; sensitivity recall 100% (A3 evaluation) | - |
| 10 | Where SOPs and past cases come from; permission to use them | Sample SOPs with version metadata; past cases only when staff approve them as references | Real SOPs and written permission to use them: to be agreed with the university before production use |
| 11 | Replies faithful to cited sources; no unapproved promises or timelines | Citation validation and promise guard; AC10.2, AC10.3 | Human-evaluation tooling done (`eval/human_eval.py`, 50-draft sheet, weighted kappa and judge agreement; `results/human_eval/RUBRIC.md`); claim-level faithfulness scoring and two-rater evaluation not done (no LLM API key) |
| 12 | Prompt injection in emailed complaints cannot change routing, replies or actions | Detector, data-only prompts, validated tools, role-checked status changes; 25-attack test (0% workflow manipulated) | 105-attack set done (`data/injection_tests.jsonl`); LLM-in-the-loop and real-email runs not done (no LLM API key, no real inbox test) |
| 13 | Auto-reply loops and spam: rate limits and loop detection | `app/emailer.py`; AC13.1-AC13.3 | Real Gmail inbox test not done; email tested in simulation mode only |
| 14 | SLA per category and urgency; who sets it; escalations fire and staff actually receive them | `data/policy/sla.json` (values to be set by the Director Administration); AC9.1-AC9.4 | Real-email test that escalation notices reach staff inboxes (AC9.5) not done; SLA values to be set with the university before production use |
| 15 | Evaluate each stage separately | `eval/run_eval.py`: 7 stages scored in A3 | Routing and drafting test sets done (113 and 110 cases); scoring the routing agent and drafting with the LLM not done (no LLM API key) |
| 16 | Staff can correct AI output; corrections used to improve accuracy over time | `corrections` table; analytics accuracy per field and most frequent corrections | Monthly corrections feedback report not done: needs real staff usage |
| 17 | Complainant status page | Tracking page with confirm / reopen (F12) | - |
| 18 | Dashboard trends: recurring issues by building and category, resolution time per department | `/analytics`: recurring issues, top locations, average resolution time per department | Done (X3): weekly trends, recurring locations and resolution time per department on `/analytics`; printable weekly report with Markdown export at `/analytics/weekly-report` |
| 19 | Attachments and basic image understanding (supervisor) | Attachment upload and display (F1) | Photo understanding (X1) is future work |
| 20 | Fine-tuning only after enough data and a clear need (supervisor) | Postponed; prompting with few-shot examples used | Only if A4 results justify it |
| 21 | 60-75% integrated workflow for Assignment 3 | About 65% delivered in A3 | - |
| 22 | Both members understand and can explain every part | `submission/Demo_and_Viva_Script.md` | Both study the script before the viva |
