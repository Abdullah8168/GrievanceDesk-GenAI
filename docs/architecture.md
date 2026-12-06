# GrievanceDesk architecture

GrievanceDesk is a multilingual (English, Urdu, Roman Urdu) complaint triage, routing and tracking product for
universities. This document describes the system architecture, the components and their responsibilities, the data
model, which parts use AI and which use deterministic code, the deployment view and the security model.

**Scope of this document.** It describes the code on `main`, including the hardened container, structured logging,
demo seeding, Langfuse tracing, CI and the deployment to Render (https://grievancedesk.onrender.com). Evaluation
figures are in `submission/product_evaluation_report.md` and `docs/ai_card.md`.

| Related document | Content |
|---|---|
| [`docs/ai_card.md`](ai_card.md) | Models, evaluation, limitations and safeguards of each AI component |
| [`docs/prd.md`](prd.md) | Users, features, acceptance criteria, non-functional requirements |
| [`docs/api.md`](api.md) | HTTP endpoints and examples (generated schema in `docs/openapi.json`) |
| [`docs/user_guide.md`](user_guide.md) | Per-role guides and deployment runbook |
| [`docs/labelling_guideline.md`](labelling_guideline.md) | Category, urgency, sensitivity and duplicate definitions |

## 1. Design principle: AI proposes, code decides

Language understanding is done by models: reading a complaint in any of the three languages, classifying and
extracting fields, choosing which routing tools to call, finding similar complaints, and drafting a reply. Everything
that has a consequence is done by deterministic code: required fields, permissions, state changes, deadlines,
escalations, who may see a complaint, and whether a draft may be sent. A model output is never written to the
database until it has passed a Pydantic schema, and a model can never change a complaint's status directly.

## 2. System context

```mermaid
flowchart LR
    student(["Student / complainant"])
    staff(["Staff: complaint office,<br/>department handlers,<br/>confidential officer, admin"])
    mailbox(["Student email client"])

    subgraph container["GrievanceDesk container (FastAPI on port 8000)"]
        web["Web layer<br/>app/main.py"]
        core["Workflow core<br/>pipeline, classifier, agent,<br/>linking, rag, lifecycle, sla"]
        workers["Background threads<br/>complaint worker, SLA monitor,<br/>IMAP poller"]
        store[("SQLite database<br/>DB_PATH")]
        uploads[("Attachments<br/>UPLOAD_DIR")]
        files[/"Policy and SOP files<br/>data/policy, data/sops,<br/>data/departments.json"/]
        emb["Embedding model (local, CPU)<br/>paraphrase-multilingual-MiniLM-L12-v2"]
    end

    llm["LLM API (OpenAI-compatible)<br/>default: Groq, openai/gpt-oss-120b"]
    gmail["Gmail SMTP / IMAP<br/>(optional, EMAIL_ENABLED)"]
    trace["Langfuse Cloud<br/>(optional traces)"]

    student -->|"web form, tracking link"| web
    staff -->|"staff console (session cookie)"| web
    mailbox <-->|"complaints and replies"| gmail
    web --> core
    workers --> core
    core --> store
    core --> uploads
    core --> files
    core --> emb
    core -->|"triage, routing agent, drafting"| llm
    core <-->|"send / poll"| gmail
    core -.->|"metadata only by default"| trace
```

## 3. Components and responsibilities

```mermaid
flowchart TB
    subgraph web["app/main.py (FastAPI)"]
        portal["Public portal<br/>/, /submit, /track/{token}"]
        console["Staff console<br/>/login, /dashboard, /ticket/{cid}, /analytics"]
        api["JSON API<br/>/api/complaints, /api/track/{token}, /api/health"]
    end
    pipeline["pipeline.py<br/>workflow orchestration"]
    classifier["classifier.py<br/>LLM triage, keyword baseline,<br/>safety layer, required fields"]
    llm["llm.py<br/>client, JSON validation, retry, usage"]
    schemas["schemas.py<br/>Triage, DraftReply, ClaimCheck"]
    agent["agent.py<br/>routing agent + tools,<br/>deterministic router"]
    linking["linking.py<br/>duplicate / related"]
    embeddings["embeddings.py<br/>sentence embeddings,<br/>TF-IDF fallback"]
    rag["rag.py<br/>SOP retrieval, drafting,<br/>promise guard"]
    lifecycle["lifecycle.py<br/>states, role-checked transitions"]
    sla["sla.py<br/>deadlines, pause,<br/>escalation, auto-close"]
    emailer["emailer.py<br/>SMTP/IMAP, threading,<br/>loop and rate guards"]
    auth["auth.py<br/>sessions, roles, visibility"]
    analytics["analytics.py<br/>volumes, overdue, corrections"]
    db["db.py<br/>SQLite access, audit log"]

    portal --> pipeline
    api --> pipeline
    console --> pipeline
    console --> auth
    console --> analytics
    pipeline --> classifier
    pipeline --> linking
    pipeline --> agent
    pipeline --> rag
    pipeline --> lifecycle
    classifier --> llm
    llm --> schemas
    rag --> llm
    rag --> embeddings
    linking --> embeddings
    agent --> lifecycle
    agent --> emailer
    lifecycle --> sla
    sla --> emailer
    pipeline --> db
    lifecycle --> db
    emailer --> db
```

| Module | Responsibility | AI or deterministic |
|---|---|---|
| `app/main.py` | FastAPI app: public portal and tracking page, staff console (Jinja2 templates), JSON API, attachment upload validation, start-up (database, demo users, SLA monitor, IMAP poller) | Deterministic |
| `app/pipeline.py` | End-to-end workflows: new complaint, complainant reply, confidential path, staff reply, resolve (single or whole issue), complainant confirm/reopen, staff corrections. A process-wide lock serialises complaint processing so duplicate linking stays consistent | Deterministic orchestration of AI calls |
| `app/classifier.py` | Triage: LLM few-shot classification and extraction; keyword/regex baseline (also the fallback); safety layer (sensitivity keywords, urgency floor, prompt-injection patterns, Roman Urdu spelling normaliser); required-field check per category | AI + deterministic |
| `app/llm.py` | Thin client for any OpenAI-compatible API (Groq by default): JSON mode, Pydantic validation, one repair attempt with the validation error, token and latency accounting, cost estimate | Deterministic wrapper |
| `app/schemas.py` | Pydantic contracts for every model output the software consumes: `Triage`, `DraftReply`, `ClaimCheck` | Deterministic |
| `app/agent.py` | Routing agent: the LLM chooses among six tools (`check_links`, `get_routing_rules`, `get_missing_fields`, `request_missing_info`, `submit_routing`, `send_acknowledgement`); every tool is validated code. Confidence and review reasons are computed in code. A deterministic router completes any case the agent leaves unfinished and is the router when no LLM is configured | AI (tool choice) + deterministic (effects) |
| `app/linking.py` | Duplicate vs related classification against non-sensitive, not-closed complaints from the last 14 days (duplicates only with unresolved ones): embedding similarity plus deterministic location and category rules; issue grouping | AI (embeddings) + deterministic |
| `app/embeddings.py` | Local multilingual sentence embeddings (`sentence-transformers`), L2-normalised; character n-gram TF-IDF fallback if the model cannot load | AI (embedding model) |
| `app/rag.py` | Section-aware chunking of SOP files, version filtering (superseded or not-yet-effective documents are never retrieved), department-filtered dense retrieval, staff-approved past resolutions, cited reply drafting, deterministic promise guard | AI + deterministic |
| `app/lifecycle.py` | Complaint states and the transition table with the roles allowed for each transition; every transition is audited | Deterministic |
| `app/sla.py` | Deadline per category and urgency, working hours (Mon-Fri 09:00-17:00 PKT) and holidays, calendar hours for critical cases, pause while awaiting information, department first-response timer, escalation ladder at 75 / 100 / 150 %, auto-close of unconfirmed resolutions | Deterministic |
| `app/emailer.py` | Gmail SMTP out and IMAP in; `[GD-<id>]` subject tags and Message-ID threading; auto-reply and no-reply detection, loop guard, inbound and outbound rate limits, per-thread cap; simulation mode when email is disabled | Deterministic |
| `app/auth.py` | PBKDF2 password hashing, HMAC-signed session cookie, roles and row-level visibility rules | Deterministic |
| `app/analytics.py` | Volumes by department, category, status and language; overdue and escalated counts; average resolution time per department; recurring issues; staff-correction report (confidential complaints excluded) | Deterministic |
| `app/db.py` | SQLite schema and access helpers, JSON-encoded list fields, audit and message logging, rate-limit log | Deterministic |
| `app/demo.py` | Seeds nine sample complaints into an empty database at start-up when `DEMO_SEED=true` | Deterministic |
| `app/observability.py` | Langfuse tracing of LLM generations and agent tool calls (model, prompt version, latency, tokens, cost, errors) under one `complaint.process` trace; prompt versions are content hashes also shown on `/api/health`; complaint text and model outputs are sent only when `LANGFUSE_CAPTURE_CONTENT=true`; a no-op without keys | Deterministic |
| `eval/run_eval.py` | Stage-wise offline evaluation of every AI component against baselines; LLM predictions cached in `results/cache/` | Evaluation (uses an LLM judge for drafting) |

Policy is data, not code: `data/policy/categories.json` (taxonomy, required fields, auto-route eligibility),
`data/policy/sla.json` (deadlines, escalation ladder, working hours), `data/policy/holidays.json`,
`data/departments.json` (names and notification addresses) and `data/sops/*.md` (each with a
`<!-- meta: version=... effective=... status=active|superseded -->` header) are edited by the university without code
changes.

## 4. Main workflow: a new web complaint

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant W as main.py
    participant P as pipeline.py
    participant C as classifier.py
    participant L as LLM API
    participant K as linking.py
    participant A as agent.py
    participant R as rag.py
    participant D as SQLite

    S->>W: POST /submit (text, name, email, files)
    W->>D: create complaint (SUBMITTED, random tracking token), store message and attachments
    W-->>S: 303 redirect to /track/{token}
    W->>P: process_new(cid) in a background thread
    P->>C: triage(text)
    C->>C: keyword baseline (always computed)
    C->>L: few-shot JSON triage
    L-->>C: JSON, validated against Triage schema (one repair retry)
    Note over C: LLM error or invalid output: keyword baseline is used
    C->>C: safety layer: sensitivity keywords, urgency floor, injection patterns
    C-->>P: Triage + metadata (method, model, latency, injection match)
    P->>D: save triage, required_missing and audit entry, status TRIAGED
    alt sensitive
        P->>D: assign to confidential officer, delete any embedding
        P-->>S: confidential acknowledgement (email if address given)
    else not sensitive
        P->>K: index embedding, find duplicates and related complaints
        K->>D: attach to issue / record related links
        P->>A: route(cid)
        loop up to 10 tool calls
            A->>L: chat with tool specs
            L-->>A: tool call
            A->>D: run validated tool, audit tool call
        end
        Note over A: submit_routing computes confidence and review reasons in code:<br/>critical = ASSIGNED at once, otherwise PENDING_REVIEW (recommend mode),<br/>missing required field = AWAITING_INFO (asked once)
        Note over A: agent error or unfinished case: deterministic router completes it
        A-->>S: acknowledgement with tracking link and deadline
        opt status ASSIGNED or PENDING_REVIEW
            P->>R: draft_reply(text, summary, department)
            R->>R: retrieve current SOP sections (department filter, score at least 0.20)
            R->>L: draft with numbered sources
            R->>R: drop invalid citations, run promise guard
            R->>D: save draft, sources, promise flags (staff must approve)
        end
    end
```

Other workflows follow the same pattern:

- **Complainant reply** (tracking page or email). A reply never creates a ticket. Email replies are matched by the
  `[GD-<id>]` tag, the `In-Reply-To` / `References` headers, or the sender's single complaint in `AWAITING_INFO`.
  If the complaint was waiting for information, the reply is appended to `full_text`, the complaint is re-triaged
  (sensitivity is never downgraded) and routed again; otherwise the assigned department is notified.
- **Staff review and assignment.** The complaint office confirms or overrides the recommendation in the review
  queue. An override of the AI recommendation is stored as a correction.
- **Resolution.** A handler resolves a complaint (or the whole linked issue); every complainant is asked to confirm
  on the tracking page. "No" reopens it and restarts the SLA; "Yes" closes it; no answer within 40 working hours
  closes it automatically.
- **SLA monitor.** A background thread checks every `SLA_CHECK_SECONDS` (default 30 s) and applies the escalation
  ladder and auto-close.
- **Email intake.** When `EMAIL_ENABLED=true`, a background thread polls the inbox every `IMAP_POLL_SECONDS`
  (default 60 s) for unseen messages whose subject contains "complaint" or a `GD-` tag.

## 5. Complaint lifecycle

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> TRIAGED: system
    TRIAGED --> AWAITING_INFO: required field missing
    TRIAGED --> PENDING_REVIEW: recommend mode / review reasons
    TRIAGED --> ASSIGNED: critical, sensitive, or auto-route
    AWAITING_INFO --> TRIAGED: complainant replies
    AWAITING_INFO --> PENDING_REVIEW: office takes over
    PENDING_REVIEW --> ASSIGNED: office confirms
    PENDING_REVIEW --> AWAITING_INFO: office asks
    PENDING_REVIEW --> CLOSED: not a complaint
    ASSIGNED --> IN_PROGRESS
    ASSIGNED --> RESOLVED
    ASSIGNED --> PENDING_REVIEW: handler returns misrouted case
    ASSIGNED --> AWAITING_INFO
    IN_PROGRESS --> RESOLVED
    IN_PROGRESS --> AWAITING_INFO
    IN_PROGRESS --> PENDING_REVIEW
    IN_PROGRESS --> ASSIGNED: office reassigns
    RESOLVED --> CLOSED: confirmed or auto-close
    RESOLVED --> REOPENED: complainant or office
    REOPENED --> IN_PROGRESS
    REOPENED --> RESOLVED
    REOPENED --> ASSIGNED
    CLOSED --> REOPENED: office
```

The allowed roles for every transition are defined in `lifecycle.TRANSITIONS`. `ESCALATED`, `SENSITIVE` and
`LINKED` are flags (`sla_level`, `sensitive`, `issue_id`), not states.

## 6. Data model

Storage is a single SQLite file (`DB_PATH`). List and dictionary fields are stored as JSON text
(`secondary_categories`, `required_missing`, `asked_fields`, `cc_departments`, `draft_sources`, `draft_flags`,
`extracted`). Timestamps are ISO 8601 UTC strings. Relationships are logical; the schema declares no foreign-key
constraints.

```mermaid
erDiagram
    COMPLAINTS ||--o{ MESSAGES : "conversation"
    COMPLAINTS ||--o{ AUDIT : "history"
    COMPLAINTS ||--o{ CORRECTIONS : "staff fixes"
    COMPLAINTS ||--o{ ATTACHMENTS : "files"
    COMPLAINTS ||--o| EMBEDDINGS : "vector"
    ISSUES ||--o{ COMPLAINTS : "groups duplicates"
    COMPLAINTS ||--o{ LINKS : "a_id or b_id"
    USERS ||--o{ CORRECTIONS : "username"

    COMPLAINTS {
        INTEGER id PK
        TEXT status
        TEXT tracking_token UK
        TEXT text
        TEXT full_text
        TEXT category
        TEXT urgency
        INTEGER sensitive
        INTEGER injection_flag
        TEXT department
        TEXT recommended_department
        INTEGER issue_id FK
        TEXT sla_due
        INTEGER sla_level
        TEXT draft_reply
    }
    ISSUES {
        INTEGER id PK
        TEXT title
        TEXT category
        TEXT location
        TEXT department
        TEXT status
    }
    LINKS {
        INTEGER id PK
        INTEGER a_id
        INTEGER b_id
        TEXT type
        REAL score
        TEXT reason
    }
    MESSAGES {
        INTEGER id PK
        INTEGER complaint_id FK
        TEXT direction
        TEXT channel
        TEXT body
        TEXT message_id
        INTEGER public
    }
    AUDIT {
        INTEGER id PK
        INTEGER complaint_id FK
        TEXT actor
        TEXT action
        TEXT detail
        INTEGER public
    }
    CORRECTIONS {
        INTEGER id PK
        INTEGER complaint_id FK
        TEXT username
        TEXT field
        TEXT ai_value
        TEXT new_value
    }
    USERS {
        TEXT username PK
        TEXT pw_hash
        TEXT role
        TEXT department
    }
    ATTACHMENTS {
        INTEGER id PK
        INTEGER complaint_id FK
        TEXT filename
        TEXT path
        TEXT content_type
        INTEGER size
    }
    EMBEDDINGS {
        INTEGER complaint_id PK
        TEXT vector
    }
```

| Table | Columns (from `app/db.py`) | Purpose |
|---|---|---|
| `complaints` | identity: `id`, `created_at`, `updated_at`, `source` (web / api / email / eval), `sender_name`, `sender_email`, `text` (original), `full_text` (original + information added later), `tracking_token` (unique), `status`; triage: `language`, `category`, `secondary_categories`, `urgency`, `location`, `extracted` (location, route, course, system), `summary`, `sensitive`, `sensitivity_reason`, `injection_flag`, `llm_confidence`, `keyword_category`, `confidence` (routing confidence computed in code), `triage_method` (llm / keyword_fallback), `triage_model`, `triage_latency_ms`; clarification: `required_missing`, `asked_fields`, `info_requests`; routing: `recommended_department`, `department`, `cc_departments`, `route_mode` (review / auto / auto_critical / sensitive / manual), `review_reason`, `routing_method` (agent / agent+deterministic_completion / rules), `issue_id`; SLA: `sla_calendar`, `sla_hours`, `sla_start`, `sla_due`, `sla_level`, `sla_paused_remaining`, `dept_assigned_at`, `dept_response_due`, `first_response_at`; resolution: `resolved_at`, `closed_at`, `reopen_count`, `draft_reply`, `draft_sources`, `draft_flags`, `reference_approved` | One row per complaint; each complaint keeps its own ID, complainant and status even when grouped under an issue |
| `issues` | `id`, `created_at`, `title`, `category`, `location`, `department`, `status` (OPEN / RESOLVED) | Groups duplicate complaints about the same problem at the same place |
| `links` | `id`, `created_at`, `a_id`, `b_id`, `type` (duplicate / related), `score`, `reason` | Explainable link between two complaints |
| `messages` | `id`, `complaint_id`, `ts`, `direction` (in / out), `channel` (portal / email), `sender`, `recipient`, `subject`, `body`, `message_id`, `in_reply_to`, `public` | Conversation thread; `message_id` is used for email threading; internal staff notifications have `public = 0` |
| `audit` | `id`, `complaint_id`, `ts`, `actor`, `action`, `detail` (JSON text), `public` | Append-only history: triage output, tool calls, status changes, escalations, emails, access denials. `public = 1` rows form the complainant's timeline |
| `corrections` | `id`, `complaint_id`, `ts`, `username`, `field`, `ai_value`, `new_value` | Staff corrections of AI output (category, urgency, location, department, sensitive); the original AI value is kept when a field is corrected twice |
| `users` | `username`, `pw_hash`, `role`, `department`, `email` | Staff accounts (seeded at start-up when the table is empty) |
| `attachments` | `id`, `complaint_id`, `ts`, `filename`, `path`, `content_type`, `size` | Uploaded photos and PDFs (files under `UPLOAD_DIR/<complaint id>/`) |
| `embeddings` | `complaint_id`, `vector` (JSON) | Linking vector of each non-sensitive complaint; deleted for confidential complaints |
| `rate_log` | `id`, `ts`, `key` (`in:<sender>` / `out:<recipient>`) | Sliding-window email rate limits |

Indexes: `complaints(status)`, `audit(complaint_id)`, `messages(complaint_id)`, `messages(message_id)`.

SOP chunks and their embedding matrix are not stored in the database; they are built in memory from `data/sops/` on
first use.

## 7. Where AI is used and where code decides

| Decision | AI part | Deterministic part (decides) | Fallback when the AI part fails |
|---|---|---|---|
| Category, secondary categories, urgency, location / route / course / system, language, summary | LLM few-shot JSON (`classifier.llm_triage`) | Pydantic `Triage` schema with allowed values; empty-value cleaning | Keyword/regex baseline (`keyword_triage`) |
| Sensitive (confidential path) | LLM flag | Keyword detector can only add the flag (OR); a reply can never remove it; confidential routing is code | Keyword detector |
| Critical urgency | LLM urgency | Urgency floor: safety words (spark, smoke, gas leak, behosh, ...) force critical | Keyword urgency rules + floor |
| Prompt injection | None (the LLM is told the complaint is data) | Regex detector in three languages; flagged complaints always go to staff review | Not applicable |
| Missing information | Extraction of the field | `categories.json` required fields; each field asked once; at most `MAX_INFO_REQUESTS` (2) requests; critical never waits | Not applicable |
| Duplicate / related | Multilingual embedding similarity | Location relation (different room/route/gate numbers are never duplicates), same category, thresholds, 14-day window, open complaints only | TF-IDF character n-gram similarity |
| Department | Agent chooses tools and proposes `primary_department` and CC | Tools validate department keys; duplicates follow the department already handling the issue; confidence and review reasons computed in code; recommend mode (`AUTO_ROUTE_ENABLED=false`) | Deterministic category-to-department router |
| Status changes | None | `lifecycle.TRANSITIONS` with role checks | Not applicable |
| SLA deadlines and escalation | None | `sla.json`, working hours, holidays, pause, ladder | Not applicable |
| Reply to the complainant | RAG retrieval + LLM draft with citations | Version filter, department filter, citation validation, promise guard; staff must send it; never drafted for confidential cases | No LLM configured: template holding reply with no commitments. LLM error: no draft is stored (audited) and staff write the reply |
| Who sees what | None | Role-based SQL visibility and per-request checks | Not applicable |

## 8. Deployment view

```mermaid
flowchart LR
    dev(["Developer"]) -->|"push / pull request"| gh["GitHub repository<br/>Abdullah8168/GrievanceDesk-GenAI"]
    subgraph actions["GitHub Actions"]
        ci["CI workflow (ci.yml)<br/>1. pytest (offline)<br/>2. eval --no-llm --quick --skip-tests<br/>3. Docker image build"]
        deploy["Deploy workflow (deploy.yml)<br/>runs after CI succeeds on a push to main<br/>(or manually)"]
    end
    gh --> ci
    ci -->|"success on main"| deploy
    deploy -->|"RENDER_DEPLOY_HOOK_URL secret"| space
    subgraph space["Render web service (Docker, free plan, render.yaml)"]
        image["Image: python:3.12-slim, CPU torch,<br/>TF-IDF fallback (no embedding model),<br/>non-root uid 1000, HEALTHCHECK /api/health"]
        secrets["Render environment: LLM_API_KEY, SECRET_KEY,<br/>APP_ENV=production, DEMO_PASSWORD,<br/>DEMO_SEED=true, LANGFUSE_*"]
        sqlite[("SQLite + uploads in /app/var<br/>(reset on restart, reseeded)")]
    end
    image --> llmapi["LLM API (OpenAI-compatible)"]
    image -.-> lf["Langfuse Cloud"]
    users(["Students and staff"]) -->|"HTTPS, grievancedesk.onrender.com"| space
```

| Element | Details |
|---|---|
| Container image | `Dockerfile`: `python:3.12-slim`, CPU-only PyTorch, `requirements.txt`, the embedding model downloaded at build time into `HF_HOME=/app/.cache/huggingface` (skipped when the build argument `EMBEDDINGS_ENABLED=false`), runtime data in `/app/var` (`DB_PATH=/app/var/grievancedesk.db`, `UPLOAD_DIR=/app/var/uploads`), non-root user `appuser` (uid 1000), `HEALTHCHECK` on `/api/health`, `uvicorn app.main:app` on `${PORT}` (8000) |
| Local / single-host | `docker compose up --build` starts the whole system with one command; `.env` provides configuration; the named volume `appdata` keeps `/app/var` across restarts |
| CI (`.github/workflows/ci.yml`) | On every push to `main`, every pull request and on demand: Python 3.12, offline environment (`LLM_API_KEY` empty, `EMBEDDINGS_ENABLED=false`, `EMAIL_ENABLED=false`), `python -m pytest -q`, `python -m eval.run_eval --no-llm --quick --skip-tests`, then a Docker image build (not pushed) |
| CD (`.github/workflows/deploy.yml`) | Triggered by a successful CI run for a push to `main`, or manually. The `render` job calls the Render deploy hook (repository secret `RENDER_DEPLOY_HOOK_URL`) with the commit SHA and skips with a notice when the secret is missing. An optional job uploads the repository to a Hugging Face Space (`HF_TOKEN` secret, `HF_SPACE_ID` variable) with `deploy/huggingface/upload_space.py`; Docker Spaces need a paid plan, so the demo does not use it |
| Hosted runtime | Render web service from `render.yaml` (Docker, free plan, 512 MB, health check `/api/health`, `autoDeploy: false`). Runtime secrets and the LLM and Langfuse settings are entered in the Render dashboard, never in the repository or the workflow. 512 MB cannot hold the multilingual embedding model, so the service sets `EMBEDDINGS_ENABLED=false` and uses the TF-IDF fallback. The disk is not persistent: the SQLite database starts empty after a restart and `DEMO_SEED=true` reseeds nine sample complaints. The free service sleeps when idle. Public URL: see the README |
| LLM provider | Any OpenAI-compatible endpoint (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`): Groq is the code default and was used for the Assignment 3 evaluation; the hosted demo has no LLM key and runs the keyword triage and rule routing fallback |
| Observability | Structured logging (`LOG_LEVEL`). Langfuse tracing of LLM generations and agent tool calls with model, prompt version (content hash of the fixed prompt), latency, tokens, cost and errors; prompt text and complaint content are not sent unless `LANGFUSE_CAPTURE_CONTENT=true`. `/api/health` shows the app version, models, embedding model, prompt versions and whether tracing is on |
| Email | Off by default (`EMAIL_ENABLED=false`): outgoing mail is recorded in the conversation as "simulated" so every workflow can be demonstrated. Real Gmail delivery needs `EMAIL_USER` and an App Password in `EMAIL_PASS` |

Future storage: PostgreSQL with pgvector to replace SQLite and the JSON-encoded vectors, which would also allow
persistent hosted data and more than one application instance. It is not part of the Assignment 4 deployment.

## 9. Security model

**Roles and visibility** (`app/auth.py`, `app/lifecycle.py`):

| Role | Account(s) | Sees | Can do |
|---|---|---|---|
| `complaint_office` | `office` | All non-confidential complaints | Review queue, assign and reassign, ask the complainant, close non-complaints, correct AI output, analytics |
| `dept_handler` | one per department key (`maintenance`, `it_network`, `hostel`, `transport`, `cafeteria`, `academics`, `security`, `other`) | Non-confidential complaints of their department or where they are CC'd | Start work, ask the complainant, resolve, return a misrouted case to review, reply; cannot reassign or correct the department |
| `sensitive_officer` | `officer` | Confidential complaints only | Full handling of confidential complaints, without AI drafting |
| `admin` | `admin` | Everything | Everything, including analytics |
| Complainant | none (tracking token) | Their own complaint's public timeline and messages | Add information, confirm fixed or reopen |

Denied access to a ticket returns 403 and writes an `access_denied` audit entry. Attachments are served only after
the same permission check.

**Confidential path.** A complaint is confidential if the LLM flags it or the keyword detector matches (recall
first). It is assigned to the `confidential` department, the officer is alerted, its embedding is deleted, and it is
excluded from linking, department queues, analytics, past-resolution retrieval and AI drafting. A complainant
reply never removes the flag. Staff can mark a complaint sensitive later through a correction, which removes it
from its issue and deletes its links, and (when it is under review or open) reassigns it to the officer.

**Authentication and sessions.** Passwords are hashed with PBKDF2-HMAC-SHA256 (120,000 iterations, 16-byte random
salt). The session cookie `gd_session` carries `username|expiry` signed with HMAC-SHA256 using `SECRET_KEY`; it is
`HttpOnly`, `SameSite=Lax` and valid for 12 hours. `APP_ENV=production` refuses to start
unless `SECRET_KEY` is at least 32 characters and not a placeholder, and `DEMO_PASSWORD` replaces the local
`<username>123` demo passwords.

**Tracking links.** Each complaint gets a random `secrets.token_urlsafe(16)` token (128 bits). Anyone with the link
can see that complaint's public timeline, so it is treated as a secret and shown only to the complainant.

**Untrusted input.** Complaint text is wrapped in `<complaint>` tags and the prompts state that it is data. Model
outputs must validate against schemas; tools validate their arguments; status changes go only through role-checked
code; injection-pattern matches force staff review. Uploads are limited to JPEG, PNG, WEBP and PDF, 5 MB each, with
sanitised random file names. Email: auto-replies and no-reply senders are ignored, inbound is limited to 5 messages
per sender per hour, outbound to 10 per recipient per hour and 8 complainant emails per complaint thread, and the
system never mails its own inbox.

**Secrets.** Configuration comes from environment variables (`.env` locally, which is git-ignored and excluded from
the Docker build context by `.dockerignore`). The repository contains only `.env.example` with empty values. CI runs
without any key. The deploy hook is a GitHub Actions secret (`RENDER_DEPLOY_HOOK_URL`); runtime secrets (`LLM_API_KEY`,
`SECRET_KEY`, `DEMO_PASSWORD`, `LANGFUSE_*`, `EMAIL_PASS`) are set in the Render dashboard. Langfuse receives metadata only unless
content capture is explicitly enabled for synthetic data.

**Known gaps** (accepted for the course deployment, listed for transparency):

- The public JSON intake (`POST /api/complaints`) and the web form have no rate limit or CAPTCHA; only email intake
  is rate-limited.
- Staff forms rely on the `SameSite=Lax` cookie and have no separate CSRF token.
- `/eval` and `/docs` are public (they contain no complaint data).
- Complaint processing runs in in-process threads; a complaint being processed while the container restarts stays
  in `SUBMITTED` or `TRIAGED` and is not retried automatically.
- SQLite and a single container mean one application instance; the hosted demo data is not persistent.

## 10. Configuration summary

All settings are environment variables read in `app/config.py`; the full reference with defaults is in
[`docs/user_guide.md`](user_guide.md#env-var-reference). The most important are `LLM_BASE_URL`, `LLM_API_KEY`,
`LLM_MODEL`, `LLM_SMALL_MODEL`, `EMBEDDINGS_ENABLED`, `EMBED_MODEL`, `AUTO_ROUTE_ENABLED`, `EMAIL_ENABLED`,
`SECRET_KEY`, `APP_ENV`, `DEMO_PASSWORD`, `DEMO_SEED`, `DB_PATH`, `UPLOAD_DIR` and `LANGFUSE_*`.
