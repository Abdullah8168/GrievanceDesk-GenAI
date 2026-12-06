"""Upload the repository to the Hugging Face Space named by HF_SPACE_ID (used by the deploy workflow).

Run from the repository root after copying deploy/huggingface/README.md over README.md, so the Space receives
its configuration front matter. Remote files that are no longer in the repository are removed in the same commit.
"""
import os

from huggingface_hub import HfApi

IGNORE_PATTERNS = [
    ".git/*", ".github/*", ".venv/*", ".claude/*", "CLAUDE.md", "deploy/*", "tests/*",
    "**/__pycache__/*", "*.pyc", ".pytest_cache/*",
    ".env", ".env.*", "*.db", "uploads/*", "results/cache/*", "*.pdf",
]


def main() -> None:
    space_id = os.environ["HF_SPACE_ID"]
    sha = os.environ.get("DEPLOY_SHA", "")[:7]
    api = HfApi(token=os.environ["HF_TOKEN"])
    info = api.upload_folder(
        folder_path=".",
        repo_id=space_id,
        repo_type="space",
        ignore_patterns=IGNORE_PATTERNS,
        delete_patterns=["*"],
        commit_message=f"Deploy {sha}" if sha else "Deploy",
    )
    print(f"Uploaded to https://huggingface.co/spaces/{space_id} ({info.oid[:7]})")


if __name__ == "__main__":
    main()
