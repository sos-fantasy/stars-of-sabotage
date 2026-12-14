"""What the owner sees when a social card fails (owner, Dec 14, 2026).

GitHub's own "Run failed" email cannot carry custom text, so a failed card also opens a GitHub
issue that mentions the repo owner. GitHub emails that issue in full, with the steps to fix and
retry. The same steps go to the run page (annotation and job summary). A later failure of the
same card comments on its issue instead of opening another; a successful build closes it.

Every GitHub call goes through the gh CLI and runs only inside Actions (GH_TOKEN and
GITHUB_REPOSITORY set). Anywhere else, including tests, they do nothing.
"""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
WORKFLOW = "social-schedule.yml"


def _repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY", "sos-fantasy/stars-of-sabotage")


def run_url() -> str:
    rid = os.environ.get("GITHUB_RUN_ID")
    return f"https://github.com/{_repo()}/actions/runs/{rid}" if rid else ""


def _on() -> bool:
    return bool(os.environ.get("GH_TOKEN") and os.environ.get("GITHUB_REPOSITORY"))


def _gh(*args: str) -> str:
    return subprocess.run(["gh", *args, "-R", _repo()], check=True, capture_output=True, text=True).stdout.strip()


def when(due: datetime) -> str:
    """Slot time in ET, e.g. 'Sat Dec 12, 5:00 PM ET'."""
    t = due.astimezone(ET)
    return f"{t:%a %b} {t.day}, {t.hour % 12 or 12}:{t:%M} {'AM' if t.hour < 12 else 'PM'} ET"


def annotate(card_id: str, error: str) -> None:
    """Shows on the run page's Annotations box instead of 'Process completed with exit code 1'."""
    msg = error.replace("%", "%25").replace("\r", "").replace("\n", " ")
    print(f"::error title=Card failed: {card_id}::{msg}. Steps to fix and retry are in the run summary "
          f"and in the GitHub issue for this card.")


def steps(card_id: str, error: str, due: datetime | None, log: str, owner: str = "") -> str:
    """The issue body. Plain steps, written to be followed months from now."""
    wf = f"https://github.com/{_repo()}/actions/workflows/{WORKFLOW}"
    head = f"@{owner} the" if owner else "The"
    lines = [
        f"{head} social card `{card_id}` crashed while building and did not post.",
        "",
        f"- Error: `{error}`",
    ]
    if due:
        lines.append(f"- Scheduled for: {when(due)}")
    if log:
        lines.append(f"- Run log: {log}")
    lines += [
        "",
        "Other cards keep posting on schedule. This card waits until you retry it, and it gets later "
        "every day, so posting it at all is your call.",
        "",
        "## To post it",
        "",
        "1. Read the error. If it looks like a one-off (a timeout, a network or GitHub error), skip to step 3.",
        "2. Get the code fixed. In Claude, open the Stars of Sabotage project, paste the link to this issue "
        "and ask for a fix. The fix has to be on main before you retry.",
        f"3. Open {wf} and click **Run workflow**. Leave the branch on `main`, tick **Retry failed cards**, "
        "and click the green **Run workflow** button. Live cards post to Instagram and Facebook as soon as "
        "they build.",
        "4. Wait a few minutes and check this issue. A successful build closes it with a comment. A new "
        "failure adds a comment with the new error; start again at step 1.",
        "",
        "## To drop it",
        "",
        "Close this issue. **Retry failed cards** skips every card whose issue is closed. To post it later "
        f"anyway, reopen the issue and retry, or type `{card_id}` in the **card** box on Run workflow.",
    ]
    return "\n".join(lines) + "\n"


def summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def report(card_id: str, entry: dict, due: datetime | None) -> dict:
    """Open an issue for a newly failed card, or comment on its open issue. Returns the entry,
    with "issue" set when one exists."""
    body = steps(card_id, entry["error"], due, run_url(), os.environ.get("GITHUB_REPOSITORY_OWNER", ""))
    summary(f"## Card failed: `{card_id}`\n\n" + body)
    if not _on():
        return entry
    try:
        n = entry.get("issue")
        if n and is_open(n):
            _gh("issue", "comment", str(n), "--body",
                f"Failed again.\n\n- Error: `{entry['error']}`\n- Run log: {run_url()}\n\nSteps are in the issue above.")
        else:
            url = _gh("issue", "create", "--title", f"Social card failed: {card_id}", "--body", body)
            entry["issue"] = int(url.rstrip("/").rsplit("/", 1)[-1])
    except Exception as e:  # the alert must never hide the build failure itself
        print(f"could not open or update the issue for {card_id}: {e}")
    return entry


def is_open(issue: int) -> bool:
    if not _on():
        return True
    try:
        return json.loads(_gh("issue", "view", str(issue), "--json", "state"))["state"] == "OPEN"
    except Exception:
        return True  # unknown: treat as open, so a retry is never silently skipped


def resolved(card_id: str, issue: int | None) -> None:
    """Card built after an earlier failure: close its issue."""
    if not (issue and _on()):
        return
    try:
        _gh("issue", "close", str(issue), "--comment",
            f"`{card_id}` built in {run_url()}. If it is a live card it posts in the same run.")
    except Exception as e:
        print(f"could not close issue {issue}: {e}")
