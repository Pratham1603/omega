"""Omega tools — Python 3.10+, Windows Git Bash."""
import difflib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .skills import read_skill
from .todos import TODO_SCHEMA, write_todos
from .context import note_read


# ============================================================
# STEP 1 — Common schema builder
# ============================================================
# Gemini ko tool ka naam, description aur arguments dikhte hain.
# Simple tools ke arguments strings hain, isliye same JSON baar-baar nahi likhna.
def schema(tool_name, description, **fields):
    return {
        "type": "function",
        "function": {
            "name": tool_name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    key: {"type": "string", "description": help_text}
                    for key, help_text in fields.items()
                },
                "required": list(fields),
            },
        },
    }


# ============================================================
# TOOL 1 — Bash
# ============================================================
BASH_TOOL = schema(
    "bash", "Run a Bash command after user approval. Use file tools for edits.",
    command="The Bash command to execute.",
)


def bash(command: str) -> str:
    # Browser skills bhi isi Git Bash executable ka use karti hain.
    bash_path = r"C:\Program Files\Git\bin\bash.exe"
    print("\nRequested Command:", repr(command))
    if input("Execute command? (y/n): ").strip().lower() != "y":
        return "Command execution cancelled."

    try:
        # Windows par Unicode output ke liye encoding explicitly set karo.
        result = subprocess.run(
            [bash_path, "-c", command],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120,
        )
        # Standard output aur error output dono capture karo.
        stdout = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()

        # Dono outputs combine karo.
        output = "\n".join(
            part for part in (stdout, stderr) if part
        )

        # Failed command ka actual error return karo.
        if result.returncode != 0:
            return f"Error (exit code {result.returncode}): {output}"

        # Successful command ka output return karo.
        return output or "Command executed successfully (exit code 0)."
    except subprocess.TimeoutExpired:
        return "Error: Command execution timed out."
    except FileNotFoundError:
        return "Error: Git Bash executable not found."
    except OSError as error:
        return f"Error: {error}"


# ============================================================
# STEP 2 — File tools ke liye common path check
# ============================================================
# Agent ko project root se launch karo. Wahi file tools ki boundary hai.
# Ye checks Bash par apply nahi hote, isliye Bash approval zaroori hai.
def project_file(path: str) -> Path:
    if not isinstance(path, str) or not path.strip():
        raise ValueError("Provide a relative file path.")
    root = Path.cwd().resolve()
    relative = Path(path)
    if relative.anchor or ".." in relative.parts or ":" in path:
        raise ValueError("Use a project-relative path without '..'.")
    if any(part.endswith((" ", ".")) for part in relative.parts):
        raise ValueError("Invalid trailing space or dot in path.")

    # Symlink ke through project ke bahar ya restricted file tak mat jao.
    target = (root / relative).resolve()
    if target == root or not target.is_relative_to(root):
        raise ValueError("Expected a file inside the project directory.")
    for part in (*relative.parts, *target.relative_to(root).parts):
        if part.lower().startswith(".env") or part.lower() == ".git":
            raise ValueError("Environment files and Git metadata are restricted.")
    return target


# ============================================================
# TOOL 2 — Read file
# ============================================================
READ_FILE_TOOL = schema(
    "read_file", "Read a UTF-8 project file before editing it.",
    path="Relative path, for example omega/llm.py.",
)


def read_file(path: str) -> str:
    try:
        target = project_file(path)
        if not target.is_file():
            return f"Error: File not found or not a regular file: {path}"
        # Stage 7 — read se pehle timestamp lo. Agar read ke beech file
        # change hui toh next reminder us change ko bhi detect kar sakega.
        mtime_ns = target.stat().st_mtime_ns
        content = target.read_text(encoding="utf-8")
        note_read(target, mtime_ns)
        return content
    except UnicodeDecodeError:
        return "Error: Cannot read this file as UTF-8 text."
    except (OSError, ValueError, RuntimeError) as error:
        return f"Error: {error}"


# ============================================================
# TOOL 3 — Read skill
# ============================================================
# Function skills.py se import hua hai. Yahan sirf schema chahiye.
READ_SKILL_TOOL = schema(
    "read_skill", "Read the complete instructions of an available skill.",
    name="Skill name, for example code-review or ego-browser.",
)


# ============================================================
# TOOL 4 — Write file
# ============================================================
WRITE_FILE_TOOL = schema(
    "write_file", "Create a NEW UTF-8 file and missing parent folders. Never overwrites.",
    path="New project-relative file path, for example demo/calculator.py.",
    content="Complete contents of the new file.",
)


def write_file(path: str, content: str) -> str:
    try:
        target = project_file(path)
        if not isinstance(content, str):
            return "Error: content must be a string."
        data = content.encode("utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)

        # 'x' = exclusive create. Existing file ho toh Python khud rok dega.
        with target.open("xb") as file:
            file.write(data)
        return f"Created {path} ({len(data)} bytes)."
    except FileExistsError:
        return "Error: Already exists. Use read_file and str_replace."
    except (OSError, ValueError, RuntimeError) as error:
        return f"Error: {error}"


# ============================================================
# TOOL 5 — Exact string replacement
# ============================================================
STR_REPLACE_TOOL = schema(
    "str_replace",
    "Edit one exact, unique block after read_file. Preserve indentation. "
    "If ambiguous, include more surrounding lines. Respect declined edits.",
    path="Existing project-relative file path.",
    old_str="Exact non-empty text to match once, including whitespace.",
    new_str="Replacement text. An empty string removes the matched block.",
)


def str_replace(path: str, old_str: str, new_str: str) -> str:
    try:
        target = project_file(path)
        if not target.is_file():
            return "Error: Existing file required. Use write_file for a new file."
        if not isinstance(old_str, str) or not old_str or not isinstance(new_str, str):
            return "Error: Provide non-empty old_str and a string new_str."

        # Raw bytes se original line endings preserve kar sakte hain.
        original = target.read_bytes()
        if b"\x00" in original:
            return "Error: Expected a UTF-8 text file."
        text = original.decode("utf-8")
        old = old_str.replace("\r\n", "\n")
        new = new_str.replace("\r\n", "\n")
        normalized = text.replace("\r\n", "\n")
        start = normalized.find(old)
        if start < 0:
            return "Error: No exact match. Read the file and check indentation."
        if normalized.find(old, start + 1) >= 0:
            return "Error: Multiple matches. Include more surrounding lines."
        if old == new:
            return "No changes needed."

        # Windows CRLF ya Unix LF preserve karo. Mixed endings ko silently mat badlo.
        if "\r\n" in text and "\n" in text.replace("\r\n", ""):
            return "Error: Mixed line endings."
        updated = normalized[:start] + new + normalized[start + len(old):]
        if "\r\n" in text:
            updated = updated.replace("\n", "\r\n")

        # Existing file change karne se pehle user ko exact diff dikhao.
        print("\nProposed edit:", repr(path))
        diff = difflib.unified_diff(
            text.splitlines(keepends=True), updated.splitlines(keepends=True),
            fromfile="before", tofile="after", n=2,
        )
        for line in diff:
            print(line.rstrip("\r\n").replace("\x1b", "\\x1b"))
        if input("Apply edit? [y/N] ").strip().lower() != "y":
            return "Edit declined. Do not retry or use Bash to bypass approval."

        # Same folder mein temporary copy banao. Write fail ho toh original safe rahe.
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
                temp = Path(file.name)
                file.write(updated.encode("utf-8"))
            shutil.copymode(target, temp)
            if target.read_bytes() != original:
                return "Error: File changed during review. Read it again."
            os.replace(temp, target)
            return f"Edited {path}. Replaced exactly one block."
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
    except (OSError, ValueError, RuntimeError) as error:
        return f"Error: {error}"


# ============================================================
# STEP 6 — Dynamic registry
# ============================================================
# Ek hi list se dono registries banti hain. Naya tool yahan ek baar add karo.
# agent.py TOOLS[name](**args) chalata hai. llm.py TOOL_SCHEMAS bhejta hai.
_REGISTRY = [
    (BASH_TOOL, bash),
    (READ_FILE_TOOL, read_file),
    (READ_SKILL_TOOL, read_skill),
    (WRITE_FILE_TOOL, write_file),
    (STR_REPLACE_TOOL, str_replace),
    (TODO_SCHEMA, write_todos),
]

TOOLS = {spec["function"]["name"]: fn for spec, fn in _REGISTRY}
TOOL_SCHEMAS = [spec for spec, _ in _REGISTRY]
