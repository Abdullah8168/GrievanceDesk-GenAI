"""Central configuration, read from environment variables / .env file, plus policy files in data/policy."""
import json
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
if os.getenv("HF_ENDPOINT"):
    os.environ["HF_ENDPOINT"] = os.getenv("HF_ENDPOINT")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


# ---- LLM (any OpenAI-compatible endpoint: Groq, Gemini, OpenAI, Ollama) ----
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")          # main / large model
LLM_SMALL_MODEL = os.getenv("LLM_SMALL_MODEL", "openai/gpt-oss-20b")  # small model for comparison
PRICE_LARGE = (float(os.getenv("PRICE_LARGE_IN", "0.59")), float(os.getenv("PRICE_LARGE_OUT", "0.79")))
PRICE_SMALL = (float(os.getenv("PRICE_SMALL_IN", "0.05")), float(os.getenv("PRICE_SMALL_OUT", "0.08")))

# ---- Embeddings ----
EMBEDDINGS_ENABLED = _bool("EMBEDDINGS_ENABLED", True)
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
DUP_THRESHOLD = float(os.getenv("DUP_THRESHOLD", "0.75"))        # similarity needed for duplicate (locations match)
DUP_THRESHOLD_NO_LOC = float(os.getenv("DUP_THRESHOLD_NO_LOC", "0.88"))  # stricter when a location is missing
RELATED_THRESHOLD = float(os.getenv("RELATED_THRESHOLD", "0.60"))
LINK_WINDOW_DAYS = int(os.getenv("LINK_WINDOW_DAYS", "14"))
RAG_MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.20"))

# ---- Routing ----
# Supervisor requirement: start in "recommend" mode (staff confirm). Enable auto-routing of high-confidence
# routine complaints only after the routing rules are validated on the evaluation set.
AUTO_ROUTE_ENABLED = _bool("AUTO_ROUTE_ENABLED", False)
AUTO_ROUTE_MIN_CONFIDENCE = float(os.getenv("AUTO_ROUTE_MIN_CONFIDENCE", "0.80"))
MAX_INFO_REQUESTS = int(os.getenv("MAX_INFO_REQUESTS", "2"))

# ---- Email (Gmail SMTP/IMAP with an App Password) ----
EMAIL_ENABLED = _bool("EMAIL_ENABLED")
EMAIL_USER = os.getenv("EMAIL_USER", "")
EMAIL_PASS = os.getenv("EMAIL_PASS", "")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
IMAP_POLL_SECONDS = int(os.getenv("IMAP_POLL_SECONDS", "60"))
DEPT_EMAIL_OVERRIDE = os.getenv("DEPT_EMAIL_OVERRIDE", "")   # demo: send all staff mail to one inbox
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")
# Spam / loop safeguards
MAX_INBOUND_PER_SENDER_PER_HOUR = int(os.getenv("MAX_INBOUND_PER_SENDER_PER_HOUR", "5"))
MAX_OUTBOUND_PER_RECIPIENT_PER_HOUR = int(os.getenv("MAX_OUTBOUND_PER_RECIPIENT_PER_HOUR", "10"))
MAX_OUTBOUND_PER_THREAD = int(os.getenv("MAX_OUTBOUND_PER_THREAD", "8"))

# ---- SLA ----
SLA_SCALE = float(os.getenv("SLA_SCALE", "1.0"))  # e.g. 0.0167: hours behave like minutes (live demo)
SLA_CHECK_SECONDS = int(os.getenv("SLA_CHECK_SECONDS", "30"))
SLA_CALENDAR_HOURS_ONLY = _bool("SLA_CALENDAR_HOURS_ONLY", False)  # demo: ignore working hours/holidays

# ---- Logging and AI observability ----
APP_VERSION = "0.7.0"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
# Langfuse tracing of LLM generations and agent tool calls; off when the keys are empty.
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
# Complaint text and model outputs are only sent to the tracing backend when this is true (synthetic data only).
LANGFUSE_CAPTURE_CONTENT = _bool("LANGFUSE_CAPTURE_CONTENT", False)

# ---- Security / storage ----
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()   # "production" enforces secure settings
_PLACEHOLDER_SECRETS = {"", "dev-secret-change-me", "change-this-to-a-long-random-string"}
SECRET_KEY = os.getenv("SECRET_KEY", "") or "dev-secret-change-me"
# Optional shared password for the seeded demo staff accounts; when empty they use "<username>123".
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "")
# Hosted demo: submit sample complaints into an empty database at start-up (storage resets on restart).
DEMO_SEED = _bool("DEMO_SEED", False)
DB_PATH = Path(os.getenv("DB_PATH", str(ROOT / "grievancedesk.db")))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(ROOT / "uploads")))
MAX_UPLOAD_MB = 5
ALLOWED_UPLOAD_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
DATA_DIR = ROOT / "data"
POLICY_DIR = DATA_DIR / "policy"
SOP_DIR = DATA_DIR / "sops"
RESULTS_DIR = ROOT / "results"

CATEGORIES = ["hostel", "it_network", "maintenance", "transport", "cafeteria", "academics", "security", "other"]
URGENCIES = ["low", "medium", "high", "critical"]
LANGUAGES = ["en", "ur", "roman_ur", "mixed"]
SENSITIVE_DEPARTMENT = "confidential"


@lru_cache
def categories() -> dict:
    d = json.loads((POLICY_DIR / "categories.json").read_text(encoding="utf-8"))
    return {k: v for k, v in d.items() if not k.startswith("_")}


@lru_cache
def departments() -> dict:
    return json.loads((DATA_DIR / "departments.json").read_text(encoding="utf-8"))


@lru_cache
def sla_policy() -> dict:
    return json.loads((POLICY_DIR / "sla.json").read_text(encoding="utf-8"))


@lru_cache
def holidays() -> set[str]:
    return set(json.loads((POLICY_DIR / "holidays.json").read_text(encoding="utf-8"))["dates"])


def check_production_settings() -> None:
    """Fail fast at startup when a production deployment still uses an insecure session secret."""
    if APP_ENV != "production":
        return
    if SECRET_KEY in _PLACEHOLDER_SECRETS or len(SECRET_KEY) < 32:
        raise RuntimeError("SECRET_KEY must be set to a random value of at least 32 characters "
                           "when APP_ENV=production")


def llm_configured() -> bool:
    return bool(LLM_API_KEY) or "localhost" in LLM_BASE_URL or "127.0.0.1" in LLM_BASE_URL
