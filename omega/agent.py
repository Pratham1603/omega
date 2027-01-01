"""Omega entry point. Run: uv run --env-file .env python -m omega.agent"""
import json
from openai import OpenAIError
from .llm import SYSTEM_PROMPT, call_llm
from .tools import TOOLS
from .ui import ui
from .browser import run_browser

MAX_ITERATIONS = 10


def run_turn(messages):
    # Sirf normal coding requests is loop mein aati hain.
    for _ in range(MAX_ITERATIONS):
        try:
            with ui.working():
                message, usage = call_llm(messages)
        except OpenAIError as error:
            ui.console.print(f"API Error: {error}", style="red", markup=False)
            return

        messages.append(message.model_dump(exclude_none=True))
        ui.usage(usage)
        if message.content:
            ui.agent(message.content)
        if not message.tool_calls:
            return

        for call in message.tool_calls:
            name = call.function.name
            args = {}
            try:
                parsed = json.loads(call.function.arguments)
                if not isinstance(parsed, dict):
                    raise ValueError("Tool arguments must be a JSON object")
                args = parsed
                result = TOOLS[name](**args) if name in TOOLS else f"Unknown tool: {name}"
            except (ValueError, TypeError, OSError) as error:
                result = f"Tool execution error: {error}"

            ui.tool(name, args, result)
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": str(result),
            })

    ui.console.print("Maximum iteration limit reached.", style="red")


def main():
    ui.banner()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Outer loop har baar ek naya user prompt leta hai.
    while True:
        user_input = ui.ask().strip()
        if user_input.lower() in ("/exit", "/quit"):
            break
        if not user_input:
            continue

        # Browser ka apna loop hai. Isko ek prompt par sirf ek baar call karo.
        # Success ya failure, dono cases mein agla input maangna hai.
        parts = user_input.split(maxsplit=1)
        if parts[0].lower() == "/browser":
            if len(parts) == 1:
                ui.console.print("Usage: /browser https://example.com Tell me the page title")
            else:
                run_browser(parts[1], usage=ui.usage)
            continue

        # Sirf normal prompts ko coding history mein add karo.
        messages.append({"role": "user", "content": user_input})
        run_turn(messages)

    ui.summary()


if __name__ == "__main__":
    main()
