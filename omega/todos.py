"""Omega Stage 10 — ek user request ka live plan."""
from html import escape

# STEP 1 — Gemini ko batana hai ki plan kab aur kaise update karna hai.
# ============================================================
# STEP 1 — STRICT TODO PLANNING INSTRUCTIONS
# ============================================================

TODO_PROMPT = """
TASK PLANNING RULES:

For every multi-step request, use write_todos
before executing any other tool, except read_skill
when a relevant skill is required first.

1. Break the request into meaningful individual tasks.

2. Create the complete todo list before starting work.

3. Initially mark the first task as in_progress
   and all remaining tasks as pending.

4. Keep exactly one task in_progress while work remains.

5. Immediately after completing a task, call write_todos.

6. In the same update, mark the completed task as done
   and move the next task to in_progress.

7. Never complete multiple pending tasks in a single update.

8. Never execute the next planned task before updating
   the current task's status.

9. Always provide the complete updated todo list.

10. Mark the final task done before giving the final answer.

11. Never mark unsuccessful tasks as done.

12. If blocked, explain the blocker honestly.

13. Skip write_todos for simple single-step requests.

The latest <todos> block represents the current plan.
Use it to track progress across tool calls.
"""

MARKS = {"pending": "[ ]", "in_progress": "[~]", "done": "[x]"}
TODOS = []


# STEP 2 — List validate karo. Galat update se purana plan change nahi hoga.
def write_todos(todos):
    if not isinstance(todos, list):
        return "Error: todos must be a list."
    clean = []
    for item in todos:
        if not isinstance(item, dict) or item.get("status") not in tuple(MARKS):
            return "Error: Use pending, in_progress or done."
        row = {"status": item["status"]}
        for key in ("content", "activeForm"):
            value = item.get(key)
            if not isinstance(value, str) or not value.strip():
                return f"Error: Each task needs nonempty {key} text."
            row[key] = " ".join(value.split())
        clean.append(row)

    # Jab saare steps done ho jaate hain tab active step zero hoga.
    active = sum(row["status"] == "in_progress" for row in clean)
    unfinished = any(row["status"] != "done" for row in clean)
    if active != int(unfinished):
        return "Error: Keep exactly one unfinished step in_progress."

    TODOS[:] = clean
    return todos_prompt() or "Plan cleared."


# STEP 3 — Terminal aur model ko same checklist dikhani hai.
def todos_prompt():
    return "\n".join(f"{MARKS[t['status']]} {t['content']}" for t in TODOS)


def todos_note():
    plan = escape(todos_prompt(), quote=False)
    return f"\n<todos>\n{plan}\n</todos>" if plan else ""


def active_form():
    # Spinner mein 'Read file' ki jagah 'Reading file' dikhega.
    return next((t["activeForm"] for t in TODOS if t["status"] == "in_progress"), "")


# STEP 4 — Is tool ka input strings ki jagah objects ki list hai.
ITEM = {
    "type": "object",
    "properties": {
        "content": {"type": "string", "description": "Short step, e.g. Read file"},
        "activeForm": {"type": "string", "description": "Spinner text, e.g. Reading file"},
        "status": {"type": "string", "enum": list(MARKS)},
    },
    "required": ["content", "activeForm", "status"],
}

TODO_SCHEMA = {
    "type": "function",
    "function": {
        "name": "write_todos",
        "description": "Replace the entire checklist for this multi-step request.",
        "parameters": {
            "type": "object",
            "properties": {"todos": {"type": "array", "items": ITEM}},
            "required": ["todos"],
        },
    },
}
