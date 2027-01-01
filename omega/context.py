import subprocess

from datetime import datetime


# ============================================================
# STEP 1: GET CURRENT GIT BRANCH
# ============================================================

def git_branch():

    # Current Git branch ka naam retrieve karna
    try:
        result = subprocess.run(
            ["git", "branch", "--show-current"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        if result.returncode != 0:
            return "(not a git repository)"

        return result.stdout.strip() or "(detached)"

    except FileNotFoundError:
        return "(git unavailable)"


# ============================================================
# STEP 2: CREATE DYNAMIC CONTEXT REMINDER
# ============================================================

def reminder():

    # Har LLM API call se pehle latest
    # environment information generate karna.

    return {
        "role": "user",

        "content": (
            "<env>\n"
            f"time: {datetime.now():%Y-%m-%d %H:%M}\n"
            f"git branch: {git_branch()}\n"
            "</env>"
        )
    }