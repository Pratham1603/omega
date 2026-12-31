import json

from openai import OpenAIError

from .llm import SYSTEM_PROMPT, call_llm
from .tools import TOOLS
from .ui import ui


# Infinite agent execution prevent karne ke liye
MAX_ITERATIONS = 10


# ============================================================
# STEP 1: MAIN AGENT FUNCTION
# ============================================================

def main():

    # Startup banner display karna
    ui.banner()

    # Conversation history sirf ek baar initialize hogi.
    # Isliye multiple user prompts ka context retain hoga.

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]


    # ========================================================
    # STEP 2: OUTER LOOP — CONVERSATION LOOP
    # ========================================================

    # Jab tak user exit nahi karta,
    # tab tak new prompts accept karte rahenge.

    while True:

        # Rich UI ke through input lena
        user_input = ui.ask()

        # Exit command handle karna
        if user_input.lower() in ["/exit", "/quit"]:
            break

        # Empty input ignore karna
        if not user_input:
            continue

        # New user question history mein append karna
        messages.append({
            "role": "user",
            "content": user_input
        })


        # ====================================================
        # STEP 3: INNER LOOP — AGENTIC LOOP
        # ====================================================

        # Ek user request complete karne ke liye
        # multiple LLM calls aur tool execution ho sakte hain.

        for iteration in range(MAX_ITERATIONS):

            try:

                # Gemini response aane tak spinner show karna
                with ui.working():

                    message, usage = call_llm(messages)

            except OpenAIError as error:

                ui.console.print(
                    f"API Error: {error}",
                    style="red",
                    markup=False
                )

                break


            # =================================================
            # STEP 4: UPDATE CONVERSATION HISTORY
            # =================================================

            # Assistant ka complete response store karna
            messages.append(
                message.model_dump(exclude_none=True)
            )

            # Current API call ka token usage display karna
            ui.usage(usage)

            # Agar text response hai toh Markdown mein show karo
            if message.content:
                ui.agent(message.content)


            # =================================================
            # STEP 5: CHECK TASK COMPLETION
            # =================================================

            # Agar koi tool call nahi hai toh
            # current question ka execution finish ho gaya.

            # Sirf inner loop terminate hoga.
            # Outer loop next question accept karega.

            if not message.tool_calls:
                break


            # =================================================
            # STEP 6: TOOL EXECUTION
            # =================================================

            for tool_call in message.tool_calls:

                tool_name = tool_call.function.name

                args = {}

                try:

                    # JSON string ko Python dictionary banana
                    args = json.loads(
                        tool_call.function.arguments
                    )

                    # Tool registry check karna
                    if tool_name in TOOLS:

                        # Actual Python function execute karna
                        result = TOOLS[tool_name](**args)

                    else:

                        result = f"Unknown tool: {tool_name}"

                except (ValueError, TypeError, OSError) as error:

                    result = f"Tool execution error: {error}"


                # =============================================
                # STEP 7: DISPLAY TOOL OUTPUT
                # =============================================

                # Rich Panel mein tool details display karna
                ui.tool(tool_name, args, result)


                # =============================================
                # STEP 8: SEND RESULT BACK TO LLM
                # =============================================

                # Full tool result conversation history
                # mein append karna

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result)
                })


        else:

            # Maximum iterations reach hone par warning dena
            ui.console.print(
                "Maximum iteration limit reached.",
                style="red"
            )


    # ========================================================
    # STEP 9: SESSION SUMMARY
    # ========================================================

    # User exit karega tab entire session ka
    # token consumption display karenge.

    ui.summary()


# ============================================================
# STEP 10: PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()