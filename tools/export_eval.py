"""Export the /eval dashboard as one standalone HTML file (open it in a browser, Ctrl+P -> Save as PDF).

Usage: python tools/export_eval.py            -> results/eval_dashboard.html
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jinja2 import Environment, FileSystemLoader  # noqa: E402


def main() -> None:
    src = ROOT / "results" / "eval_results.json"
    if not src.exists():
        sys.exit("results/eval_results.json not found - run: python -m eval.run_eval --quick")
    env = Environment(loader=FileSystemLoader(str(ROOT / "app" / "templates")), autoescape=True)
    env.globals.update(dept_name=lambda k: k, departments=lambda: {}, categories=[], urgencies=[], states=[])
    html = env.get_template("eval.html").render(r=json.loads(src.read_text(encoding="utf-8")), user=None)
    out = ROOT / "results" / "eval_dashboard.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
