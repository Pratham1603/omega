from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.styles import Style


# ============================================================
# STEP 1 — INPUT HISTORY LOCATION
# ============================================================

# User ke previous prompts permanently store karenge.
# Omega restart karne ke baad bhi history available rahegi.

# Windows location:
# C:\Users\Pratham\.omega\history

HISTORY = Path.home() / ".omega" / "history"


# ============================================================
# STEP 2 — DEFINE PROMPT STYLE
# ============================================================

# Terminal input ka color aur appearance define karna.
# Existing Omega theme ke according green rakhenge.

STYLE = Style.from_dict({
    "prompt": "bold #9ece6a"
})


# ============================================================
# STEP 3 — CREATE KEYBOARD BINDINGS
# ============================================================

# Custom keyboard shortcuts register karne ke liye
# KeyBindings object create kar rahe hain.

bindings = KeyBindings()


# ============================================================
# STEP 4 — CTRL + LEFT ARROW
# ============================================================

# Cursor ko ek word peeche move karna.

@bindings.add("c-left")
def move_word_left(event):

    buffer = event.current_buffer

    # Previous word ki starting position find karo.

    position = buffer.document.find_previous_word_beginning()

    if position is not None:
        buffer.cursor_position += position


# ============================================================
# STEP 5 — CTRL + RIGHT ARROW
# ============================================================

# Cursor ko ek word aage move karna.

@bindings.add("c-right")
def move_word_right(event):

    buffer = event.current_buffer

    # Next word ki beginning find karo.

    position = buffer.document.find_next_word_beginning()

    if position is not None:
        buffer.cursor_position += position

    else:

        # Agar next word nahi hai toh cursor
        # text ke end tak move karo.

        buffer.cursor_position = len(buffer.text)


# ============================================================
# STEP 6 — SHARED PROMPT SESSION
# ============================================================

# Har user input ke liye naya PromptSession create
# karne ki zaroorat nahi hai.

# Ek hi session ko repeatedly reuse karenge.

SESSION = None


# ============================================================
# STEP 7 — READ USER INPUT
# ============================================================

def read(prompt: str = "You > ") -> str:

    global SESSION

    # First input ke time session initialize karo.

    if SESSION is None:

        # .omega directory exist nahi karti hai
        # toh automatically create karo.

        HISTORY.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # Interactive prompt session create karna.

        SESSION = PromptSession(

            # Previous prompts disk par save karna.
            history=FileHistory(str(HISTORY)),

            # Custom keyboard shortcuts.
            key_bindings=bindings,

            # Terminal prompt styling.
            style=STYLE,

            # Long input lines automatically wrap hongi.
            wrap_lines=True,

            # Enter press karne par prompt submit hoga.
            multiline=False,

            # History search enable karna.
            enable_history_search=True
        )

    # User se input receive karna.

    return SESSION.prompt(
        HTML(f"<prompt>{prompt.replace('>', '&gt;')}</prompt>")
    )