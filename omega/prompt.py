"""Interactive editor for Omega. No model or filesystem writes."""
import os
from prompt_toolkit import PromptSession
from prompt_toolkit.application import get_app, run_in_terminal
from prompt_toolkit.completion import Completer, Completion, PathCompleter
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.styles import Style
from prompt_toolkit.layout import HSplit, VSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.utils import get_cwidth

def edge(width,ends):
    return ends[0]+"─"*max(0,width-2)+ends[1]

def status_line(width,footer):
    text=footer(width)
    return "│ "+text+" "*max(0,width-4-get_cwidth(text))+" │"


# STEP 1 — Existing commands ko forward karo. UI shortcuts ui.ask() handle karega.
COMMANDS = ["/help","/new","/sessions","/rewind","/compact","/exit","/ui","/verbose","/details"]

class Suggestions(Completer):
    def __init__(self):
        self.paths = PathCompleter(only_directories=False,expanduser=True,
                                  file_filter=lambda p: not os.path.basename(p).lower().startswith(".env"))

    def get_completions(self,document,complete_event):
        before = document.text_before_cursor
        if before.startswith("/") and " " not in before and before.count("/")==1:
            for name in COMMANDS:
                if name.startswith(before):
                    yield Completion(name,start_position=-len(before))
        else:
            # Tab dabane par local paths suggest honge. Koi file read nahi hogi.
            yield from self.paths.get_completions(document,complete_event)

# STEP 2 — Session lazy initialize hota hai. Imports par terminal access nahi chahiye.
class Editor:
    def __init__(self,footer,details):
        keys = KeyBindings()

        @keys.add("enter")
        def submit(event):
            buf = event.current_buffer
            if buf.complete_state:
                buf.complete_state = None
            elif buf.text.strip():
                buf.validate_and_handle()

        @keys.add("escape","enter")
        @keys.add("c-j")
        def newline(event):
            event.current_buffer.insert_text("\n")

        @keys.add("c-o")
        def show_details(event):
            run_in_terminal(details)

        @keys.add("<sigint>")
        @keys.add("c-c", eager=True)
        def cancel(event):
            if event.current_buffer.text:
                event.current_buffer.reset()
            else:
                event.app.exit(exception=KeyboardInterrupt)

        # STEP 3 — In-memory history se prompts disk par duplicate nahi honge.
        no_color = "NO_COLOR" in os.environ
        theme = {} if no_color else {
            "edge":"#bfc6d1","stats":"#a9c9f5","prompt":"bold #62e5de", "bottom-toolbar":"bg:#1c2434 #c9d7eb",
            "completion-menu.completion":"bg:#1c2434 #c9d7eb",
            "completion-menu.completion.current":"bg:#62e5de #101521 bold",
            "continuation":"#99a5bd"}
        self.session = PromptSession(
            history=InMemoryHistory(), completer=Suggestions(), complete_while_typing=False,
            key_bindings=keys, multiline=True, style=Style.from_dict(theme),
            prompt_continuation=lambda width, line, wrap: [("class:continuation","  " if wrap else "· ")],
            erase_when_done=True,
            refresh_interval=1, reserve_space_for_menu=0, enable_history_search=True)

        # STEP 4 — Original editor aur completion menu ko square frame mein rakho.
        # Application ka focus aur key bindings same rahenge.
        layout = self.session.app.layout
        def width():
            return max(1,get_app().output.get_size().columns)
        def border(pair):
            return Window(FormattedTextControl(lambda:edge(width(),pair)),
                          height=1,style="class:edge")
        # Stats alag row mein hain, isliye long prompt counters ko overwrite nahi karega.
        status=Window(FormattedTextControl(lambda:status_line(width(),footer)),
                      height=1,style="class:stats")
        layout.container = HSplit([
            border("┌┐"),
            VSplit([Window(width=1,char="│",style="class:edge"),
                    layout.container,Window(width=1,char="│",style="class:edge")]),
            border("├┤"),status,border("└┘")
        ])
        layout.update_parents_relations()

    def read(self):
        return self.session.prompt([("class:prompt"," ❯ ")])
