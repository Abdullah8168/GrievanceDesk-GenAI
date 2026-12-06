"""Export the FastAPI OpenAPI schema to docs/openapi.json (served live at /openapi.json, rendered at /docs).

Usage (from the repository root):
    python tools/export_openapi.py                 -> docs/openapi.json
    python tools/export_openapi.py path/to/out.json

Importing the app does not start it: the database, SLA monitor and email poller start only in the lifespan handler
when a server runs, so this needs no API key, database or network access.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "openapi.json"
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(app.openapi(), f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
