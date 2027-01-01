"""Commit and push the public tournament site to GitHub Pages."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REMOTE = "https://github.com/TiagoPenacho/endstep.git"
BRANCH = "main"
STATE = Path(r"C:\Users\Tiago Penacho\Endstep Tournament Handler\site-publish.json")
FILES = [
    ".gitignore",
    ".nojekyll",
    "README.md",
    "index.html",
    "format.html",
    "event.html",
    "app.js",
    "styles.css",
    "logo.png",
    "data/site.json",
    "build_data.py",
    "publish_site.py",
]


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=str(ROOT),
        check=check,
        capture_output=True,
        text=True,
    )


def save_state(payload: dict) -> None:
    STATE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_state() -> dict:
    if not STATE.exists():
        return {}
    try:
        payload = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def ensure_repo() -> None:
    if not (ROOT / ".git").exists():
        run(["git", "init", "-b", BRANCH])
    remotes = run(["git", "remote"], check=False).stdout.split()
    if "origin" not in remotes:
        run(["git", "remote", "add", "origin", REMOTE])
    current = run(["git", "branch", "--show-current"], check=False).stdout.strip()
    if current and current != BRANCH:
        run(["git", "branch", "-M", BRANCH], check=False)


def publish_site(message: str = "Update the tournament archive") -> dict:
    ensure_repo()
    run(["git", "add", "--", *FILES])
    status = run(["git", "status", "--porcelain"], check=False).stdout.strip()
    committed = False
    if status:
        commit = run(["git", "commit", "-m", message], check=False)
        if commit.returncode != 0 and "nothing to commit" not in (commit.stdout + commit.stderr).lower():
            state = {
                "ok": False,
                "error": (commit.stderr or commit.stdout or "Commit failed")[:240],
                "at": datetime.now(timezone.utc).isoformat(),
            }
            save_state(state)
            return state
        committed = commit.returncode == 0
    push = run(["git", "push", "-u", "origin", BRANCH], check=False)
    ok = push.returncode == 0
    state = {
        "ok": ok,
        "committed": committed,
        "pushed": ok,
        "at": datetime.now(timezone.utc).isoformat(),
        "url": "https://tiagopenacho.github.io/endstep/",
        "error": "" if ok else (push.stderr or push.stdout or "Push failed")[:240],
    }
    save_state(state)
    return state


if __name__ == "__main__":
    result = publish_site()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result.get("ok") else 1)
