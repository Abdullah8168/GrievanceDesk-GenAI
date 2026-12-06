# GrievanceDesk user guide and deployment runbook

Part A explains how each kind of user works with GrievanceDesk. Part B is the runbook for installing, deploying,
configuring, checking, backing up and troubleshooting it.

| Where | Local | Hosted demo |
|---|---|---|
| Complaint portal | http://localhost:8000 | https://grievancedesk.onrender.com |
| Staff console | http://localhost:8000/login | https://grievancedesk.onrender.com/login |
| API documentation | http://localhost:8000/docs | https://grievancedesk.onrender.com/docs |
| AI evaluation dashboard | http://localhost:8000/eval | https://grievancedesk.onrender.com/eval |
| Health | http://localhost:8000/api/health | https://grievancedesk.onrender.com/api/health |

**Demo staff accounts.** `office` (complaint office), one handler per department (`maintenance`, `it_network`,
`hostel`, `transport`, `cafeteria`, `academics`, `security`, `other`), `officer` (confidential cases) and `admin`.
Locally, without `DEMO_PASSWORD`, each password is the username followed by `123` (for example `office123`). On the
hosted demo all accounts use the shared `DEMO_PASSWORD`, which the team gives to evaluators.

---

# Part A - Guides by role

## A1. Students (complainants)

**Submit a complaint**

1. Open the portal home page.
2. Write the complaint in English, Urdu or Roman Urdu, in your own words. Say **where** (building, block, room, lab,
   gate or bus route) and **what** is wrong; for course problems name the course; for IT problems name the system
   (LMS, portal, WiFi in which building).
3. Optionally give your name and an email address (needed if you want email updates), and attach photos,
   screenshots or a PDF (JPEG, PNG, WEBP or PDF, up to 5 MB each).
4. Press **Submit complaint**. You are taken to your private tracking page. **Bookmark it**: it is the only way to
   follow the complaint without email, and anyone with the link can see it.

You can also email the complaint to the university's complaint address with the word "complaint" in the subject
(when email intake is enabled). You receive the same tracking link by email.

**Follow it on the tracking page.** The page shows the ticket number (`GD-<n>`), status, who is handling it, the
expected resolution time, messages and the history. While the complaint is being processed (a few seconds) the page
refreshes itself.

| Status you see | Meaning |
|---|---|
| SUBMITTED / TRIAGED | Being read and classified |
| AWAITING INFO | We need a detail from you; the deadline clock is paused until you reply |
| PENDING REVIEW | The complaint office is checking where to send it |
| ASSIGNED / IN PROGRESS | A department has it |
| RESOLVED | The department says it is fixed; please confirm |
| CLOSED | Done |
| REOPENED | You said it was not fixed; it went back to the department with a new deadline |

**If you are asked for more information,** the page lists exactly what is missing (for example "the exact location
(building / block / room number)"). Type it in the box and press **Send information**, or reply to the email. Your
answer is added to the same complaint; you never need to submit it again. You are asked at most once for each
detail.

**When it is marked resolved,** answer **Yes, it is fixed** or **No, reopen it** (with an optional comment). If you
do not answer, the complaint closes automatically after 40 working hours.

**Add information later** with the "Add a message or photo" box on the tracking page.

**Confidential complaints.** Complaints about harassment, discrimination, threats, misconduct by staff or personal
and medical matters are sent only to the university's confidential cases officer. Department staff and the complaint
office cannot see them, they are not grouped with other complaints and they do not appear in statistics.

**Same problem reported by others?** If others already reported the same problem at the same place, your complaint
is linked to theirs so the department fixes it once. Your complaint keeps its own number and status, and you are
asked to confirm the fix yourself.

## A2. Complaint office

1. Log in at `/login` as `office`. The console opens on the **Review queue**.
2. **Queues** (tiles at the top, with counts): Review queue, Open, Awaiting info, Escalated (SLA breached), Resolved /
   closed, All. Use the search box (text, summary, location) and the category filter. Complaints are sorted by
   urgency; badges show `issue #n` (linked duplicates), `confidential` and `injection?`.
3. **Review a complaint.** Open it. The right column shows the AI triage (category, urgency, location, extracted
   fields, missing fields, language, English summary, sensitivity, AI and routing confidence, keyword baseline,
   triage method and latency). The **Review routing** panel shows the recommended department, CC departments,
   confidence and **why it needs review** (for example "keyword baseline disagrees", "involves several departments",
   "possible prompt-injection text", "category 'academics' always reviewed", "recommend mode").
4. **Assign.** Keep or change the primary department, select CC departments for other departments that must act,
   add a note and press **Assign**. The department is notified and the complainant receives an acknowledgement with
   the deadline. If you choose a different department from the AI's, it is recorded as a correction.
5. **Ask the complainant.** Use Actions, choose `AWAITING_INFO` and write the question in the note; it is emailed and
   shown on the tracking page, and the SLA pauses.
6. **Not a complaint / spam.** From the review queue choose `CLOSED` with a note.
7. **Correct the AI.** In "Correct AI output" choose the field (category, urgency, location, sensitive, department)
   and the new value. Marking a complaint `sensitive = 1` removes its links and, if it is under review or open, moves
   it to the confidential officer.
   Corrections feed the live accuracy figures on the analytics page.
8. **Critical complaints** are assigned automatically at once; you receive an alert to verify the routing.
9. **Injection warning.** A yellow notice "This complaint contains text that looks like instructions to the AI" means
   the text was treated as data and sent to you for review; check category, urgency and department before assigning.
10. **Analytics** (`/analytics`): totals and status counts, auto-routed vs reviewed, volume, overdue, escalated and
    average resolution time per department, most reported locations, recurring issues, categories and languages,
    and staff corrections with live accuracy per field. It also shows weekly trends, locations that keep recurring
    and resolution time per department. The printable weekly report is at `/analytics/weekly-report`, with a
    Markdown export. Confidential complaints are excluded.

## A3. Department handlers

1. Log in with your department account (for example `maintenance`). The **Open** queue shows only complaints assigned
   to your department or where your department is CC'd, with deadlines.
2. Open a complaint. Check the **SLA** card: deadline, hours remaining (working hours unless critical) and the
   department first-response deadline.
3. **Start work:** Actions, `IN_PROGRESS`. This records your first response.
4. **Reply to the complainant** with the **Reply assistant**. It contains a draft based on your department's current
   SOP sections, with citations such as `[S1]`; the sources are listed below it. Edit the draft as needed and press
   **Send to complainant**. If the text contains a timeline or commitment that is not in a cited source (for example
   "within 24 hours" or "will be replaced"), the **promise guard** blocks sending and lists the phrases: remove them,
   or tick "I reviewed all timelines and commitments" if they are approved.
5. **Need a detail?** Actions, `AWAITING_INFO`, write the question in the note.
6. **Wrongly routed?** Actions, `PENDING_REVIEW` with a note: it returns to the complaint office. Handlers cannot
   reassign directly.
7. **Resolve.** Actions, `RESOLVED` with a resolution note; the complainant is asked to confirm. For a linked issue,
   **Resolve whole issue** resolves every open complaint in it and asks each complainant.
8. **Good answer worth reusing?** On a resolved or closed complaint, **Approve as RAG reference** lets future drafts
   for the same department and category cite your reply.
9. **Escalation.** At 75% of the deadline you are warned; at 100% your department head is notified; at 150% the
   administration is notified.

## A4. Confidential cases officer

1. Log in as `officer`. You see only confidential complaints (marked **CONFIDENTIAL**); you receive an email alert for
   each new one (when email is enabled).
2. Confidential complaints are assigned to you immediately. They are never linked to other complaints, never
   included in analytics and never get an AI draft; write the reply yourself in the Reply box.
3. Use the same Actions as other staff (in progress, ask for information, resolve). If a complaint is clearly not
   confidential (a false alarm, for example a service complaint containing the word "unsafe"), correct `sensitive`
   to `0` in "Correct AI output"; it then leaves your view and the complaint office (or the administrator) corrects
   its department to reassign it.

## A5. Administrator

- **Accounts.** Staff accounts are created automatically on first start when the user table is empty. Set
  `DEMO_PASSWORD` before the first start of any publicly reachable deployment. There is no user-management screen in
  this version.
- **Policy without code.** Edit and restart:
  - `data/policy/categories.json`: categories, department per category, required fields, which categories may be
    auto-routed;
  - `data/policy/sla.json`: deadline hours per urgency and per category, first-response hours, escalation ladder,
    auto-close hours, working hours;
  - `data/policy/holidays.json`: public holidays (update every year);
  - `data/departments.json`: department names and notification email addresses;
  - `data/sops/*.md`: department procedures. Each file starts with
    `<!-- meta: department=<key> version=<v> effective=YYYY-MM-DD status=active -->`. To replace a procedure, set
    the old file's `status=superseded` and add the new version; superseded and future-dated versions are never used.
- **Routing mode.** `AUTO_ROUTE_ENABLED=false` (recommend mode, the default) sends every non-critical complaint to the
  review queue. Set it to `true` only after the routing evaluation is accepted; high-confidence routine complaints
  are then assigned automatically.
- **Monitoring.** `/api/health`, the container logs, the audit trail on each ticket, `/analytics`, `/eval` and
  Langfuse traces.

---

# Part B - Deployment runbook

## B1. Requirements

| Item | Notes |
|---|---|
| Python | 3.10 or newer (the code uses `X \| None` type syntax). Tested with 3.10.11 on Windows and 3.12 in CI and Docker |
| LLM API key | A key for any OpenAI-compatible provider that serves a `gpt-oss` model. The hosted demo uses Cerebras (`LLM_BASE_URL=https://api.cerebras.ai/v1`, `LLM_MODEL=gpt-oss-120b`); the code defaults to Groq (free key from https://console.groq.com/keys, starts with `gsk_`). Optional: without a key the app runs with keyword triage and rule routing |
| Disk / network | About 470 MB for the embedding model on first use (or baked into the Docker image) |
| Docker | Docker Desktop or Docker Engine with Compose v2, for the container setup |
| Accounts for hosting | GitHub repository admin access, a Render account, an LLM provider key, optionally a Langfuse Cloud project and a Gmail account with an App Password |

## B2. Local run on Windows (virtual environment)

```powershell
git clone https://github.com/Abdullah8168/GrievanceDesk-GenAI.git
cd GrievanceDesk-GenAI
python -m venv .venv
.venv\Scripts\activate
# Optional, smaller download: CPU-only PyTorch first (same as Docker and CI)
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
copy .env.example .env            # then edit .env: LLM_API_KEY=<your provider key>
python -c "from app import embeddings; print(embeddings.embed(['test']).shape)"   # one-time model download
python -m pytest -q
uvicorn app.main:app --reload     # open http://localhost:8000
```

Notes for Windows and for networks in Pakistan:

- **PowerShell "running scripts is disabled"** when activating the venv: run
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
- **Slow pip downloads:** use a mirror, for example
  `pip install -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com -r requirements.txt`
  (the Tsinghua mirror `https://pypi.tuna.tsinghua.edu.cn/simple` also works).
- **Slow or blocked model download:** set `HF_ENDPOINT=https://hf-mirror.com` in `.env` (already in
  `.env.example`) or `$env:HF_ENDPOINT="https://hf-mirror.com"` in the shell before the warm-up command.
- **Python version:** if `python --version` shows an older version than 3.10, install 3.10+ and create the venv with
  it, for example `py -3.10 -m venv .venv`.
- **Tests** run offline (no LLM, no embeddings, no email): 40 tests pass on `main` (`python -m pytest -q`).
- **Offline evaluation:** `python -m eval.run_eval --no-llm` (baselines and deterministic components only);
  `python -m eval.run_eval --quick` uses the LLM with cached predictions in `results/cache/`.

## B3. Docker Compose (one command)

```powershell
copy .env.example .env      # set LLM_API_KEY, SECRET_KEY and the other values you need
docker compose up --build   # add -d to run in the background
```

- The image installs CPU PyTorch and the requirements, bakes in the embedding model (skipped when the build argument
  `EMBEDDINGS_ENABLED=false`), runs as the non-root user `appuser` (uid 1000) and exposes port 8000 with a health check
  on `/api/health`.
- Data (SQLite database and uploads) is in the named volume `appdata`, mounted at `/app/var`; it survives
  `docker compose down` and rebuilds. `docker compose down -v` **deletes it**.
- Logs: `docker compose logs -f app`. Status and health: `docker compose ps`.
- Change configuration: edit `.env`, then `docker compose up -d` to recreate the container.

## B4. Render (hosted demo) step by step

The public demo runs on Render's free plan as a Docker web service described by `render.yaml`. The Deploy workflow
(`.github/workflows/deploy.yml`) calls the service's deploy hook after the CI workflow passes on `main`.

1. **Create the service.** Sign in at dashboard.render.com, choose **New**, **Blueprint**, and give the public
   repository URL `https://github.com/Abdullah8168/GrievanceDesk-GenAI`. Render reads `render.yaml` and proposes the
   `grievancedesk` web service (Docker, free plan, health check `/api/health`).
2. **Enter the runtime configuration** when Render asks for the values marked `sync: false` (later: service,
   **Environment**). They are passed to the container as environment variables and never stored in the repository.

   | Name | Value |
   |---|---|
   | `LLM_BASE_URL`, `LLM_MODEL` | the OpenAI-compatible endpoint and model of your LLM provider (B5) |
   | `LLM_API_KEY` | that provider's API key |
   | `DEMO_PASSWORD` | shared demo staff password |
   | `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Langfuse project host (for example the US or EU cloud region) and keys |
   | `PUBLIC_BASE_URL` | the service URL Render shows (`https://<service>.onrender.com`), used in tracking links |

   `render.yaml` already sets `APP_ENV=production`, `DEMO_SEED=true`, `EMBEDDINGS_ENABLED=false` and
   `LOG_LEVEL=INFO`, and Render generates a random `SECRET_KEY`.
3. **Connect GitHub Actions.** Copy the service's deploy hook (service, **Settings**, **Deploy Hook**) into the
   GitHub repository secret `RENDER_DEPLOY_HOOK_URL` (Settings, Secrets and variables, Actions). `render.yaml` sets
   `autoDeploy: false`, so only commits that passed CI are deployed.
4. **Deploy.** Merge to `main`. The CI workflow runs the tests, the offline evaluation and an image build; when it
   succeeds on a push to `main`, the Deploy workflow calls the hook with that commit. To deploy without a new
   commit: GitHub Actions, **Deploy**, **Run workflow**, or **Manual Deploy** in Render. Without the secret the
   workflow ends with the notice "RENDER_DEPLOY_HOOK_URL secret is not set; skipping Render deployment."
5. **Watch the build** in the service's **Events** and **Logs** tabs. The first build takes several minutes because
   of PyTorch.
6. **Verify:** open the service URL, check `/api/health` (B6), log in as `admin` with `DEMO_PASSWORD`, and confirm
   the nine demo complaints appear in the **All** queue a minute after start-up (one is confidential and visible only
   to `officer` and `admin`). Submit a complaint and check that its trace appears in Langfuse (B7).

Limits of the free plan: 512 MB of memory is not enough for the multilingual embedding model, so the service uses
the TF-IDF fallback for duplicate linking and SOP retrieval (`EMBEDDINGS_ENABLED=false`; the image is built without
the model). Hosted data is **not persistent**: the disk is reset on every deploy and restart, and `DEMO_SEED=true`
reseeds the nine sample complaints. Free services sleep after about 15 minutes without traffic; the next request
wakes them up in about a minute.

A Hugging Face Docker Space is also supported by the same workflow (repository secret `HF_TOKEN` and variable
`HF_SPACE_ID`, upload with `deploy/huggingface/upload_space.py`), but Docker Spaces need a paid plan.

<a id="env-var-reference"></a>

## B5. Environment variable reference

Defaults are from `app/config.py`. `.env.example` lists the commonly changed ones.

**LLM**

| Variable | Default | Purpose |
|---|---|---|
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible endpoint (Groq, Gemini's OpenAI endpoint, OpenAI, local Ollama `http://localhost:11434/v1`) |
| `LLM_API_KEY` | empty | API key; empty means no LLM (keyword triage, rule routing, template drafts) unless the base URL is local |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Model for triage, routing agent and drafting |
| `LLM_SMALL_MODEL` | `openai/gpt-oss-20b` | Smaller model, used in the evaluation comparison |
| `PRICE_LARGE_IN` / `PRICE_LARGE_OUT` | `0.59` / `0.79` | USD per million tokens for cost estimates (large model) |
| `PRICE_SMALL_IN` / `PRICE_SMALL_OUT` | `0.05` / `0.08` | Same for the small model |

**Embeddings, linking and retrieval**

| Variable | Default | Purpose |
|---|---|---|
| `EMBEDDINGS_ENABLED` | `true` | `false` uses the TF-IDF fallback (no model download) |
| `EMBED_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Sentence-embedding model |
| `HF_ENDPOINT` | not set (`.env.example`: `https://hf-mirror.com`) | Hugging Face download mirror |
| `DUP_THRESHOLD` | `0.75` | Similarity for a duplicate when the locations match |
| `DUP_THRESHOLD_NO_LOC` | `0.88` | Similarity for a duplicate when a location is missing |
| `RELATED_THRESHOLD` | `0.60` | Similarity for "related" (half of it for same-place pairs) |
| `LINK_WINDOW_DAYS` | `14` | How far back to look for duplicates |
| `RAG_MIN_SCORE` | `0.20` | Minimum retrieval score for a source to be shown to the drafter |

**Routing and clarification**

| Variable | Default | Purpose |
|---|---|---|
| `AUTO_ROUTE_ENABLED` | `false` | `false` = recommend mode (staff confirm every non-critical route) |
| `AUTO_ROUTE_MIN_CONFIDENCE` | `0.80` | Minimum routing confidence for auto-routing |
| `MAX_INFO_REQUESTS` | `2` | Maximum information requests per complaint |

**Email**

| Variable | Default | Purpose |
|---|---|---|
| `EMAIL_ENABLED` | `false` | `true` sends real email and polls the inbox; `false` records mail as simulated |
| `EMAIL_USER` / `EMAIL_PASS` | empty | Gmail address and **App Password** (secret) |
| `SMTP_HOST` / `IMAP_HOST` | `smtp.gmail.com` / `imap.gmail.com` | Mail servers (SMTP over SSL on port 465) |
| `IMAP_POLL_SECONDS` | `60` | Inbox polling interval |
| `DEPT_EMAIL_OVERRIDE` | empty | Demo: send every staff notification to this address |
| `ADMIN_EMAIL` | empty | Receives critical-routing alerts, level-3 escalations and SLA notices for complaints still in review |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Base of tracking and ticket links in emails |
| `MAX_INBOUND_PER_SENDER_PER_HOUR` | `5` | Inbound rate limit |
| `MAX_OUTBOUND_PER_RECIPIENT_PER_HOUR` | `10` | Outbound rate limit |
| `MAX_OUTBOUND_PER_THREAD` | `8` | Complainant emails per complaint |

**SLA**

| Variable | Default | Purpose |
|---|---|---|
| `SLA_SCALE` | `1.0` | Demo: `0.0167` makes one policy hour last one minute |
| `SLA_CALENDAR_HOURS_ONLY` | `false` | Demo: ignore working hours and holidays |
| `SLA_CHECK_SECONDS` | `30` | SLA monitor interval |

**Security, storage and logging**

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | `production` refuses to start without a strong `SECRET_KEY` |
| `SECRET_KEY` | `dev-secret-change-me` when unset | Signs session cookies; at least 32 random characters in production (secret) |
| `DEMO_PASSWORD` | empty | Shared password of the seeded staff accounts; empty = `<username>123` (local only) |
| `DEMO_SEED` | `false` | Seed nine sample complaints into an empty database at start-up |
| `DB_PATH` | `<repo>/grievancedesk.db` (Docker: `/app/var/grievancedesk.db`) | SQLite file |
| `UPLOAD_DIR` | `<repo>/uploads` (Docker: `/app/var/uploads`) | Attachment folder |
| `PORT` (Docker image) | `8000` | Port uvicorn listens on in the container |
| `LOG_LEVEL` | `INFO` | Python logging level |

**AI observability**

| Variable | Default | Purpose |
|---|---|---|
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | empty | Langfuse project keys; tracing is off when empty |
| `LANGFUSE_HOST` | `https://cloud.langfuse.com` | Langfuse server |
| `LANGFUSE_CAPTURE_CONTENT` | `false` | `true` also sends complaint text and model outputs (synthetic demo data only) |

**Deployment (GitHub Actions, not runtime)**

| Name | Where | Purpose |
|---|---|---|
| `RENDER_DEPLOY_HOOK_URL` | repository secret | Render deploy hook called by the Deploy workflow |
| `HF_TOKEN` | repository secret (optional) | Hugging Face write token, only for a Hugging Face Space target |
| `HF_SPACE_ID` | repository variable (optional) | Target Space, `<owner>/<space-name>` |

## B6. Health check

```bash
curl -s <base URL>/api/health
# {"ok": true, "version": "...", "environment": "production", "llm_configured": true, "model": "...",
#  "small_model": "...", "embedding_model": "TF-IDF fallback", "prompt_versions": {"triage": "...",
#  "routing_agent": "...", "draft_reply": "..."}, "tracing": "langfuse", "email_enabled": false, "auto_route": false}
```

- `ok: true` and HTTP 200: the app is up. The Docker `HEALTHCHECK` calls the same endpoint every 30 s
  (`docker compose ps` shows `healthy`).
- `llm_configured: false` on the hosted demo means `LLM_API_KEY` is missing: the app works with keyword triage and
  rule routing only.
- The start-up log line `startup: LLM configured=... (model); auto-routing=...; email=...` shows the same.
- `version`, `model` and `prompt_versions` identify exactly what is running; the prompt versions are content hashes that change whenever a prompt changes, and match the `prompt_version` recorded on every Langfuse trace.
- `tracing` is `langfuse` when both Langfuse keys are set and `off` otherwise; `embedding_model` is `TF-IDF fallback` when `EMBEDDINGS_ENABLED=false`.

Functional smoke test after a deployment: submit "There are sparks from the switchboard in Room 214 Block C". Within
a few seconds the tracking page should show `ASSIGNED` to Estate & Maintenance with a 2-hour deadline.

## B7. Langfuse check

1. Create a project in Langfuse Cloud and copy its host, public key and secret key into the Render environment (or `.env`).
2. Restart the app. The log shows `AI tracing: Langfuse` (it shows `off` when the keys are empty).
3. Submit a complaint and open Langfuse, Traces. Expect one `complaint.process` trace per processed complaint with the
   triage generation, the `agent.routing` span with its `llm.agent_step` generations and `tool.<name>` spans, and the
   drafting generation, each with model, prompt version, latency, token usage, cost and any error.
4. Confirm that input and output content are empty (privacy default). They are filled only when
   `LANGFUSE_CAPTURE_CONTENT=true`, which is allowed only with synthetic data.
5. If no traces appear: check the keys and host, and look for the warning "Langfuse tracing disabled" in the logs;
   tracing failures never stop the app.

## B8. Backup and restore (SQLite)

The state is one SQLite file (`DB_PATH`) plus the attachment folder (`UPLOAD_DIR`). Back up both together.

**Local (venv).** An online backup with Python's SQLite backup API is safe while the app runs:

```powershell
python -c "import sqlite3; s=sqlite3.connect('grievancedesk.db'); d=sqlite3.connect('backup-grievancedesk.db'); s.backup(d); d.close(); s.close()"
Compress-Archive -Path uploads -DestinationPath backup-uploads.zip
```

**Docker Compose.**

```bash
docker compose exec app python -c "import sqlite3; s=sqlite3.connect('/app/var/grievancedesk.db'); d=sqlite3.connect('/app/var/backup.db'); s.backup(d); d.close(); s.close()"
docker compose cp app:/app/var/backup.db ./backup-grievancedesk.db
docker compose cp app:/app/var/uploads ./backup-uploads
```

**Restore.** Stop the app so nothing writes to the database, copy the backup and the uploads back into the stopped
container's volume, and start it again:

```bash
docker compose stop app
docker cp ./backup-grievancedesk.db "$(docker compose ps -a -q app)":/app/var/grievancedesk.db
docker cp ./backup-uploads/. "$(docker compose ps -a -q app)":/app/var/uploads/
docker compose start app
```

Locally, stop uvicorn, replace `grievancedesk.db` and `uploads/`, and start it again.

**Hosted demo.** Storage is not persistent and the data is synthetic, so there is nothing to back up; a restart
reseeds the demo complaints. If the host is later given a persistent disk, point `DB_PATH` and `UPLOAD_DIR` at the
persistent mount and use the backup commands above through the host's shell or a scheduled export.

## B9. Rollback

- **Hosted demo, bad release on `main`.** Revert the faulty commit with a pull request (`git revert <commit>`); CI
  and the Deploy workflow redeploy the reverted `main`. To redeploy a known-good version without changing `main`, run
  the Deploy workflow manually ("Run workflow") from a tag or branch that points at that version.
- **Behaviour rollback without a release.** Set `AUTO_ROUTE_ENABLED=false` to return to recommend mode; point
  `LLM_BASE_URL` / `LLM_MODEL` to another provider or model; remove `LLM_API_KEY` to run fully deterministic
  (keyword triage and rule routing). Restart the service or container after changing settings.
- **Docker Compose host.** Check out the previous tag or commit and run `docker compose up --build -d`. The schema is
  created with `CREATE TABLE IF NOT EXISTS`, so an older version opens the same database; if a release ever changes
  the schema, restore the backup taken before the upgrade.

## B10. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `model ... does not exist` / 404 from the LLM | The provider renamed or retired the model. List the available models with `python -c "from app.llm import client; print([m.id for m in client().models.list().data])"` and set `LLM_MODEL` / `LLM_SMALL_MODEL` (in `.env` or the Space variables) |
| `429 Too Many Requests` / slow triage | Provider rate limit (free tier). The client retries up to 5 times with back-off; after that, triage falls back to keywords (the ticket shows `keyword_fallback`) and routing to rules, so the complaint is not lost. For evaluations use the cache in `results/cache/`, `--quick` or `--triage-llm-only`, wait for the limit to reset, or use another OpenAI-compatible provider (see `.env.example`) |
| `401` / invalid API key | Check the key and `LLM_BASE_URL` belong to the same provider and that `.env` has no stray spaces; create a new key if needed (some providers block university email accounts or sign-ups from certain networks; use a personal account) |
| Log: `could not load ... using TF-IDF fallback` | The embedding model could not be downloaded or loaded. Set `HF_ENDPOINT=https://hf-mirror.com`, rerun the warm-up command, or set `EMBEDDINGS_ENABLED=false` deliberately |
| PowerShell blocks `.venv\Scripts\activate` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Port 8000 already in use | `uvicorn app.main:app --port 8001` and set `PUBLIC_BASE_URL=http://localhost:8001` |
| Start-up error `SECRET_KEY must be set to a random value of at least 32 characters when APP_ENV=production` | Generate a key (B4 step 4) and set it as a secret, or use `APP_ENV=development` locally |
| Demo password not accepted | Accounts are seeded only into an empty user table: locally they keep the passwords from the first start (use a new `DB_PATH` to reseed); on the hosted demo a restart reseeds with the current `DEMO_PASSWORD` |
| Complaint stays `SUBMITTED` / `TRIAGED` | Open it in the console and check the audit trail for `processing_error`. If the app restarted during processing the complaint is not retried automatically; resubmit it or route it manually |
| No emails arrive | `EMAIL_ENABLED=true`, `EMAIL_USER` and an App Password (requires 2-Step Verification on the Gmail account) are needed. The audit trail shows `email_simulated`, `email_failed` (with the error) or `email_blocked` (rate limit, loop guard or no recipient) |
| Deploy workflow skipped | The notice says `RENDER_DEPLOY_HOOK_URL` is not set (B4 step 3). Deploy also runs only after a successful CI run for a push to `main` |
| Render build fails or the service restarts | Read the service's Events and Logs tabs; check that the health check `/api/health` passes within the start-up time (the first request after a sleep takes about a minute); a missing `SECRET_KEY` with `APP_ENV=production` stops the container at start-up |
| Hosted data disappeared | Expected after a restart (no persistent storage); `DEMO_SEED=true` reseeds the samples |
| Tests try to reach the network | They should not: `tests/conftest.py` sets an offline environment. Make sure you run `python -m pytest -q` from the repository root |
