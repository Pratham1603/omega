import subprocess
from pathlib import Path


# ============================================================
# TOOL 1: BASH TOOL SCHEMA
# ============================================================

# Schema LLM ko batata hai ki tool kya karta hai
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

    # LLM ki generated command display karna
    print("\nRequested Command:", repr(command))

    # Actual execution se pehle user approval lena
    approval = input("Execute command? (y/n): ")

    if approval.strip().lower() != "y":
        return "Command execution cancelled."

    try:

        # External Bash process create aur execute karna
        result = subprocess.run(
            [bash_path, "-c", command],

            # Standard output aur errors capture karna
            capture_output=True,

            # Output string format mein lena
            text=True,

            # Maximum execution time
            timeout=10
        )

        # Agar command fail hui toh error return karo
        if result.returncode != 0:
            return f"Error: {result.stderr.strip()}"

        # Successful execution ka output return karo
        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        return "Error: Command execution timed out."

    except FileNotFoundError:
        return "Error: Git Bash executable not found."


# ============================================================
# TOOL 2: READ FILE SCHEMA
# ============================================================

# Ye schema LLM ko batata hai ki ek dedicated
# file reading tool bhi available hai.

READ_FILE_TOOL = {
    "type": "function",

    "function": {

        # Tool ka unique name
        "name": "read_file",

        # LLM description ke basis par tool select karega
        "description": "Read the contents of a text file.",

        "parameters": {
            "type": "object",

            "properties": {

                # File ka path input mein lenge
                "path": {
                    "type": "string",

                    "description": (
                        "Relative path of the file to read. "
                        "Example: omega/llm.py"
                    )
                }
            },

            # File path dena compulsory hai
            "required": ["path"]
        }
    }
}


# ============================================================
# TOOL 2: READ FILE IMPLEMENTATION
# ============================================================

def read_file(path: str) -> str:

    try:

        # Current project directory ka absolute path lena
        project_root = Path.cwd().resolve()

        # String path ko Python Path object mein convert karna
        # resolve() absolute path aur symbolic links resolve karta hai
        file_path = (project_root / path).resolve()

        # Project ke bahar ki files read karne se rokna
        if not file_path.is_relative_to(project_root):
            return "Error: File is outside the project directory."

        # Sensitive environment files ko directly read mat karo
        if file_path.name.lower().startswith(".env"):
            return "Error: Environment files are restricted."

        # Check karo file exist karti hai ya nahi
        if not file_path.exists():
            return f"Error: File not found: {path}"

        # Check karo ki given path file hai ya directory
        if not file_path.is_file():
            return f"Error: Not a file: {path}"

        # File ko UTF-8 encoding mein read karna
        content = file_path.read_text(encoding="utf-8")

        # File ka content string format mein return karna
        return content

    except PermissionError:
        return "Error: Permission denied."

    except UnicodeDecodeError:
        return "Error: Cannot read this file as UTF-8 text."

    except (OSError, ValueError, RuntimeError) as error:
        return f"Error: {error}"


# ============================================================
# STEP 3: TOOL REGISTRY
# ============================================================

# Dictionary mein tool names ko actual Python functions
# ke saath map kar rahe hain.

# Dhyan do: bash likha hai, bash() nahi.
# Hum function ka reference store kar rahe hain,
# abhi function execute nahi kar rahe.

TOOLS = {
    "bash": bash,
    "read_file": read_file,
}


# ============================================================
# STEP 4: TOOL SCHEMAS REGISTRY
# ============================================================

# Ye list Gemini API ko bheji jayegi.
# LLM ko actual Python functions nahi milte,
# sirf unke schemas milte hain.

TOOL_SCHEMAS = [
    BASH_TOOL,
    READ_FILE_TOOL,
]