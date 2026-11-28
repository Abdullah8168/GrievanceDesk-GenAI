import os
import sys
import tempfile
from pathlib import Path

# isolated, offline, deterministic test environment (no LLM, no embeddings download, no real email)
_tmp = Path(tempfile.mkdtemp(prefix="gd_test_"))
os.environ.update({"DB_PATH": str(_tmp / "test.db"), "UPLOAD_DIR": str(_tmp / "up"), "EMBEDDINGS_ENABLED": "false",
                   "LLM_API_KEY": "", "LLM_BASE_URL": "https://example.invalid/v1", "EMAIL_ENABLED": "false",
                   "AUTO_ROUTE_ENABLED": "false", "ADMIN_EMAIL": "admin@uni.edu.pk"})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from app import auth, config, db  # noqa: E402

config.LLM_API_KEY = ""
config.EMBEDDINGS_ENABLED = False


@pytest.fixture(autouse=True)
def fresh_db(request):
    config.DB_PATH = _tmp / f"{request.node.name[:60].replace('[', '_').replace(']', '_')}.db"
    db.init_db()
    auth.seed_users()
    yield


@pytest.fixture
def office():
    return db.one("SELECT * FROM users WHERE username = 'office'")


@pytest.fixture
def handler():
    return db.one("SELECT * FROM users WHERE username = 'maintenance'")
