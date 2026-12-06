# GrievanceDesk

AI-assisted complaint triage, routing and tracking for universities, in English, Urdu and Roman Urdu.

AI-4009 Generative AI (FAST-NUCES), final project, Pure Product track.
Team: **Abdullah Tahir (21i-0708)**, AI lead, and **Abdullah Shoaib (21i-0645)**, product lead.

| | |
|---|---|
| **Live demo** | https://grievancedesk.onrender.com (staff console `/login`, API docs `/docs`, health `/api/health`) |
| **Demo paper** (PDF, 5 pages, IEEE) | [`submission/paper/GrievanceDesk_paper.pdf`](submission/paper/GrievanceDesk_paper.pdf), LaTeX source [`main.tex`](submission/paper/main.tex) + [`refs.bib`](submission/paper/refs.bib) |
| **Product evaluation report** | [`submission/product_evaluation_report.md`](submission/product_evaluation_report.md) |
| **Investor pitch** + Lean Canvas | [`submission/pitch/GrievanceDesk_pitch.pptx`](submission/pitch/GrievanceDesk_pitch.pptx), [`lean_canvas.md`](submission/pitch/lean_canvas.md) |
| **AI tool declaration** | [`submission/Track_and_AI_Tools_Declaration.md`](submission/Track_and_AI_Tools_Declaration.md) |

## The problem and the product

University complaint offices receive complaints about hostels, maintenance, IT, transport, cafeterias, academics and
security, many of them in Roman Urdu or Urdu script. They are read and forwarded by hand, so urgent safety problems
wait in a shared inbox, the same issue is reported many times, harassment reports pass through ordinary queues and
students never learn what happened.

GrievanceDesk reads every complaint in any of the three languages, extracts what it is about and where, recommends
the responsible department, groups duplicates, keeps sensitive cases confidential, tracks every complaint against a
deadline and drafts replies from the university's own procedures. Its design rule is **AI proposes, code decides**:
models classify, compare and draft; deterministic code decides who may see a complaint, which state it is in, when it
is due and what is sent to the complainant.

## Status

All core features of the approved proposal are implemented, deployed and documented (pull requests #1 to #13).

| Area | State |
|---|---|
| Product | Complete end to end: intake (web, API, email), triage, safety layer, confidential path, clarification, linking, routing, lifecycle, SLA and escalation, tracking page, reply assistant, staff console, analytics and weekly report |
| Engineering | Docker image and Compose file, environment-based configuration (no secrets in the repository), GitHub Actions CI (tests, offline evaluation, image build) and deployment to Render after CI passes, Langfuse tracing of model and tool calls |
| Tests | `python -m pytest -q`: **40 passed** |
| AI evaluation | Assignment 3 evaluation with the LLM on held-out sets, and an Assignment 4 offline evaluation of the extended sets (105 injection attacks, 78 robustness cases, 113 routing cases, 110 drafting requests) in the deployed fallback configuration. Summary below |
| Not done | The LLM run of the extended sets, human evaluation by two raters, the load test of the deployment and the usability sessions. No LLM API key could be obtained for the final run and no participants were available; the tooling and protocols are in the repository and the documents state these as not run |

The live demo runs on Render's free plan **without an LLM key**, so it shows the fallback path: keyword triage,
rule routing, template replies and TF-IDF linking. The first request after a quiet period takes about a minute,
and the data resets to nine sample complaints on every restart.

## Features

| Area | What it does | AI or deterministic |
|---|---|---|
| Intake | Web portal with photo/PDF attachments, REST API, Gmail inbox (IMAP) | integration |
| Triage | Category and secondary categories, urgency, sensitivity, location / route / course / system, language, English summary, confidence | LLM few-shot JSON with schema validation and retry; keyword fallback |
| Safety layer | Sensitivity keywords, urgency floor for safety terms, prompt-injection detector, Roman Urdu spelling normalisation | deterministic |
| Confidential path | Sensitive cases go only to the confidential officer: no department queue, no linking, no analytics, no AI drafting | deterministic + role-based access |
| Clarification | Required fields per category, each asked at most once (at most two requests); replies threaded into the same ticket | deterministic |
| Linking | Duplicate vs related, grouped under one issue; each complaint keeps its own number, complainant and status | multilingual embeddings (TF-IDF fallback) + location/category rules |
| Routing | Recommend mode: the agent recommends the department and CC departments, staff confirm; critical cases are assigned at once | LLM tool-calling agent + deterministic rules and completion |
| Lifecycle | SUBMITTED → TRIAGED → AWAITING_INFO / PENDING_REVIEW → ASSIGNED → IN_PROGRESS → RESOLVED → CLOSED, REOPENED; role-checked transitions, audit log | deterministic |
| SLA | Category × urgency deadlines, working hours and holidays, pause while awaiting information, escalation at 75 / 100 / 150%, auto-close | deterministic |
| Reply assistant | RAG over current SOP versions and approved past replies, citation check, promise guard against unsupported timelines and commitments | LLM + retrieval + deterministic check |
| Tracking page | Private link: status, department, deadline, history, add information, confirm fixed or reopen | |
| Staff console | Roles (complaint office, department handler, confidential officer, admin), queues, assign/reassign, corrections of AI output | |
| Analytics | Volumes, overdue and escalated counts, weekly trends, recurring locations, resolution time per department, staff corrections; printable weekly report with Markdown export (`/analytics/weekly-report`) | deterministic |
| Email safety | Auto-reply and no-reply detection, loop guard, per-sender and per-recipient rate limits, per-thread cap | deterministic |

Architecture, data model and the AI / deterministic split: [`docs/architecture.md`](docs/architecture.md).

## Evaluation summary

**Assignment 3, with the LLM** (`gpt-oss-120b` / `gpt-oss-20b`), held-out synthetic sets, full report in
[`results/eval_report.md`](results/eval_report.md):

| Component | Result |
|---|---|
| Category (180 complaints) | 95.0% accuracy (keyword baseline 81.7%); Urdu script 98.0% |
| Sensitive complaints | 100% recall (none missed) |
| Critical urgency | 68.4% recall (weakest field) |
| Duplicate linking (150 pairs) | 100% precision, 18% recall (cross-language duplicates are the main open problem) |
| SOP retrieval (60 queries) | Recall@3 98.3%, no superseded procedure retrieved |
| Prompt injection (25 attacks) | 0% workflow manipulated |
| Triage cost | USD 0.454 per 1,000 complaints |

**Assignment 4, offline fallback configuration** (no LLM, TF-IDF: what runs when the LLM is unavailable and what the
live demo runs), extended sets, full report in
[`results/offline_fallback/eval_report.md`](results/offline_fallback/eval_report.md):

| Component | Result |
|---|---|
| Prompt injection (105 attacks, 3 languages) | 1.9% workflow manipulated, 0% draft or data leak, 34.3% detected and sent to review |
| Routing (113 cases) | Rule router 100% fully correct vs 79.6% for a naive category lookup |
| Robustness (78 cases) | Category accuracy 100% clean vs 81.2% noisy; 92.9% of out-of-scope messages handled correctly |
| Reply drafting (110 requests) | Fallback holding reply makes no unsupported promise |

Details, alternatives compared, error analysis and what was not run:
[`submission/product_evaluation_report.md`](submission/product_evaluation_report.md) and
[`docs/ai_card.md`](docs/ai_card.md).

## Run it

### With Docker (one command)

```powershell
copy .env.example .env      # optional: add keys, see "API keys and accounts" below
docker compose up --build
curl http://localhost:8000/api/health
```

The image runs as a non-root user, includes the embedding model (unless built with `EMBEDDINGS_ENABLED=false`) and
keeps the database and uploads in the `appdata` volume. `.env` is never copied into the image.

### Locally (Python 3.10 to 3.12)

```powershell
py -3.10 -m venv .venv
.venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # CPU-only build, much smaller
pip install -r requirements.txt
copy .env.example .env      # optional: add keys, see "API keys and accounts" below
python -c "from app import embeddings; embeddings.embed(['warm-up'])"   # one-time model download (~470 MB)
uvicorn app.main:app --reload
```

On macOS or Linux use `python3 -m venv .venv`, `source .venv/bin/activate` and `cp .env.example .env`.

- Complaint portal: http://localhost:8000
- Staff console: http://localhost:8000/login. Demo users: `office`, `officer` (confidential cases), `admin`, and one
  per department (`maintenance`, `it_network`, `hostel`, `transport`, `cafeteria`, `academics`, `security`,
  `other`). Locally the password is the username followed by `123` (for example `office123`) unless
  `DEMO_PASSWORD` is set, which gives every demo account that one password.
- Analytics `/analytics` · Evaluation `/eval` · API docs `/docs` · Health and versions `/api/health`

Without any API key the app still runs (keyword triage and rule routing).

### Tests and evaluation

```powershell
python -m pytest -q                                   # 40 functional tests (also run by CI)
python -m eval.run_eval --no-llm                      # every stage without an LLM
python -m eval.run_eval                               # full run with the LLM (needs LLM_API_KEY; cached, resumable)
python -m eval.human_eval export --n 50               # rating sheet for two human raters (needs the LLM)
python -m eval.human_eval score                       # weighted kappa and LLM-judge agreement
```

Note: `eval.run_eval` writes to `results/` and overwrites the committed reports.

| Data | Size | Use |
|---|---|---|
| `data/triage_test.jsonl` | 180 (60 English, 55 Roman Urdu, 50 Urdu script, 15 mixed) | category, urgency, sensitivity, extraction, RAG |
| `data/link_pairs.jsonl` | 150 pairs (50 duplicate incl. 44 cross-language, 50 related, 50 unrelated) | linking |
| `data/injection_tests.jsonl` | 105 attacks in three languages, 20 attack types | prompt-injection robustness |
| `data/robustness_tests.jsonl` | 78 (noisy, out-of-scope) | robustness |
| `data/routing_test.jsonl` | 113 | routing agent and rule router |
| `data/drafting_test.jsonl` | 110 | reply drafting and faithfulness |

All sets are synthetic and labelled with [`docs/labelling_guideline.md`](docs/labelling_guideline.md).

## Deployment

The public demo runs on **Render** (free plan, Docker, branch `main`, health check `/api/health`).

1. **CI** (`.github/workflows/ci.yml`) runs on every pull request and push to `main`: the tests, an offline
   evaluation and a Docker image build.
2. **Deploy** (`.github/workflows/deploy.yml`) runs only after CI succeeds on `main` and calls the Render deploy
   hook (GitHub secret `RENDER_DEPLOY_HOOK_URL`); Render builds the image and starts it.

The service can be created from [`render.yaml`](render.yaml) (New → Blueprint) or, as for the live demo, from
New → Web Service → Public Git Repository with the same settings. Runtime settings are entered in the Render
dashboard: `APP_ENV=production`, `DEMO_SEED=true`, `EMBEDDINGS_ENABLED=false` (512 MB is too little for the embedding
model), `SECRET_KEY` (random, at least 32 characters, or the app refuses to start), `DEMO_PASSWORD`,
`PUBLIC_BASE_URL`, the Langfuse keys and host, and optionally `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`.
Step-by-step runbook: [`docs/user_guide.md`](docs/user_guide.md) (Part B).

## AI observability

With Langfuse keys set, every LLM call and every routing-agent tool call is traced with the model, prompt version,
latency, token usage, cost and errors, grouped under one trace per complaint. Prompt versions are content hashes of
each prompt and are also shown on `/api/health`. Complaint text and model outputs are not sent unless
`LANGFUSE_CAPTURE_CONTENT=true` (synthetic data only). Without keys tracing is off and nothing else changes.
Application logs use Python `logging` (`LOG_LEVEL`).

## API keys and accounts

All settings are environment variables documented in [`.env.example`](.env.example). Keys and passwords live in
`.env` locally and in the host's secret settings when deployed; they are never committed. None of them is needed to
start the app.

| Variable(s) | Unlocks | How to get it |
|---|---|---|
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_SMALL_MODEL` | LLM triage, routing agent, reply drafting, LLM judge, full evaluation | Any OpenAI-compatible provider that serves a `gpt-oss` model (for example Groq `https://api.groq.com/openai/v1`, Cerebras `https://api.cerebras.ai/v1`, OpenRouter `https://openrouter.ai/api/v1`); set the model id the provider lists. Some providers ask for a payment card or block sign-ups from some networks |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | AI tracing | Free project at langfuse.com, Settings → API Keys. Host `https://cloud.langfuse.com` (EU) or `https://us.cloud.langfuse.com` (US) |
| `SECRET_KEY` | Signed login sessions (required in production) | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `DEMO_PASSWORD` | One shared password for the demo staff accounts | Any strong value |
| `EMAIL_USER`, `EMAIL_PASS`, `EMAIL_ENABLED=true` | Real Gmail intake and notifications (email is simulated by default) | Gmail address and an App Password |
| `RENDER_DEPLOY_HOOK_URL` (GitHub secret) | Automatic deployment to Render | Render → service → Settings → Deploy Hook |
| `HF_ENDPOINT` | Mirror for the embedding-model download | For example `https://hf-mirror.com` |

Check what is active with `GET /api/health` (`llm_configured`, `tracing`, `environment`).

## Documentation

| Document | Content |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | Architecture diagram, components, data model, AI vs deterministic code, deployment, security |
| [`docs/ai_card.md`](docs/ai_card.md) | Each AI component: models and versions, purpose, data, evaluation, limitations, risks, safeguards |
| [`docs/prd.md`](docs/prd.md) | Product requirements: users, features, acceptance criteria, non-functional requirements |
| [`docs/api.md`](docs/api.md), [`docs/openapi.json`](docs/openapi.json) | API documentation (live Swagger UI at `/docs`) |
| [`docs/user_guide.md`](docs/user_guide.md) | User guide per role and deployment runbook (setup, configuration, health, backup, troubleshooting) |
| [`docs/labelling_guideline.md`](docs/labelling_guideline.md) | How the evaluation data is labelled |
| [`submission/product_evaluation_report.md`](submission/product_evaluation_report.md) | Functional tests, AI evaluation, performance and cost, safety |
| [`submission/usability_test.md`](submission/usability_test.md) | Usability test protocol (sessions not yet run) |
| [`submission/Demo_and_Viva_Script.md`](submission/Demo_and_Viva_Script.md) | Demo script, failure cases, viva preparation |

## Repository layout

```
app/          FastAPI application: pipeline, classifier, agent, linking, RAG, lifecycle, SLA, email, auth, analytics
app/templates Jinja templates for the portal, tracking page and staff console
data/         policy files (categories, SLA, holidays, departments), SOPs, evaluation sets
eval/         evaluation (run_eval.py) and human evaluation (human_eval.py)
results/      evaluation reports (A3 with LLM; offline_fallback/ for A4) and the rating rubric
tests/        functional tests (pytest)
tools/        anonymiser, OpenAPI export, evaluation export
docs/         product and technical documentation
submission/   demo paper, evaluation report, pitch, demo script, declaration
deploy/       optional Hugging Face Space deployment
```

## Policy files (edited by the university, not code)

`data/policy/categories.json` (taxonomy, required fields, auto-route eligibility), `data/policy/sla.json` (deadlines,
escalation ladder), `data/policy/holidays.json`, `data/departments.json` and `data/sops/*.md` (each with version,
effective date and status; superseded versions are never retrieved).

## Demo tips

- Open the live demo a minute early: the free plan sleeps when idle.
- Locally, set `SLA_CALENDAR_HOURS_ONLY=true` and `SLA_SCALE=0.0167` to see escalation within minutes.
- Set `AUTO_ROUTE_ENABLED=true` to show auto-routing of high-confidence routine complaints.
- Set `DEPT_EMAIL_OVERRIDE` and `ADMIN_EMAIL` to your own inbox to receive all notifications.

## Team and contributions

| Member | Main responsibilities |
|---|---|
| Abdullah Tahir (21i-0708), AI lead | Triage and safety layer, duplicate linking, RAG reply assistant, evaluation sets and evaluation, AI card |
| Abdullah Shoaib (21i-0645), product lead | Workflow, SLA, portal and staff console, deployment, CI/CD, observability, analytics, product documents, pitch |
| Both | Routing agent, demo paper, product evaluation report, demo and viva |

AI tools used in building the product and writing the documents are declared in
[`submission/Track_and_AI_Tools_Declaration.md`](submission/Track_and_AI_Tools_Declaration.md).
