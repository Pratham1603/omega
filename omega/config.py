import os

from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# STEP 1: GLOBAL CONFIGURATION DIRECTORY
# ============================================================

# User ki home directory mein Omega configuration
# folder locate karna.

OMEGA_HOME = Path.home() / ".omega"


# ============================================================
# STEP 2: LOAD GLOBAL ENVIRONMENT VARIABLES
# ============================================================

ENV_FILE = OMEGA_HOME / ".env"

load_dotenv(ENV_FILE)


# ============================================================
# STEP 3: LLM CONFIGURATION
# ============================================================

API_KEY = os.getenv("GEMINI_API_KEY")

MODEL = os.getenv(
    "MODEL",
    "gemini-3.1-flash-lite"
)

BASE_URL = os.getenv(
    "BASE_URL",
    "https://generativelanguage.googleapis.com/v1beta/openai/"
)


# ============================================================
# STEP 4: MODEL PARAMETERS
# ============================================================

TEMPERATURE = None
REASONING_EFFORT = None


# ============================================================
# STEP 5: VALIDATE CONFIGURATION
# ============================================================

if not API_KEY:
    raise ValueError(
        f"GEMINI_API_KEY not found in {ENV_FILE}"
    )

# ============================================================
# STEP 1 — CONTEXT WINDOW CONFIGURATION
# ============================================================

# Omega ke liye maximum working context budget.
# Ye Gemini ki actual maximum limit se independent hai.
# Smaller budget se token consumption control kar sakte hain.

CONTEXT_WINDOW = int(
    os.getenv("CONTEXT_WINDOW", "32000")
)


# ============================================================
# STEP 2 — AUTOMATIC COMPACTION THRESHOLD
# ============================================================

# Jab context window ka 80% consume ho jayega,
# automatically conversation summarize karenge.

COMPACT_AT = float(
    os.getenv("COMPACT_AT", "0.80")
)


# ============================================================
# STEP 3 — RECENT HISTORY PRESERVATION
# ============================================================

# Compaction ke baad approximately latest 8000 tokens
# original format mein preserve karenge.

# Purane messages summarize honge.

KEEP_RECENT_TOKENS = int(
    os.getenv("KEEP_RECENT_TOKENS", "8000")
)


# ============================================================
# STEP 4 — TOOL OUTPUT LIMIT
# ============================================================

# Agar kisi tool ka output bahut bada hai,
# toh complete output directly LLM ko nahi bhejenge.

# Maximum characters limit define kar rahe hain.

MAX_TOOL_OUTPUT = int(
    os.getenv("MAX_TOOL_OUTPUT", "12000")
)


# ============================================================
# STEP 5 — SUMMARY TOKEN LIMIT
# ============================================================

# Conversation summarize karte waqt maximum
# output token budget define karna.

SUMMARY_TOKENS = int(
    os.getenv("SUMMARY_TOKENS", "2000")
)