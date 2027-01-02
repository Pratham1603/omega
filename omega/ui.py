"""Omega terminal UI. Python 3.10+ / Rich / prompt_toolkit."""
import difflib
import json
import os
import re
import subprocess
import sys
import time
from collections import deque
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from rich.cells import cell_len
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich import box
from rich.console import Group
from rich.align import Align
from rich.prompt import Confirm
from rich.rule import Rule
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

from . import sandbox
from .todos import TODOS
from .prompt import Editor

# ============================================================
# STEP 1 — Theme aur safe terminal text
# ============================================================
# Ek hi jagah se colors badlo. Terminal ka apna background use hoga.
PRIMARY, USER, AGENT = "#62e5de", "#90dfaa", "#b69aff"
TOOL, MUTED, ERROR = "#ffca70", "#99a5bd", "#ff8089"
DIM = "#536480"
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")

def clean(value):
    # Terminal escape aur text direction controls ko visible rakho.
    return CONTROL.sub(lambda m: ascii(m.group())[1:-1], str(value))

def short(value, width):
    text = Text(" ".join(clean(value).split()))
    text.truncate(max(1, width), overflow="ellipsis")
    return text.plain

def duration(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes}:{seconds:02d}"

def branch():
    # Sirf local Git metadata. Har keystroke par subprocess nahi chalana.
    try:
        p = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                           capture_output=True, timeout=1, encoding="utf-8",
                           errors="replace", check=False)
        return short(p.stdout, 26) if p.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""

def model_name():
    from . import config
    return short(getattr(config, "MODEL", None) or "default", 46)

# STEP 2 — Terminal blocks se 3D lettering. Shadow neeche aur right mein hai.
ICE = "#a9c9f5"
FACE = ("#e1f9ff","#d6f1ff","#caeaff","#bcdfff","#abceff","#99bafa")
MARK = ("#62e5de","#62dbec","#66c9ef","#86acff","#a19cff","#b69aff")
ART = (
    ("  ████╗  "," ██╔═██╗ ","██╔╝  ██╗","╚██╗ ██╔╝","███║ ███╗","╚══╝ ╚══╝"),
    (" ██████╗","██╔═══██╗","██║   ██║","██║   ██║","╚██████╔╝"," ╚═════╝",""),
    ("███╗   ███╗","████╗ ████║","██╔████╔██║","██║╚██╔╝██║","██║ ╚═╝ ██║","╚═╝     ╚═╝",""),
    ("███████╗","██╔════╝","█████╗  ","██╔══╝  ","███████╗","╚══════╝",""),
    (" ██████╗","██╔════╝","██║ ███╗","██║  ██║","╚█████╔╝"," ╚════╝",""),
    (" █████╗ ","██╔══██╗","███████║","██╔══██║","██║  ██║","╚═╝  ╚═╝",""),
)
# Har akshar ki fixed width se alignment resize ke baad bhi same rehta hai.
def logo():
    # Full-size wordmark

    for y in range(6):
        row=Text()
        for i, glyph in enumerate(ART):
            if i:
                row.append("  " if i==1 else " ")
            for ch in glyph[y].ljust(max(map(len,glyph))):
                color=(MARK if i==0 else FACE)[y]
                row.append(ch, color if ch=="█" else "#7996bf")
        yield row

# ============================================================
def small_logo():
    # 80-column window ke liye half-block pixels.
    glyphs=("0e 1b 11 11 11 0a 1b","0e 11 11 11 11 11 0e",
            "11 1b 15 15 11 11 11","1f 10 10 1e 10 10 1f",
            "0f 10 10 17 11 11 0e","0e 11 11 1f 11 11 11")
    yield Text(" ")
    for y in range(4):
        line=Text()
        for j,mask in enumerate(glyphs):
            bits=[int(x,16) for x in mask.split()]+[0]
            a,b=bits[2*y:2*y+2]
            part="".join(" ▀▄█"[((a>>k)&1)+2*((b>>k)&1)] for k in range(4,-1,-1))
            line.append(part+("   " if j==0 else " "),(FACE if j else MARK)[round(y*5/3)])
        yield line
    yield Text(" ")

# STEP 3 — Spinner ke saath actual elapsed time
# ============================================================
class Clock:
    def __init__(self, label, spinner, style):
        self.started = time.monotonic()
        self.animation = Spinner(spinner, style=style)
        self.label = label if isinstance(label, Text) else Text(clean(label), PRIMARY)

    def __rich__(self):
        return Text.assemble(self.animation.render(time.monotonic()), " ", self.label,
                             ("  " + duration(time.monotonic()-self.started), MUTED))

class OmegaConsole(Console):
    # Agent aur explorer ke existing 'with ui.console.status(...)' calls bhi cover honge.
    def status(self, status, *, spinner="dots", spinner_style=PRIMARY, speed=1,
               refresh_per_second=10):
        return Live(Clock(status, spinner, spinner_style), console=self,
                    transient=True, refresh_per_second=refresh_per_second)

class UI:
    def __init__(self):
        self.console = OmegaConsole(highlight=False)
        self.total_input = self.total_output = self.total_tokens = self.total_calls = 0
        self.started = time.monotonic()
        self.last_prompt = None
        self.model = ""
        self.git = ""
        self.editor = None
        self.verbose = False
        self.records = deque(maxlen=10)
        self.used = 0
        self.failures = 0
        self._plan = None

    # ========================================================
    # STEP 4 — Wide aur narrow window ke liye alag startup layouts
    # ========================================================
    def banner(self):
        c = self.console
        self.git, self.model = branch(), model_name()
        try:
            release = "v" + version("omega")
        except PackageNotFoundError:
            release = "dev"
        status=clean(sandbox.name())
        self.project=clean(Path.cwd().name or str(Path.cwd()))
        project=self.project+(" · "+self.git if self.git else "")
        from .tools import TOOLS
        info=[("Model",self.model,PRIMARY),("Project",project,""),
              ("Sandbox",status,USER if status.lower()=="docker available" else TOOL),
              ("Tools",f"{len(TOOLS)} available","")]
        art=list(logo())
        if c.width < art[0].cell_len+41 and c.width>=79:
            art=list(small_logo())
        minimum=max(line.cell_len for line in art)+4
        wide=c.width>=minimum+37 and c.height>=16 and not c.legacy_windows
        def brand(width):
            caption=Text("AI coding agent   /   "+release,ICE)
            return Panel(Align.center(Group(*art,caption)),box=box.SQUARE,
                         width=width,border_style=ICE,padding=(0,1))
        def workspace(width):
            rows=[Text.assemble((f"{key:<10}",ICE),(short(value,width-14),style))
                  for key,value,style in info]
            rows.extend([Text(" "),Rule(style=DIM),Text("/sessions  /ui  /help  /exit",ICE)])
            return Panel(Group(*rows),box=box.SQUARE,title=Text("Workspace","bold "+PRIMARY),
                         title_align="left",border_style=ICE,width=width,padding=(0,1))
        if wide:
            left=max(minimum,int(c.width*0.63))
            left=min(left,c.width-37)
            grid=Table.grid(padding=0)
            grid.add_column(width=left)
            grid.add_column(width=1)
            grid.add_column(width=c.width-left-1)
            grid.add_row(brand(left)," ",workspace(c.width-left-1))
            c.print(grid)
        else:
            # Chhote VS Code pane mein logo ko wrap ya cut mat karo.
            if c.width>=minimum and c.height>=17 and not c.legacy_windows:
                c.print(brand(c.width))
                heading="Workspace"
            else:
                heading="Ω OMEGA  "+release
            compact=Group(Text(short(self.model+"  ·  "+project,c.width-4),PRIMARY),
                          Text(short(status+"  ·  /help  /exit",c.width-4),ICE))
            self.frame(compact,heading,ICE)

    # STEP 5 — Left mein branch aur folder. Right mein run ke live counters.
    def footer(self,width):
        space=max(0,width-4)
        right=f"{self.total_tokens:,} tokens  ·  {duration(time.monotonic()-self.started)}"
        if cell_len(right)>space:
            return short(right,space) if space else ""
        left="  ·  ".join(filter(None,(self.git,getattr(self,"project",""))))
        room=space-cell_len(right)
        left=short(left,room-2) if room>3 else ""
        return left+" "*(room-cell_len(left))+right

    def frame(self,body,title,color=DIM):
        self.console.print(Panel(body,box=box.SQUARE,title=Text(title,"bold "+(PRIMARY if title=="Omega" else color)),
                                title_align="left",border_style=color,padding=(0,1)))

    def user(self,value):
        self.frame(Text.assemble(("❯ ","bold "+PRIMARY),clean(value)),"You",AGENT)

    def ask(self):
        while True:
            try:
                self.git = branch()
                self.console.print()
                if sys.stdin.isatty() and sys.stdout.isatty() and os.getenv("TERM") != "dumb":
                    if self.editor is None:
                        self.editor = Editor(self.footer, self.details)
                    value = self.editor.read().strip()
                else:
                    value = input("Omega > ").strip()
            except (KeyboardInterrupt, EOFError):
                return "/exit"
            if value == "/details":
                self.details()
            elif value == "/verbose":
                self.verbose = not self.verbose
                self.console.print("Tool previews "+("on" if self.verbose else "off"),style=PRIMARY)
            elif value == "/ui":
                self.console.print(Text("Tab complete   ↑ ↓ history   Esc Enter newline   Ctrl+O details\n"
                                        "/details recent tools   /verbose toggle previews   /help agent commands",PRIMARY))
            else:
                if value.split(" ",1)[0] in {"/new","/sessions","/rewind"}:
                    self.records.clear()
                    self._plan = self.last_prompt = None
                if value and not value.startswith("/"):
                    self.user(value)
                return value

    # ========================================================
    # STEP 6 — Planning progress. Same list baar baar print nahi hogi.
    # ========================================================
    def todos(self):
        plan = tuple((t.get("status"),clean(t.get("content",""))) for t in TODOS)
        if not plan or plan == self._plan:
            return
        done = sum(s in {"done","completed"} for s,_ in plan)
        n = len(plan)
        blocks = int(12*done/n)
        color = USER if done==n else PRIMARY
        rows = [Text.assemble(("━"*blocks,color),
                                         ("━"*(12-blocks),DIM),(f"  {done}/{n}",color))]
        for i,(s,label) in enumerate(plan):
            if self._plan and i<len(self._plan) and self._plan[i]==plan[i] and s!="in_progress":
                continue
            mark,style = {"done":("✓",USER),"completed":("✓",USER),
                          "in_progress":("▶",PRIMARY)}.get(s,("○",MUTED))
            rows.append(Text(f"{mark}  {label}",style))
        self.frame(Group(*rows),"Tasks",color)
        self._plan = plan

    # ========================================================
    # STEP 7 — Approval mein kabhi command truncate mat karo.
    # ========================================================
    def approve(self, reason: str) -> bool:
        self.console.print(Panel(Text(clean(reason)),box=box.SQUARE,title="Review action",title_align="left",
                                 border_style=TOOL,padding=(0,1)))
        try:
            return Confirm.ask("[bold]Allow once?[/]",default=False,console=self.console)
        except (KeyboardInterrupt,EOFError):
            return False

    def diff(self, lines):
        # Actual unified diff tools.py se milta hai. Sirf presentation badalti hai.
        for raw in lines:
            line = clean(raw.rstrip("\r\n"))
            color = {"-":ERROR,"+":USER,"@":PRIMARY}.get(line[:1],MUTED)
            self.console.print(Text(line,color))

    def agent(self, text):
        if text:
            self.frame(Markdown(clean(text),code_theme="monokai"),"Omega",ICE)

    # ========================================================
    # STEP 8 — Compact tools. Raw output sirf maangne par dikhao.
    # ========================================================
    def tool(self, name, args, result):
        args = args if isinstance(args,dict) else {}
        out = str(result)
        action = {"read_file":"Read","write_file":"Create","str_replace":"Edit",
                  "task":"Explore","read_skill":"Skill","bash":"Run",
                  "write_todos":"Plan","read_output":"Output"}.get(name, clean(name))
        target = next((args[k] for k in ("path","command","description","name") if k in args),"")
        failed = out.lower().lstrip().startswith(("error","denied","blocked","permission denied",
                 "command execution cancelled","edit declined","exploration incomplete","cancelled",
                 "tool error","unknown tool","permission declined","action denied","failed","use ego-browser"))
        self.used += 1
        self.failures += int(failed)
        payload = json.dumps(args,ensure_ascii=False,default=str,indent=2)
        self.records.append((action,clean(payload[:3000]),clean(out[:4000]),len(payload)>3000 or len(out)>4000))
        extra = ""
        if name=="str_replace" and not failed and "old_str" in args and "new_str" in args:
            delta = list(difflib.unified_diff(str(args["old_str"]).splitlines(),str(args["new_str"]).splitlines(), n=0))[2:]
            extra = f"  +{sum(x.startswith('+') for x in delta)} −{sum(x.startswith('-') for x in delta)}"
        if name=="write_todos" and not failed:
            self.todos()
        else:
            label = short(target, max(10,self.console.width-25-len(extra)))
            color = ERROR if failed else AGENT if name=="task" else MUTED
            row = Text.assemble(("×  " if failed else "✓  ", ERROR if failed else USER),label,(extra,USER))
            if failed:
                row.append("\n"+short(out,320),ERROR)
            if failed or name=="task":
                self.frame(row,action,color)
            else:
                # Normal tool ke liye ek line kaafi hai.
                self.console.print(Text.assemble(("  │ ✓  ",USER),(action+"   ",PRIMARY),label,(extra,USER)))
                if name=="bash" and out.strip() and not self.verbose:
                    self.console.print(Text("  │    "+short(out,max(8,self.console.width-8)),MUTED))
        if self.verbose:
            self.details(1)

    def details(self, count=10):
        if not self.records:
            self.console.print("No tool calls yet.",style=MUTED)
        for action,args,out,cut in list(self.records)[-count:]:
            self.console.print(Panel(Text.assemble(("Arguments\n",PRIMARY),args,
                               ("\nOutput\n",PRIMARY),out,("\n… preview limited" if cut else "",TOOL)),
                               box=box.SQUARE,title=Text(action),title_align="left",border_style=DIM))

    # ========================================================
    # STEP 9 — Spinner aur token accounting
    # ========================================================
    @contextmanager
    def working(self):
        with self.console.status("Thinking"):
            yield

    def usage(self, stats):
        if not stats:
            return
        a,b = stats.get("prompt_tokens") or 0,stats.get("completion_tokens") or 0
        self.total_input += a
        self.total_output += b
        self.total_tokens += stats.get("total_tokens") or a+b
        self.total_calls += 1
        self.last_prompt = a
        if self.verbose:
            self.console.print(Text(f"  Input {a:,}  ·  Output {b:,}",MUTED))

    def compacted(self,before,after):
        ratio = (before-after)/before if before else 0
        self.last_prompt = None
        self.console.print(Text(f"  Context  {before:,} → {after:,} tokens  ·  {ratio:.1%} reduction",PRIMARY))

    # ========================================================
    # STEP 10 — Process ke totals. Resume purane tokens add nahi karta.
    # ========================================================
    def summary(self):
        grid = Table.grid(padding=(0,2))
        grid.add_column(style=MUTED)
        grid.add_column()
        grid.add_row("Time",duration(time.monotonic()-self.started))
        grid.add_row("Model",f"{self.total_calls:,} calls  ·  {self.total_tokens:,} tokens")
        grid.add_row("Tokens",f"{self.total_input:,} in  ·  {self.total_output:,} out")
        grid.add_row("Tool reports",f"{self.used} seen  ·  {self.failures} flagged")
        self.frame(grid,"Ω  Run summary",PRIMARY)

ui = UI()
