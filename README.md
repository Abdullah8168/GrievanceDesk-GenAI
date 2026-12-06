# GrievanceDesk

AI-powered complaint triage, routing and tracking for universities, in English, Urdu and Roman Urdu.
AI-4009 Generative AI, Pure Product track. Abdullah Tahir (21i-0708), Abdullah Shoaib (21i-0645).

**Status:** Assignment 4 complete: deployed with CI/CD and AI tracing, analytics trends and weekly report,
extended evaluation sets, product documentation, demo paper and investor pitch. The full LLM evaluation of the
extended sets needs an LLM API key and is not yet run (see `submission/product_evaluation_report.md`).
**Live demo:** https://grievancedesk.onrender.com (staff console at `/login`, API docs at `/docs`, health at `/api/health`). It runs on Render's
free plan: the first request after a quiet period takes about a minute, the data is reset to the sample complaints
on every restart, and without an LLM key it uses keyword triage and rule routing (see [Deployment](#deployment)).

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

## Run locally

Requires Python 3.10–3.12 (PyTorch has no wheels for newer versions yet).

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # CPU-only build, much smaller
pip install -r requirements.txt
copy .env.example .env      # optional: add an LLM key, see API keys and accounts below
python -c "from app import embeddings; embeddings.embed(['warm-up'])"   # one-time model download (~470 MB)
uvicorn app.main:app --reload
```

- Complaint portal: http://localhost:8000
- Staff console: http://localhost:8000/login. Demo users: `office`/office123, `maintenance`/maintenance123
  (any department key + 123), `officer`/officer123 (confidential cases), `admin`/admin123.
  Set `DEMO_PASSWORD` to give all demo accounts one shared password instead.
- Analytics: /analytics · Evaluation: /eval · API docs: /docs · Health and versions: /api/health

Without an API key the app still runs (keyword triage + rule routing).

## Run with Docker

```powershell
copy .env.example .env      # add LLM_API_KEY and a random SECRET_KEY
docker compose up --build
curl http://localhost:8000/api/health
```

The image runs as a non-root user, has the embedding model built in, and stores the database and uploads in the
`appdata` volume. `.env` is never copied into the image (`.dockerignore`).

## Deployment

The public demo runs on **Render** (free plan, Docker) and is deployed by GitHub Actions:

1. `CI` (`.github/workflows/ci.yml`) runs on every pull request and every push to `main`: functional tests, an
   offline evaluation run (no LLM key, no embeddings, no email) and a Docker image build.
2. `Deploy` (`.github/workflows/deploy.yml`) runs only after CI succeeds on `main` and calls the Render deploy
   hook; Render builds the image from `render.yaml` and starts it. A Hugging Face Space target is also supported
   (Docker Spaces need a PRO plan).

One-time setup:

| Where | Name | Value |
|---|---|---|
| Render → New → Blueprint | `render.yaml` | public repository URL; creates the `grievancedesk` web service |
| Render → service → Environment | `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `DEMO_PASSWORD`, `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `PUBLIC_BASE_URL` | entered in the dashboard, kept out of the repository; `SECRET_KEY` is generated by Render |
| GitHub → Settings → Secrets → Actions | `RENDER_DEPLOY_HOOK_URL` | Render → service → Settings → Deploy Hook |
| GitHub (optional) | `HF_TOKEN` secret, `HF_SPACE_ID` variable | only for a Hugging Face Space |

The free plan has 512 MB of memory, which is not enough for the multilingual embedding model, so the Render
service sets `EMBEDDINGS_ENABLED=false` and uses the TF-IDF fallback for duplicate linking and SOP retrieval
(lower cross-language duplicate recall; the evaluation reports both). Free services sleep after inactivity, so the
first request can take about a minute. Storage is reset on every deploy and restart, so `DEMO_SEED=true` loads
sample complaints into the empty database. With `APP_ENV=production` the app refuses to start unless
`SECRET_KEY` is a random value of at least 32 characters. Until the deploy hook secret exists, the deploy job
skips with a notice.

## AI observability

With `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` set, every LLM call and every routing-agent tool call is
traced in Langfuse with the model, prompt version, latency, token usage, cost and errors, grouped per complaint.
Prompt versions are content hashes of each prompt, also shown on `/api/health`. Complaint text and model outputs
are **not** sent unless `LANGFUSE_CAPTURE_CONTENT=true` (use only with synthetic data). Without keys, tracing is
off and the app is unaffected. Application logs use Python `logging` (`LOG_LEVEL`).

## Configuration

All settings are environment variables, documented in `.env.example`. API keys and passwords live in `.env`
locally and in the host's secret settings (Render, GitHub Actions) when deployed; they are never committed.

### API keys and accounts

None of these is needed to start the app. Without an LLM key it runs with keyword triage and rule routing, and
without Langfuse keys tracing is off. Add them only for the features they unlock. Put each value in `.env` (copied
from `.env.example`) and never paste it into a commit, an issue or a chat.

| Variable(s) | Unlocks | How to get it |
|---|---|---|
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_SMALL_MODEL` | LLM triage, routing agent, reply drafting, LLM judge, full evaluation | Any OpenAI-compatible provider that serves a `gpt-oss` model. Create an API key in the provider's console and set `LLM_BASE_URL` to its OpenAI-compatible endpoint (for example Groq `https://api.groq.com/openai/v1`, Cerebras `https://api.cerebras.ai/v1`, OpenRouter `https://openrouter.ai/api/v1`), `LLM_MODEL` to the model id it lists (for example `gpt-oss-120b`; Groq and OpenRouter prefix it with `openai/`) and `LLM_SMALL_MODEL` to the smaller one. Some providers ask for a payment card before issuing a key or block sign-ups from some networks and university emails; use another provider if that happens |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | AI tracing | Create a free project at langfuse.com, then Settings, API Keys, create a key pair. `LANGFUSE_HOST` is the region host of the project (`https://cloud.langfuse.com` for EU, `https://us.cloud.langfuse.com` for US) |
| `SECRET_KEY` | Signed login sessions (required when `APP_ENV=production`) | Generate one: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `DEMO_PASSWORD` | One shared password for the demo staff accounts | Choose any strong value |
| `EMAIL_USER`, `EMAIL_PASS`, `EMAIL_ENABLED=true` | Real Gmail intake and notifications | A Gmail address and an App Password (Google Account, Security, 2-Step Verification, App passwords). Not needed for the demo: email is simulated by default |
| `RENDER_DEPLOY_HOOK_URL` (GitHub secret) | Automatic deployment to Render | Render, service, Settings, Deploy Hook |
| `HF_TOKEN` (GitHub secret), `HF_SPACE_ID` (variable) | Optional Hugging Face Space target | Hugging Face access token with write access (Docker Spaces need a paid plan) |
| `HF_ENDPOINT` | Optional mirror for the embedding-model download | Set to a mirror such as `https://hf-mirror.com` if the download is slow or blocked |

Check what is active with `GET /api/health` (`llm_configured`, `tracing`, `environment`).

## Evaluate

```powershell
python -m pytest -q                      # functional workflow tests (also run by CI)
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
