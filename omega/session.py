import json
import os

from datetime import datetime
from pathlib import Path
from uuid import uuid4


# ============================================================
# STEP 1 — SESSION STORAGE LOCATION
# ============================================================

# User ki conversations project directory ke bahar
# store karenge taaki accidentally GitHub par push na ho.

ROOT = Path.home() / ".omega" / "sessions"

# Current project identify karna.

PROJECT = str(Path.cwd().resolve())


# ============================================================
# STEP 2 — REPLAY SAVED SESSION
# ============================================================

def replay(path: Path) -> tuple:

    # Original conversation turns.

    turns = []

    # Latest compacted conversation.

    compacted = None

    # Compaction ke time kitne turns complete hue the.

    compacted_at = 0

    with path.open(encoding="utf-8") as stream:

        for line in stream:

            event = json.loads(line)

            # Different project ki session load mat karo.

            if event["project"] != PROJECT:

                raise ValueError("Different project.")

            # -----------------------------------------------
            # EVENT 1 — CONVERSATION REWIND
            # -----------------------------------------------

            if "keep" in event:

                keep = event["keep"]

                del turns[keep:]

                # Agar rewind previous compaction ke
                # pehle tak hua hai toh summary invalidate karo.

                if keep < compacted_at:

                    compacted = None
                    compacted_at = 0

            # -----------------------------------------------
            # EVENT 2 — COMPACTED CONVERSATION
            # -----------------------------------------------

            elif "compacted" in event:

                compacted = event["compacted"]

                compacted_at = len(turns)

            # -----------------------------------------------
            # EVENT 3 — NORMAL CONVERSATION
            # -----------------------------------------------

            elif "turn" in event:

                turns.append(event["turn"])

    return turns, compacted, compacted_at


# ============================================================
# STEP 3 — FIND AVAILABLE SESSIONS
# ============================================================

def available():

    rows = []

    # Current project ki saved JSONL files find karo.

    for path in ROOT.glob("*.jsonl"):

        try:

            with path.open(encoding="utf-8") as stream:

                first = json.loads(stream.readline())

            # Sirf current project ki conversations dikhao.

            if first["project"] == PROJECT:

                title = first["turn"][0]["content"]

                rows.append(
                    (
                        path.stat().st_mtime_ns,
                        path,
                        title
                    )
                )

        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            OSError
        ):

            continue

    # Latest session sabse pehle display karo.

    return sorted(rows, reverse=True)


# ============================================================
# STEP 4 — SESSION CLASS
# ============================================================

class Session:

    def __init__(self, path=None):

        # Har session ka unique filename generate karo.

        name = (
            datetime.now().strftime("%Y%m%d-%H%M%S-")
            + uuid4().hex[:8]
        )

        self.path = path or ROOT / (name + ".jsonl")

        if path:

            # Existing conversation restore karo.

            (
                self.turns,
                self.compacted,
                self.compacted_at
            ) = replay(path)

        else:

            # Fresh session initialize karo.

            self.turns = []

            self.compacted = None

            self.compacted_at = 0


    # ========================================================
    # STEP 5 — APPEND SESSION EVENT
    # ========================================================

    def append(self, event):

        # Storage directory automatically create karo.

        ROOT.mkdir(
            mode=0o700,
            parents=True,
            exist_ok=True
        )

        # Event ko JSON format mein convert karo.

        line = json.dumps(
            {
                "project": PROJECT,
                **event
            },
            ensure_ascii=False
        )

        # JSONL file mein new event append karo.

        with self.path.open(
            "a",
            encoding="utf-8"
        ) as stream:

            stream.write(line + "\n")

            stream.flush()

            # Data disk par persist karna.

            os.fsync(stream.fileno())


    # ========================================================
    # STEP 6 — SAVE NORMAL CONVERSATION
    # ========================================================

    def save(self, turn):

        self.append({
            "turn": turn
        })

        self.turns.append(turn)


    # ========================================================
    # STEP 7 — SAVE COMPACTED CONVERSATION
    # ========================================================

    def save_compaction(self, messages):

        # Compaction sirf completed conversation par
        # apply karenge.

        if not self.turns:

            return

        # System prompt har request mein freshly generate
        # hota hai, isliye usko save nahi karenge.

        if messages and messages[0].get("role") == "system":

            messages = messages[1:]

        # Compacted history disk par save karo.

        self.append({
            "compacted": messages
        })

        # Current session state update karo.

        self.compacted = messages

        self.compacted_at = len(self.turns)


    # ========================================================
    # STEP 8 — REWIND CONVERSATION
    # ========================================================

    def rewind(self, keep):

        # Invalid rewind position prevent karo.

        if not 0 <= keep < len(self.turns):

            raise ValueError(
                "Pick an earlier point."
            )

        # Rewind event persist karo.

        self.append({
            "keep": keep
        })

        del self.turns[keep:]

        # Agar removed messages summary mein included the,
        # toh purani summary reuse nahi karni chahiye.

        if keep < self.compacted_at:

            self.compacted = None

            self.compacted_at = 0


    # ========================================================
    # STEP 9 — BUILD ACTIVE CONVERSATION HISTORY
    # ========================================================

    def history(self):

        # Agar compaction previously ho chuki hai,
        # toh summarized conversation use karo.

        if self.compacted is not None:

            # Compaction ke baad ke new messages retrieve karo.

            new_messages = [

                message

                for turn in self.turns[self.compacted_at:]

                for message in turn
            ]

            # Previous summary + recent preserved messages
            # + newly generated messages.

            return self.compacted + new_messages

        # Agar compaction nahi hui hai,
        # toh complete original conversation return karo.

        return [

            message

            for turn in self.turns

            for message in turn
        ]