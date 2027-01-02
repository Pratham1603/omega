import json
import tempfile

from pathlib import Path

from . import config


# ============================================================
# STEP 1 — TEMPORARY FILE MANAGEMENT
# ============================================================

# Large tool outputs ko temporarily store karne ke liye
# dedicated temporary directory create karenge.

# Directory automatically system temp folder mein banegi.

TEMP_DIR = tempfile.TemporaryDirectory(
    prefix="omega_"
)

TEMP_PATH = Path(TEMP_DIR.name)


# Current turn mein generate hui temporary files
# track karne ke liye list maintain karenge.

TEMP_FILES = []


# Summary message identify karne ke liye marker.

SUMMARY = "<summary>"


# ============================================================
# STEP 2 — TOKEN ESTIMATION
# ============================================================

def estimate(messages: list) -> int:

    # Complete conversation ko JSON string mein
    # convert karenge.

    # Isme user messages, assistant responses,
    # tool calls aur tool outputs include honge.

    text = json.dumps(
        messages,
        ensure_ascii=False,
        default=str
    )

    # Rough estimation:
    # Approximately 4 characters = 1 token.

    # Ye exact token count nahi hai.

    return (len(text) + 3) // 4


# ============================================================
# STEP 3 — STORE LARGE TOOL OUTPUT
# ============================================================

def spill(text: str) -> Path:

    # Unique temporary file create karo.
    # Har large output ke liye separate file banegi.

    with tempfile.NamedTemporaryFile(

        mode="w",

        encoding="utf-8",

        suffix=".txt",

        prefix="output_",

        dir=TEMP_PATH,

        delete=False

    ) as file:

        # Complete original output save karo.

        file.write(text)

        # Temporary file ka path obtain karo.

        path = Path(file.name)

    # File cleanup ke liye path track karo.

    TEMP_FILES.append(path)

    return path


# ============================================================
# STEP 4 — LIMIT TOOL OUTPUT
# ============================================================

def cap(text: str) -> str:

    # Tool result ko string mein convert karo.

    text = str(text)

    limit = config.MAX_TOOL_OUTPUT

    # Agar output limit ke andar hai,
    # toh original output return karo.

    if len(text) <= limit:

        return text

    # Large output ko temporary file mein save karo.

    path = spill(text)

    # Starting aur ending portions preserve karo.

    half = limit // 2

    beginning = text[:half]

    ending = text[-half:]

    # Kitne characters remove hue calculate karo.

    omitted = len(text) - (half * 2)

    # LLM ko truncated output aur file reference do.

    return (
        f"{beginning}\n\n"
        f"[Output truncated: {omitted:,} characters omitted]\n"
        f"[Full output reference: {path.name}]\n\n"
        f"{ending}"
    )


# ============================================================
# STEP 5 — READ TEMPORARY OUTPUT
# ============================================================

def read_output(
    name: str,
    offset: int = 0,
    limit: int = 4000
) -> str:

    # Sirf Omega ke current turn ki registered
    # temporary files ko access allow karo.

    path = next(
        (
            file for file in TEMP_FILES
            if file.name == name
        ),
        None
    )

    if path is None:

        return "Error: Temporary output unavailable."

    # Invalid character range reject karo.

    if (
        not isinstance(offset, int)
        or not isinstance(limit, int)
        or offset < 0
        or limit < 1
    ):

        return "Error: Invalid output range."

    # Ek request mein excessive output avoid karo.

    limit = min(limit, config.MAX_TOOL_OUTPUT)

    try:

        # Requested portion retrieve karo.

        text = path.read_text(encoding="utf-8")

        return text[offset:offset + limit]

    except OSError as error:

        return f"Error: {error}"


# ============================================================
# STEP 6 — CLEANUP TEMPORARY FILES
# ============================================================

def sweep():

    # User ka current turn complete hone ke baad
    # temporary files remove karenge.

    for path in TEMP_FILES:

        try:

            path.unlink(missing_ok=True)

        except OSError:

            # Cleanup failure se agent crash nahi hona chahiye.

            continue

    # Tracked file references clear karo.

    TEMP_FILES.clear()


# ============================================================
# STEP 7 — IDENTIFY PROTECTED CONTEXT
# ============================================================

def locked(messages: list) -> int:

    # System prompt ko preserve karna hai.

    protected = 0

    if messages and messages[0].get("role") == "system":

        protected = 1

    # Previous compaction summary ko identify karo.

    if protected < len(messages):

        message = messages[protected]

        content = message.get("content") or ""

        if (
            message.get("role") == "user"
            and isinstance(content, str)
            and content.startswith(SUMMARY)
        ):

            protected += 1

    # Is index se pehle wale messages protected hain.

    return protected


# ============================================================
# STEP 8 — REMOVE OLD TOOL OUTPUTS
# ============================================================

def strip(messages: list) -> list:

    # Original conversation history modify nahi karenge.
    # Shallow copies create karenge.

    cleaned = [
        message.copy()
        for message in messages
    ]

    # System prompt aur previous summary preserve karo.

    start = locked(cleaned)

    # Latest user request identify karo.

    latest_user = next(

        (
            index
            for index in range(len(cleaned) - 1, start - 1, -1)
            if cleaned[index].get("role") == "user"
        ),

        start
    )

    # Sirf previous turns ke large tool results remove karo.
    # Current task ke results intact rahenge.

    for index in range(start, latest_user):

        message = cleaned[index]

        if message.get("role") == "tool":

            content = message.get("content") or ""

            if isinstance(content, str) and len(content) > 1000:

                message["content"] = (
                    "[Previous tool output removed "
                    "to reduce context usage.]"
                )

    # Tool call IDs aur message structure preserve rahenge.

    return cleaned