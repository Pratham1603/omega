import json

from contextlib import contextmanager

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.rule import Rule
from rich.prompt import Confirm
from . import sandbox
from . import prompt
from .todos import TODOS


# ============================================================
# STEP 1: DEFINE UI COLORS
# ============================================================

# Colors ko centrally define kar rahe hain
# taaki future mein theme change karna easy ho.

PRIMARY = "bright_cyan"
USER = "bright_green"
AGENT = "bright_magenta"
TOOL = "bright_yellow"
MUTED = "grey62"


# ============================================================
# STEP 2: CREATE UI CLASS
# ============================================================

class UI:

    def __init__(self):

        # Rich Console terminal rendering handle karega
        self.console = Console()

        # Entire session ka token consumption track karna
        self.total_input = 0
        self.total_output = 0
        self.total_tokens = 0
        self.total_calls = 0


    # ========================================================
    # STEP 3 — WELCOME BANNER
    # ========================================================

    def banner(self):

        self.console.print()

        # Omega ka existing welcome banner display karna.

        self.console.print(
            Panel(
                Text(
                    "Ω  OMEGA\nAI Coding Agent",
                    justify="center",
                    style=f"bold {PRIMARY}"
                ),
                border_style=PRIMARY,
                padding=(1, 4)
            )
        )

        # ====================================================
        # SANDBOX STATUS
        # ====================================================

        # Docker engine available hai ya nahi check karna.

        status = sandbox.name()

        # Docker available hai toh green color,
        # otherwise red color display karna.

        color = (
            "bright_green"
            if status == "Docker available"
            else "bright_red"
        )

        # Terminal mein sandbox status display karna.

        self.console.print(
            f"Sandbox: {status}",
            style=color,
            markup=False
        )

        # Exit instruction display karna.

        self.console.print(
            "Type /exit to quit",
            style=MUTED
        )


    # ========================================================
    # STEP 4 — INTERACTIVE USER INPUT
    # ========================================================

    def ask(self):

        self.console.print()

        try:

            # Prompt toolkit se interactive input lena.
            # History aur keyboard navigation automatically
            # handle ho jayenge.

            return prompt.read("You > ").strip()

        except (KeyboardInterrupt, EOFError):

            # Ctrl+C ya Ctrl+D par gracefully exit karna.

            return "/exit"

    # ========================================================
    # STEP 5 — READABLE TODO RENDERING
    # ========================================================

    def todos(self):

        # Empty todo list display nahi karni hai.

        if not TODOS:
            return

        # Completed tasks count karna.

        completed = sum(
            task["status"] == "done"
            for task in TODOS
        )

        total = len(TODOS)

        # Rich Text object create karna.
        # Har task ka color uske status par depend karega.

        checklist = Text()

        for index, task in enumerate(TODOS):

            status = task["status"]
            content = task["content"]

            # Completed task

            if status == "done":

                checklist.append(
                    "✓  ",
                    style="bold bright_green"
                )

                checklist.append(
                    content,
                    style="dim strike"
                )

            # Currently executing task

            elif status == "in_progress":

                checklist.append(
                    "▶  ",
                    style="bold bright_cyan"
                )

                checklist.append(
                    content,
                    style="bold bright_cyan"
                )

            # Pending task

            else:

                checklist.append(
                    "○  ",
                    style=MUTED
                )

                checklist.append(
                    content,
                    style=MUTED
                )

            # Last task ke baad extra newline avoid karo.

            if index < total - 1:
                checklist.append("\n")

        # Todo list ko panel mein display karna.

        self.console.print()

        self.console.print(
            Panel(
                checklist,
                title=f"Tasks ({completed}/{total})",
                title_align="left",
                border_style=(
                    "bright_green"
                    if completed == total
                    else PRIMARY
                ),
                padding=(0, 1)
            )
        )


    # ========================================================
    # STEP 5 — TOOL PERMISSION APPROVAL
    # ========================================================

    def approve(self, reason: str) -> bool:

        # User ko clearly dikhana hai ki agent
        # kaunsa operation perform karna chahta hai.

        self.console.print()

        # Permission request ko Rich Panel mein display karo.

        self.console.print(
            Panel(
                Text(reason, style="white"),
                title="Permission Required",
                title_align="left",
                border_style=TOOL,
                padding=(0, 1)
            )
        )

        try:

            # User se confirmation lena.
            # Enter press karne par default answer No hoga.

            return Confirm.ask(
                "[bold bright_yellow]Allow this action?[/]",
                default=False,
                console=self.console
            )

        # Ctrl+C ya EOF par permission deny karo.

        except (KeyboardInterrupt, EOFError):

            return False


    # ========================================================
    # STEP 6: AGENT RESPONSE
    # ========================================================

    def agent(self, text):

        # LLM ka response Markdown mein render karenge.
        # Isse headings, code blocks aur lists
        # properly formatted dikhengi.

        self.console.print()

        self.console.print(
            Panel(
                Markdown(text),
                title="Ω Omega",
                title_align="left",
                border_style=AGENT,
                padding=(1, 2)
            )
        )


    # ========================================================
    # STEP 8: TOOL EXECUTION OUTPUT
    # ========================================================

    def tool(self, name, args, result):

        # Arguments ko readable JSON format mein convert karna
        formatted_args = json.dumps(
            args,
            indent=2,
            ensure_ascii=False
        )

        # Terminal UI mein large output ko limit karna
        # Full result agent ko abhi bhi milega.

        output = str(result)

        if len(output) > 1500:
            output = output[:1500] + "\n... Output truncated"

        # Tool details aur output display karna
        self.console.print()

        self.console.print(
            Panel(
                Text(
                    f"Arguments:\n{formatted_args}"
                    f"\n\nOutput:\n{output}"
                ),
                title=f"Tool: {name}",
                title_align="left",
                border_style=TOOL,
                padding=(1, 2)
            )
        )


    # ========================================================
    # STEP 8: LOADING SPINNER
    # ========================================================

    @contextmanager
    def working(self):

        # Jab tak Gemini API response nahi deti,
        # terminal mein loading spinner show hoga.

        with self.console.status(
            f"[bold {PRIMARY}]Omega is thinking...",
            spinner="dots"
        ):

            # Yahan control temporarily calling code
            # ko return hota hai.

            yield

        # API call finish hote hi spinner stop ho jayega.


    # ========================================================
    # STEP 9: TOKEN USAGE
    # ========================================================

    def usage(self, stats):

        # Current API call ka usage extract karna

        input_tokens = stats.get("prompt_tokens") or 0
        output_tokens = stats.get("completion_tokens") or 0
        total = stats.get("total_tokens") or 0

        # Session totals update karna

        self.total_input += input_tokens
        self.total_output += output_tokens
        self.total_tokens += total
        self.total_calls += 1

        # Current API call ka consumption display karna

        self.console.print(
            f"Input: {input_tokens:,} | "
            f"Output: {output_tokens:,} | "
            f"Total: {total:,}",
            style=MUTED
        )

    # ========================================================
    # CONTEXT COMPACTION STATISTICS
    # ========================================================

    def compacted(self, before, after):

        # Compaction ke baad estimated savings calculate karo.

        saved = before - after

        percentage = (
            (saved / before) * 100
            if before else 0
        )

        # Rich table create karo.

        table = Table(
            title="Context Compaction",
            border_style=PRIMARY
        )

        table.add_column("Metric", style=PRIMARY)

        table.add_column("Value", style=USER)

        table.add_row(
            "Before",
            f"{before:,} tokens"
        )

        table.add_row(
            "After",
            f"{after:,} tokens"
        )

        table.add_row(
            "Estimated Tokens Saved",
            f"{saved:,}"
        )

        table.add_row(
            "Context Reduction",
            f"{percentage:.1f}%"
        )

        self.console.print()

        self.console.print(table)


    # ========================================================
    # STEP 10: SESSION SUMMARY
    # ========================================================

    def summary(self):

        self.console.print()
        self.console.print(Rule(style=PRIMARY))

        # Rich Table create karna
        table = Table(
            title="Omega Session Summary",
            border_style=PRIMARY
        )

        table.add_column("Metric", style=PRIMARY)
        table.add_column("Value", style=USER)

        table.add_row(
            "LLM Calls",
            str(self.total_calls)
        )

        table.add_row(
            "Input Tokens",
            f"{self.total_input:,}"
        )

        table.add_row(
            "Output Tokens",
            f"{self.total_output:,}"
        )

        table.add_row(
            "Total Tokens",
            f"{self.total_tokens:,}"
        )

        self.console.print(table)
        self.console.print(Rule(style=PRIMARY))


# ============================================================
# STEP 11: CREATE SHARED UI INSTANCE
# ============================================================

# Ek UI object create kar rahe hain jise
# baaki modules import karke use kar sakte hain.

ui = UI()