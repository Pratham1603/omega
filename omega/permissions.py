import re
import shlex

from pathlib import Path
from unicodedata import name


# ============================================================
# STEP 1 — PROJECT ROOT
# ============================================================

# Jis directory se Omega launch hua hai,
# usko current project directory consider karenge.

PROJECT = Path.cwd().resolve()


# ============================================================
# STEP 2 — PERMISSION RULES
# ============================================================

# Teen types ki permissions hongi.
#
# allow → Automatically execute karo.
# ask   → User ki permission lo.
# deny  → Execution completely block karo.


# Simple read-only commands jo automatically execute honge.
# Exact commands match karenge taaki unsafe arguments
# accidentally approve na ho jaayein.

ALLOWED_COMMANDS = {
    "pwd",
    "ls",
    "ls -a",
    "ls -l",
    "ls -la",
    "ls -al",
    "ls -R",
    "ls -F",
    "git status",
    "git status --short",
    "git log --oneline",
    "git branch",
    "git branch --show-current",
    "git ls-files",
    "python --version",
    "uv --version",
}


# Potentially destructive commands.
# Inhe agent directly execute nahi kar sakega.

DENIED_COMMANDS = {
    "rm",
    "rmdir",
    "sudo",
    "chmod",
    "chown",
    "shutdown",
    "reboot",
    "mkfs",
    "format",
    "del",
    "rd",
}


# Risky Git operations.

DENIED_GIT_COMMANDS = {
    "push",
    "reset",
    "clean",
}


# ============================================================
# STEP 3 — BASH COMMAND PERMISSION CHECK
# ============================================================

def decide(command: str) -> str:

    # Empty ya invalid command reject karo.

    if not isinstance(command, str) or not command.strip():
        return "deny"

    command = command.strip()

    # Environment files ka direct access block karo.

    if re.search(
        r"(?i)(?:^|[\\/\\\s\"'])\.env(?:$|[.\s\"'])",
        command
    ):
        return "deny"

    # Compound commands ko separately inspect karo.
    #
    # Example:
    # ls && rm hello.txt

    parts = re.split(
        r"&&|\|\||;|\||&|\n",
        command
    )

    for part in parts:

        try:

            # Command ko individual arguments mein divide karo.

            tokens = shlex.split(part.strip())

        except ValueError:

            # Complex syntax automatically approve mat karo.

            continue

        if not tokens:
            continue

        executable = tokens[0].lower()

        # Destructive command check karo.

        if executable in DENIED_COMMANDS:
            return "deny"

        # Dangerous Git operation check karo.

        if executable == "git" and len(tokens) > 1:

            if tokens[1].lower() in DENIED_GIT_COMMANDS:
                return "deny"

    # Sirf explicitly trusted commands auto-approve honge.

    if command in ALLOWED_COMMANDS:
        return "allow"

    # Baaki unknown ya complex commands ke liye
    # user approval compulsory rahega.

    return "ask"


# ============================================================
# STEP 4 — FILE PERMISSION CHECK
# ============================================================

def check_path(path: str) -> tuple[str, str]:

    try:

        if not isinstance(path, str) or not path.strip():
            return "deny", "Invalid file path."

        # Relative path ko absolute path mein convert karo.

        target = (PROJECT / path).resolve()

        # Project ke bahar file access block karo.

        if not target.is_relative_to(PROJECT):
            return "deny", "Outside project directory."

        # Project ke relative path ke saare parts check karo.

        parts = target.relative_to(PROJECT).parts

        for part in parts:

            name = part.lower()

            # Environment files protect karo.

            if name.startswith(".env"):
                return "deny", "Environment files are restricted."

            # Git internal files protect karo.

            if name == ".git":
                return "deny", "Git metadata is restricted."

            # Common private key files protect karo.

            if name in {"id_rsa", "id_ed25519"}:
                return "deny", "Private keys are restricted."

            if name.endswith((".pem", ".key")):
                return "deny", "Sensitive key files are restricted."

        return "allow", "Project file."

    except (OSError, ValueError, RuntimeError):

        return "deny", "Invalid or inaccessible path."


# ============================================================
# STEP 5 — CENTRAL PERMISSION ENGINE
# ============================================================

def check(name: str, args: dict) -> tuple[str, str]:

    # Har tool call execution se pehle
    # is function ke through pass hoga.

    if not isinstance(args, dict):
        return "deny", "Invalid tool arguments."

    # --------------------------------------------------------
    # BASH TOOL
    # --------------------------------------------------------

    if name == "bash":

        command = args.get("command", "")

        action = decide(command)

        return action, f"Execute command: {command!r}"

    # --------------------------------------------------------
    # FILE TOOLS
    # --------------------------------------------------------

    if name in {"read_file", "write_file", "str_replace"}:

        path = args.get("path", "")

        action, reason = check_path(path)

        # Sensitive file hai toh immediately block karo.

        if action == "deny":
            return action, reason

        # Reading automatically allow karo.

        if name == "read_file":
            return "allow", f"Read file: {path}"

        # New file creation ke liye approval.

        if name == "write_file":
            return "ask", f"Create file: {path}"

        # Existing file edit ke liye approval.
        # Integration mein diff preview preserve karenge.

        if name == "str_replace":
            return "ask", f"Edit file: {path}"

    # --------------------------------------------------------
    # INTERNAL TOOLS
    # --------------------------------------------------------

    # Skill reading aur todo planning ke liye
    # unnecessary approval ki zaroorat nahi hai.

    # Internal tools ko automatically allow karo.
    # read_output sirf registered temporary files
    # retrieve kar sakta hai.

    if name in {"read_skill", "write_todos", "read_output"}:

        return "allow", f"Internal tool: {name}"

    # --------------------------------------------------------
    # UNKNOWN TOOLS
    # --------------------------------------------------------

    # Unknown tool ko default mein block karo.

    return "deny", f"Unknown tool: {name}"