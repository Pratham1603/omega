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