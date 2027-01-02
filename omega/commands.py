from openai import OpenAIError

from . import session
from . import compact
from . import history

from .context import SEEN
from .todos import TODOS, TODO_PROMPT
from .ui import ui


# ============================================================
# STEP 1 — DISPLAY SYSTEM MESSAGES
# ============================================================

def note(text):

    # System messages ko plain text mein display karo.

    ui.console.print(
        str(text),
        markup=False,
        highlight=False
    )


# ============================================================
# STEP 2 — NUMBERED SELECTION MENU
# ============================================================

def pick(labels):

    # Available options numbered list mein display karo.

    for number, label in enumerate(labels, 1):

        preview = " ".join(label.split())[:100]

        note(f"{number}. {preview}")

    # User se selection receive karo.

    value = ui.console.input(
        "Number (Enter to cancel) > "
    ).strip()

    # Empty input par selection cancel karo.

    if not value:
        return None

    # Invalid selection prevent karo.

    if not value.isdecimal() or not 1 <= int(value) <= len(labels):

        raise ValueError("Invalid choice.")

    # Python indexing zero se start hoti hai.

    return int(value) - 1


# ============================================================
# STEP 3 — REDRAW TERMINAL
# ============================================================

def redraw(chat):

    # Existing terminal screen clear karo.

    ui.console.clear()

    # Omega welcome banner display karo.

    ui.banner()

    # Current conversation history retrieve karo.

    for message in chat.history():

        role = message.get("role")

        content = message.get("content")

        # Empty messages skip karo.

        if not isinstance(content, str) or not content:

            continue

        # Compacted summary ko normal user
        # message ki tarah display nahi karna hai.

        if role == "user" and content.startswith(
            history.SUMMARY
        ):

            note("[Earlier conversation summarized]")

            continue

        # Previous user prompts display karo.

        if role == "user":

            ui.console.print()

            ui.console.print(
                f"You > {content}",
                style="bold bright_green",
                markup=False
            )

        # Previous assistant responses display karo.

        elif role == "assistant":

            ui.agent(content)

        # Tool outputs aur internal messages skip karo.


# ============================================================
# STEP 4 — RESET TEMPORARY STATE
# ============================================================

def reset_state():

    # Previous file tracking information clear karo.

    SEEN.clear()

    # Previous todo planning state clear karo.

    TODOS.clear()

    # Temporary tool output files remove karo.

    history.sweep()


# ============================================================
# STEP 5 — MANUAL CONTEXT COMPACTION
# ============================================================

def manual_compact(chat):

    from .llm import SYSTEM_PROMPT

    # Empty conversation check karo.

    if not chat.turns:

        note("No conversation available to compact.")
        return chat

    # System prompt prepare karo.

    system = (
        SYSTEM_PROMPT
        + TODO_PROMPT
        + "\nPast tool outputs may be stale. "
        "Read files again before editing."
    )

    # Complete conversation retrieve karo.

    messages = [
        {
            "role": "system",
            "content": system
        }
    ] + chat.history()

    # Estimated token count before compaction.

    before = history.estimate(messages)

    note(f"Current context: {before:,} estimated tokens")

    try:

        # Conversation summarize karo.

        with ui.console.status(
            "[bold bright_cyan]Compacting context...",
            spinner="dots"
        ):

            reduced = compact.compact(messages)

        # Updated token count calculate karo.

        after = history.estimate(reduced)

        if after >= before:

            note("Nothing old enough to compact.")
            return chat

        # Compacted history save karo.

        chat.save_compaction(reduced)

        # Rich UI statistics display karo.

        ui.compacted(before, after)

    except (OpenAIError, ValueError, OSError) as error:

        # Compaction fail hone par original history preserve karo.

        note(f"Compaction failed: {error}")

    return chat


# ============================================================
# STEP 6 — SLASH COMMAND HANDLER
# ============================================================

def handle(command, chat):

    # --------------------------------------------------------
    # COMMAND 1 — SAVED SESSIONS
    # --------------------------------------------------------

    if command == "/sessions":

        rows = session.available()

        if not rows:

            note("No saved chats in this project.")

            return chat

        choice = pick([

            f"{path.stem}  {title}"

            for _, path, title in rows
        ])

        if choice is not None:

            # Selected conversation restore karo.

            chat = session.Session(rows[choice][1])

            reset_state()

            redraw(chat)

            note(
                f"Resumed {len(chat.turns)} turns."
            )

    # --------------------------------------------------------
    # COMMAND 2 — REWIND CONVERSATION
    # --------------------------------------------------------

    elif command == "/rewind":

        if not chat.turns:

            note("Nothing to rewind.")

            return chat

        note(
            "Choose the FIRST prompt to forget. "
            "Files stay unchanged."
        )

        choice = pick([

            turn[0]["content"]

            for turn in chat.turns
        ])

        if choice is not None:

            # Selected point se conversation rewind karo.

            chat.rewind(choice)

            reset_state()

            redraw(chat)

            note(
                f"Rewound. "
                f"{len(chat.turns)} turns remain."
            )

    # --------------------------------------------------------
    # COMMAND 3 — NEW CONVERSATION
    # --------------------------------------------------------

    elif command == "/new":

        # Fresh conversation initialize karo.

        chat = session.Session()

        reset_state()

        redraw(chat)

        note("Started a fresh chat.")

    # --------------------------------------------------------
    # COMMAND 4 — MANUAL COMPACTION
    # --------------------------------------------------------

    elif command == "/compact":

        chat = manual_compact(chat)

    # --------------------------------------------------------
    # COMMAND 5 — HELP
    # --------------------------------------------------------

    else:

        note("Available Commands:")

        note("/sessions  - Resume a saved conversation")

        note("/rewind    - Rewind conversation history")

        note("/new       - Start a fresh conversation")

        note("/compact   - Summarize older conversation")

        note("/help      - Show available commands")

        note("/exit      - Exit Omega")

    return chat