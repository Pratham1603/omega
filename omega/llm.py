# OpenAI SDK import kar rahe hain.
# Ye internally HTTP requests aur responses handle karega.
from openai import OpenAI

# Apne package se configuration import kar rahe hain.
from . import config


# STEP 1: LLM Client Initialize Karna

# Client ek object hai jo hume LLM se communicate
# karne ke liye ready-made methods provide karta hai.

# Base URL Gemini ka hai, isliye request Google
# ke server par jayegi.

client = OpenAI(
    base_url=config.BASE_URL,
    api_key=config.API_KEY,
)


# STEP 2: System Prompt

# System prompt LLM ko uski identity, responsibility
# aur behaviour define karke deta hai.

SYSTEM_PROMPT = """
You are Omega, an AI coding agent.
Your job is to help users write, understand,
debug and improve code.
"""


# STEP 3: LLM Calling Function

# Ek reusable function bana rahe hain taaki future mein
# agent loop, tools aur subagents bhi ise use kar sakein.

def call_llm(messages):

    # Gemini API ko request send kar rahe hain.
    # SDK internally JSON conversion, authentication
    # aur HTTP communication handle karta hai.

    response = client.chat.completions.create(

        # Kaunsa model response generate karega
        model=config.MODEL,

        # Conversation ki messages list
        messages=messages,
    )

    # STEP 4: Response Extraction

    # API multiple possible responses return kar sakti hai.
    # choices[0] se hum pehla response select kar rahe hain.

    # message object mein content, role aur future mein
    # tool calls jaisi information ho sakti hai.

    message = response.choices[0].message

    # STEP 5: Token Usage Tracking

    # Input aur output mein kitne tokens consume hue,
    # ye information API response se milti hai.

    usage = {
        # System prompt + user input ke tokens
        "prompt_tokens": response.usage.prompt_tokens,

        # Model ke generated output ke tokens
        "completion_tokens": response.usage.completion_tokens,

        # Total consumed tokens
        "total_tokens": response.usage.total_tokens,
    }

    # STEP 6: Function ka result return karna

    # Sirf text return nahi kar rahe hain.
    # Pura message object return kar rahe hain kyunki
    # future mein isme tool calls bhi aa sakti hain.

    return message, usage


# STEP 7: Program Entry Point

# Ye block tabhi execute hoga jab hum is module
# ko directly run karenge.
# Kisi aur file mein import karne par execute nahi hoga.

if __name__ == "__main__":

    # Terminal se user ka input lena
    user_input = input("Enter your prompt> ")

    # STEP 8: Messages Prepare Karna

    # Messages ek list hai jisme dictionaries hain.
    # Har dictionary ek conversation message represent karti hai.

    message, usage = call_llm([

        # System role: Agent ko instructions dena
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },

        # User role: User ka actual question
        {
            "role": "user",
            "content": user_input
        },
    ])

    # STEP 9: Generated response display karna

    print("\nOmega:", message.content, "\n")

    # STEP 10: Token consumption display karna

    print(usage)