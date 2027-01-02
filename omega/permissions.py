"""Stage 11 + 15 — tool execute hone se pehle policy check karo."""
import re
import shlex
from pathlib import Path

PROJECT = Path.cwd().resolve()

# STEP 1 — Sirf exact match par Bash auto-approve karo.
ALLOWED_COMMANDS = {
    "pwd", "ls", "ls -a", "ls -l", "ls -la", "ls -al", "ls -R", "ls -F",
    "git status", "git status --short", "git log --oneline", "git branch",
    "git branch --show-current", "git ls-files", "python --version", "uv --version",
}
DENIED_COMMANDS = {
    "rm", "rmdir", "sudo", "chmod", "chown", "shutdown", "reboot",
    "mkfs", "format", "del", "rd",
}
DENIED_GIT_COMMANDS = {"push", "reset", "clean"}


# STEP 2 — Ye basic approval policy hai. Isolation Docker handle karta hai.
def decide(command: str) -> str:
    if not isinstance(command, str) or not command.strip():
        return "deny"
    command = command.strip()
    if ".env" in command.lower():
        return "deny"
    for part in re.split(r"[;&|\n]", command):
        try:
            tokens = shlex.split(part.strip())
        except ValueError:
            continue
        if not tokens:
            continue
        executable = tokens[0].lower()
        if executable in DENIED_COMMANDS:
            return "deny"
        if executable == "git" and len(tokens) > 1 and tokens[1].lower() in DENIED_GIT_COMMANDS:
            return "deny"
    return "allow" if command in ALLOWED_COMMANDS else "ask"


# STEP 3 — Project ke bahar aur sensitive paths par access roko.
def check_path(path: str) -> tuple[str, str]:
    try:
        if not isinstance(path, str) or not path.strip():
            return "deny", "Invalid file path."
        relative = Path(path)
        if relative.anchor or ".." in relative.parts or ":" in path:
            return "deny", "Use a project-relative path."
        target = (PROJECT / relative).resolve()
        if not target.is_relative_to(PROJECT):
            return "deny", "Outside project directory."
        for part in (*relative.parts, *target.relative_to(PROJECT).parts):
            name = part.lower().rstrip(" .")
            if name.startswith(".env") or name in {".git", "id_rsa", "id_ed25519"}:
                return "deny", "Sensitive path restricted."
            if name.endswith((".pem", ".key")):
                return "deny", "Sensitive key files restricted."
        return "allow", "Project file."
    except (OSError, ValueError, RuntimeError):
        return "deny", "Invalid or inaccessible path."


# STEP 4 — Main agent approval maang sakta hai. Explorer sirf allow use karega.
def check(name: str, args: dict) -> tuple[str, str]:
    if not isinstance(args, dict):
        return "deny", "Invalid arguments."
    if name == "bash":
        command = args.get("command", "")
        return decide(command), f"Execute command: {command!r}"
    if name in {"read_file", "write_file", "str_replace"}:
        path = args.get("path", "")
        action, reason = check_path(path)
        if action == "deny":
            return action, reason
        if name == "read_file":
            return "allow", f"Read file: {path!r}"
        return "ask", f"{name}: {path!r}"
    if name in {"read_skill", "write_todos", "read_output", "task"}:
        return "allow", f"Internal tool: {name}"
    return "deny", f"Unknown tool: {name}"
