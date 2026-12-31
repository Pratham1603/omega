import json

from openai import OpenAI

from . import config

# tools.py se actual functions ki registry
# aur tool descriptions import kar rahe hain
from .tools import TOOLS, TOOL_SCHEMAS


# ============================================================
# STEP 1: INITIALIZE LLM CLIENT
# ============================================================

client = OpenAI(
    base_url=config.BASE_URL,
    api_key=config.API_KEY,
)


# ============================================================
# STEP 2: SYSTEM PROMPT
# ============================================================

# LLM ko instructions de rahe hain ki kaunsa
# tool kis situation mein use karna hai.

SYSTEM_PROMPT = """
You are Omega, an AI coding agent.
Your job is to help users write, understand and debug code.

You are running on Windows using Git Bash.

Use the bash tool to inspect directories and run commands.
Use the read_file tool to read the contents of files.

Prefer read_file over shell commands when reading files.
Use python instead of python3.
Prefer read-only commands for inspection.
Never access secrets or environment files.
"""


# ============================================================
# STEP 3: CALL LLM
# ============================================================

def call_llm(messages):

    # Gemini API ko messages aur available
    # tools ki information bhejna

    response = client.chat.completions.create(

        model=config.MODEL,

        messages=messages,

        # Ab manually ek tool pass nahi karna padega.
        # Registry mein jitne schemas hain sab pass honge.

        tools=TOOL_SCHEMAS
    )

    # First generated message extract karna
    message = response.choices[0].message

    # Token consumption track karna
    usage = {
        "prompt_tokens": response.usage.prompt_tokens,
        "completion_tokens": response.usage.completion_tokens,
        "total_tokens": response.usage.total_tokens,
    }

    return message, usage


# ============================================================
# STEP 4: PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    # Terminal se user input lena
    user_input = input("Enter your prompt> ")

    # System instructions aur user query bhejna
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
    # STEP 5: HANDLE TEXT RESPONSE
    # ========================================================

    if message.content:
        print("\nOmega:", message.content)


    # ========================================================
    # STEP 6: HANDLE TOOL CALLS
    # ========================================================

    if message.tool_calls:

        # Abhi sirf first tool call execute karenge
        tool_call = message.tool_calls[0]

        # LLM ne kaunsa tool select kiya hai
        tool_name = tool_call.function.name

        # JSON string ko Python dictionary mein convert karna
        args = json.loads(tool_call.function.arguments)

        print("\nTool:", tool_name)
        print("Arguments:", args)


        # ====================================================
        # STEP 7: DYNAMIC TOOL EXECUTION
        # ====================================================

        # Check karo requested tool registry mein hai ya nahi
        if tool_name in TOOLS:

            # Registry se correct Python function retrieve karo
            # Aur arguments unpack karke execute karo

            result = TOOLS[tool_name](**args)

            # Tool ka actual output display karna
            print("\nTool Output:")
            print(result)

        else:

            print("\nUnknown tool:", tool_name)


    # ========================================================
    # STEP 8: TOKEN USAGE
    # ========================================================

    print("\nToken Usage:", usage)