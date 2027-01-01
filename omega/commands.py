"""Slash commands local hain. Inke liye Gemini API call nahi hoti."""
from . import session
from .context import SEEN
from .ui import ui


def note(text):
    ui.console.print(str(text), markup=False, highlight=False)


def pick(labels):
    # STEP 1 — Rich terminal mein numbered choices dikhao.
    for number, label in enumerate(labels, 1):
        note(f"{number}. {' '.join(label.split())[:100]}")
    value = ui.console.input("Number (Enter to cancel) > ").strip()
    if not value:
        return None
    if not value.isdecimal() or not 1 <= int(value) <= len(labels):
        raise ValueError("Invalid choice.")
    return int(value) - 1


def handle(command, chat):
    # STEP 2 — Chat switch karte waqt purane file timestamps reset karo.
    if command == "/sessions":
        rows = session.available()
        if not rows:
            note("No saved chats in this project.")
            return chat
        choice = pick([f"{p.stem}  {title}" for _, p, title in rows])
        if choice is not None:
            chat = session.Session(rows[choice][1])
            SEEN.clear()
            note(f"Resumed {len(chat.turns)} turns.")
    elif command == "/rewind":
        if not chat.turns:
            note("Nothing to rewind.")
            return chat
        note("Choose the FIRST prompt to forget. Files stay unchanged.")
        choice = pick([turn[0]["content"] for turn in chat.turns])
        if choice is not None:
            chat.rewind(choice)
            SEEN.clear()
            note(f"Rewound. {len(chat.turns)} turns remain.")
    elif command == "/new":
        chat = session.Session()
        SEEN.clear()
        note("Started a fresh chat.")
    else:
        note("/sessions   /rewind   /new   /help   /exit")
    return chat
