import json
import subprocess

from openai import OpenAI
from . import config


# ============================================================
# STEP 1: INITIALIZE LLM CLIENT
# ============================================================

# OpenAI SDK use kar rahe hain lekin actual model Gemini hai.
# BASE_URL decide karta hai ki API request kis server par jayegi.

client = OpenAI(
    base_url=config.BASE_URL,
    api_key=config.API_KEY,
)


# ============================================================
# STEP 2: SYSTEM PROMPT
# ============================================================

# System prompt agent ki identity, behaviour aur
# responsibilities define karta hai.

# Ab hum LLM ko bata rahe hain ki files aur directories
# inspect karne ke liye Bash tool available hai.

SYSTEM_PROMPT = """
You are Omega, an AI coding agent.
Your job is to help users write, understand and debug code.

You are running on Windows using Git Bash.
Use the bash tool to inspect files and directories.
Use python instead of python3.
Prefer read-only commands for inspection.
"""


# ============================================================
# STEP 3: BASH TOOL SCHEMA
# ============================================================

# Tool schema ek JSON-compatible Python dictionary hai.
# Ye LLM ko batata hai:
# 1. Tool ka naam kya hai?
# 2. Tool kya karta hai?
# 3. Tool ko kaunse arguments chahiye?

# Ye actual command execute nahi karta.
# Ye sirf tool ka description hai.

BASH_TOOL = {

    # Tool ka type function hai
    "type": "function",

    "function": {

        # LLM isi naam se tool ko invoke karega
        "name": "bash",

        # LLM description padhkar decide karta hai
        # ki ye tool kab use karna hai
        "description": "Run a Bash command and return its output.",

        # Function ke input parameters define karna
        "parameters": {

            # Arguments ek JSON object honge
            "type": "object",

            "properties": {

                # Function ek command argument accept karega
                "command": {

                    # Command string format mein honi chahiye
                    "type": "string",

                    "description": "The Bash command to execute"
                }
            },

            # Command argument compulsory hai
            "required": ["command"]
        }
    }
}


# ============================================================
# STEP 4: ACTUAL BASH TOOL IMPLEMENTATION
# ============================================================

# Ye actual Python function hai jo operating system
# par Bash command execute karega.

def bash(command: str) -> str:

    # Windows mein Git Bash executable ka default path
    bash_path = r"C:\Program Files\Git\bin\bash.exe"

    # LLM ne kaunsi command generate ki hai woh dikhao
    print("\nRequested Command:", repr(command))

    # Command execute karne se pehle user approval lena
    # Kyunki command directly local machine par chalegi
    approval = input("Execute command? (y/n): ")

    if approval.strip().lower() != "y":
        return "Command execution cancelled."

    try:

        # subprocess Python ki built-in library hai.
        # Ye Python program ke andar se external process
        # create aur execute karne mein help karti hai.

        result = subprocess.run(

            # Bash executable ko start karo
            # -c ka matlab given command execute karo
            [bash_path, "-c", command],

            # stdout aur stderr ko capture karo
            # taaki hum unhe Python mein access kar sakein
            capture_output=True,

            # Output bytes ki jagah string mein milega
            text=True,

            # Command ke liye maximum 10 seconds wait karo
            timeout=10
        )

        # Return code 0 generally successful execution hai
        # Non-zero return code failure indicate karta hai
        if result.returncode != 0:
            return f"Error: {result.stderr.strip()}"

        # stdout mein successful command ka output milta hai
        return result.stdout.strip()

    except subprocess.TimeoutExpired:

        # Agar command timeout ho gayi
        return "Error: Command execution timed out."

    except FileNotFoundError:

        # Agar Git Bash installed nahi hai
        # ya executable path incorrect hai
        return "Error: Git Bash executable not found."


# ============================================================
# STEP 5: LLM CALLING FUNCTION
# ============================================================

# Ye reusable function Gemini API ko call karega.
# Future mein agentic loop bhi isi function ko use karega.

def call_llm(messages):

    # Chat completion API request bhejna
    response = client.chat.completions.create(

        # Configuration se model ka naam lena
        model=config.MODEL,

        # System prompt aur conversation history bhejna
        messages=messages,

        # Available tools ki list LLM ko bhejna
        # LLM khud decide karega tool use karna hai ya nahi
        tools=[BASH_TOOL]
    )

    # API response se first generated message extract karna
    # Is message mein text ya tool calls ho sakte hain
    message = response.choices[0].message

    # Token consumption track karna
    usage = {

        # Input tokens
        "prompt_tokens": response.usage.prompt_tokens,

        # Generated output tokens
        "completion_tokens": response.usage.completion_tokens,

        # Total tokens consumed
        "total_tokens": response.usage.total_tokens
    }

    # Pura message object aur token usage return karna
    return message, usage


# ============================================================
# STEP 6: PROGRAM ENTRY POINT
# ============================================================

# Ye block tabhi execute hoga jab hum is module
# ko directly run karenge.

if __name__ == "__main__":

    # Terminal se user input lena
    user_input = input("Enter your prompt> ")

    # LLM ko system instructions aur user query bhejna
    message, usage = call_llm([

        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },

        {
            "role": "user",
            "content": user_input
        }

    ])


    # ========================================================
    # STEP 7: HANDLE NORMAL TEXT RESPONSE
    # ========================================================

    # Agar LLM ne normal text generate kiya hai
    # toh use terminal mein display karo

    if message.content:

        print("\nOmega:", message.content)


    # ========================================================
    # STEP 8: HANDLE TOOL CALLS
    # ========================================================

    # Agar LLM ko tool ki zarurat hai toh woh
    # structured tool call generate karega

    if message.tool_calls:

        # LLM multiple tool calls generate kar sakta hai
        # Abhi hum sirf pehla tool call handle karenge

        tool_call = message.tool_calls[0]

        # Tool ka naam extract karna
        # Example: bash
        tool_name = tool_call.function.name

        # Arguments JSON string format mein aate hain
        # Example: '{"command": "pwd"}'

        # json.loads() JSON string ko Python dictionary
        # mein convert karta hai

        args = json.loads(tool_call.function.arguments)

        # Debugging ke liye tool information display karna
        print("\nTool:", tool_name)
        print("Arguments:", args)


        # ====================================================
        # STEP 9: EXECUTE TOOL
        # ====================================================

        # Check karo ki requested tool available hai ya nahi

        if tool_name == "bash":

            # **args dictionary unpacking karta hai
            #
            # args = {"command": "pwd"}
            #
            # bash(**args)
            # equivalent hai
            # bash(command="pwd")

            result = bash(**args)

            # Actual Bash command ka output display karna
            print("\nTool Output:")
            print(result)

        else:

            print("\nUnknown tool:", tool_name)


    # ========================================================
    # STEP 10: DISPLAY TOKEN USAGE
    # ========================================================

    print("\nToken Usage:", usage)