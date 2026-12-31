import os

# Environment variables se configuration read kar rahe hain.
# API key ko directly code mein hardcode nahi karna hai.

# Gemini server ka address
BASE_URL = os.environ["BASE_URL"]

# Gemini API authentication ke liye secret key
API_KEY = os.environ["GEMINI_API_KEY"]

# Kaunsa LLM use karna hai
MODEL = os.environ["MODEL"]