"""Omega Stage 8 — local JSONL sessions."""
import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

# STEP 1 — Har chat ka alag log. Repo ke bahar rakhne se Git mein nahi jayega.
ROOT = Path.home() / ".omega" / "sessions"
PROJECT = str(Path.cwd().resolve())


def replay(path):
    # STEP 2 — Har line ek turn ya rewind event hai. Purani lines delete nahi hoti.
    turns = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            if event["project"] != PROJECT:
                raise ValueError("Different project")
            if "keep" in event:
                del turns[event["keep"]:]
            else:
                turns.append(event["turn"])
    return turns


def available():
    # Sirf current project ki chats dikhao. Latest file pehle aayegi.
    rows = []
    for path in ROOT.glob("*.jsonl"):
        try:
            with path.open(encoding="utf-8") as stream:
                first = json.loads(stream.readline())
            if first["project"] == PROJECT:
                title = first["turn"][0]["content"]
                rows.append((path.stat().st_mtime_ns, path, title))
        except (ValueError, KeyError, IndexError, TypeError, OSError):
            continue
    return sorted(rows, reverse=True)


class Session:
    def __init__(self, path=None):
        name = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8]
        self.path = path or ROOT / (name + ".jsonl")
        self.turns = replay(path) if path else []

    def append(self, event):
        # STEP 3 — UTF-8 mein sirf naya event append karo.
        ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
        line = json.dumps({"project": PROJECT, **event}, ensure_ascii=False)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")
            stream.flush()
            os.fsync(stream.fileno())

    def save(self, turn):
        self.append({"turn": turn})
        self.turns.append(turn)

    def rewind(self, keep):
        # Tool call aur result ko saath rakhne ke liye poore turns rewind karo.
        if not 0 <= keep < len(self.turns):
            raise ValueError("Pick an earlier point.")
        self.append({"keep": keep})
        del self.turns[keep:]

    def history(self):
        return [message for turn in self.turns for message in turn]
