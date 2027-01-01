from . import session
from .context import SEEN
from .todos import TODOS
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

    # Available options ko numbered list mein display karo.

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

    # Invalid selection handle karo.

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

    # Omega ka welcome banner dobara display karo.

    ui.banner()

    # Current conversation history retrieve karo.

    for message in chat.history():

        role = message.get("role")
        content = message.get("content")

        # Empty messages skip karo.

        if not isinstance(content, str) or not content:
            continue

        # Previous user messages display karo.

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

        # Tool outputs aur internal messages skip karenge
        # taaki terminal unnecessarily cluttered na ho.


# ============================================================
# STEP 4 — RESET TEMPORARY STATE
# ============================================================

def reset_state():

    # Previous file tracking information clear karo.

    SEEN.clear()

    # Previous task planning state clear karo.

    TODOS.clear()


# ============================================================
# STEP 5 — SLASH COMMAND HANDLER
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

            # Selected conversation load karo.

            chat = session.Session(rows[choice][1])

            reset_state()

            redraw(chat)

            note(f"Resumed {len(chat.turns)} turns.")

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
                f"Rewound. {len(chat.turns)} turns remain."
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
    # COMMAND 4 — HELP
    # --------------------------------------------------------

    else:

        note("/sessions   /rewind   /new   /help   /exit")

    return chat