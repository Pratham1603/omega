import subprocess

from pathlib import Path

# Skills module se read_skill function import karna
from .skills import read_skill


# ============================================================
# TOOL 1: BASH TOOL SCHEMA
# ============================================================

# Tool schema LLM ko batata hai ki tool kya karta hai
# aur usko kaunse arguments provide karne hain.

BASH_TOOL = {
    "type": "function",

    "function": {

        "name": "bash",

        "description": "Run a Bash command and return its output.",

        "parameters": {

            "type": "object",

            "properties": {

                "command": {
                    "type": "string",
                    "description": "The Bash command to execute"
                }
            },

            "required": ["command"]
        }
    }
}


# ============================================================
# TOOL 1: BASH IMPLEMENTATION
# ============================================================

def bash(command: str) -> str:

    # Windows mein Git Bash executable ka path
    bash_path = r"C:\Program Files\Git\bin\bash.exe"

    # LLM ne kaunsi command generate ki hai woh dikhao
    print("\nRequested Command:", repr(command))

    # Local machine par execution se pehle approval lena
    approval = input("Execute command? (y/n): ")

    if approval.strip().lower() != "y":
        return "Command execution cancelled."

    try:

        # Python se external Bash process create karna
        result = subprocess.run(

            # -c ka matlab given command execute karo
            [bash_path, "-c", command],

            # Standard output aur errors capture karna
            capture_output=True,

            # Output string format mein lena
            text=True,

            encoding="utf-8",
            errors="replace",

            # Maximum execution time 120 seconds
            timeout=120
        )

        # Non-zero return code failure indicate karta hai
        if result.returncode != 0:
            return f"Error: {(result.stderr or '').strip()}"

        # Successful command ka output return karna
        return (result.stdout or "").strip()

    except subprocess.TimeoutExpired:

        return "Error: Command execution timed out."

    except FileNotFoundError:

        return "Error: Git Bash executable not found."


# ============================================================
# TOOL 2: READ FILE SCHEMA
# ============================================================

# LLM ko batana ki file content directly read
# karne ke liye dedicated tool available hai.

READ_FILE_TOOL = {

    "type": "function",

    "function": {

        "name": "read_file",

        "description": "Read the contents of a text file.",

        "parameters": {

            "type": "object",

            "properties": {

                "path": {

                    "type": "string",

                    "description": (
                        "Relative path of the file to read. "
                        "Example: omega/llm.py"
                    )
                }
            },

            "required": ["path"]
        }
    }
}


# ============================================================
# TOOL 2: READ FILE IMPLEMENTATION
# ============================================================

def read_file(path: str) -> str:

    try:

        # Current working directory ko project root maanna
        project_root = Path.cwd().resolve()

        # Relative path ko absolute path mein convert karna
        file_path = (project_root / path).resolve()

        # Project directory ke bahar ki files restrict karna
        if not file_path.is_relative_to(project_root):

            return "Error: File is outside the project directory."

        # Sensitive environment files restrict karna
        if file_path.name.lower().startswith(".env"):

            return "Error: Environment files are restricted."

        # Check karo file exist karti hai ya nahi
        if not file_path.exists():

            return f"Error: File not found: {path}"

        # Check karo given path file hai ya directory
        if not file_path.is_file():

            return f"Error: Not a file: {path}"

        # File ka content UTF-8 encoding mein read karna
        content = file_path.read_text(encoding="utf-8")

        # Actual file content return karna
        return content

    except PermissionError:

        return "Error: Permission denied."

    except UnicodeDecodeError:

        return "Error: Cannot read this file as UTF-8 text."

    except (OSError, ValueError, RuntimeError) as error:

        return f"Error: {error}"


# ============================================================
# TOOL 3: READ SKILL SCHEMA
# ============================================================

# Ye tool LLM ko available skill ki complete instructions
# retrieve karne ki capability provide karta hai.

# Actual read_skill() function skills.py mein defined hai.

READ_SKILL_TOOL = {

    "type": "function",

    "function": {

        # Tool ka unique name
        "name": "read_skill",

        # LLM description padhkar decide karega
        # ki ye tool kab invoke karna hai
        "description": (
            "Read the complete instructions of an "
            "available skill by its name."
        ),

        "parameters": {

            "type": "object",

            "properties": {

                # Skill ka naam input mein lenge
                "name": {

                    "type": "string",

                    "description": (
                        "Name of the skill to read. "
                        "Example: code-review"
                    )
                }
            },

            # Skill name compulsory hai
            "required": ["name"]
        }
    }
}


# ============================================================
# STEP 4: DYNAMIC TOOL REGISTRY
# ============================================================

# Tool names ko actual Python functions ke saath map karna.

# Hum functions ke references store kar rahe hain.
# Functions abhi execute nahi honge.

# Example:
# TOOLS["bash"](**args)
# TOOLS["read_file"](**args)
# TOOLS["read_skill"](**args)

TOOLS = {
    "bash": bash,
    "read_file": read_file,
    "read_skill": read_skill,
}


# ============================================================
# STEP 5: TOOL SCHEMAS REGISTRY
# ============================================================

# Ye list har LLM API request ke saath Gemini ko bhejenge.

# Gemini ko functions ki descriptions aur parameters milenge.
# Actual Python implementations local machine par rahengi.

TOOL_SCHEMAS = [
    BASH_TOOL,
    READ_FILE_TOOL,
    READ_SKILL_TOOL,
]