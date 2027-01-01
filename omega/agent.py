"""Omega entry point. Run: uv run --env-file .env python -m omega.agent"""
import json
from openai import OpenAIError
from .llm import SYSTEM_PROMPT, call_llm
from .tools import TOOLS
from .ui import ui
from . import commands, session
from .context import reminder
import argparse

MAX_ITERATIONS = 10


def run_turn(messages, debug=False):
    # Sirf normal coding requests is loop mein aati hain.
    for _ in range(MAX_ITERATIONS):
        try:
            with ui.working():
                # Stage 6/7 ka fresh context sirf API request mein add hoga.
                injection = reminder()
                message, usage = call_llm(messages + [injection])
        except OpenAIError as error:
            ui.console.print(f"API Error: {error}", style="red", markup=False)
            return

        messages.append(message.model_dump(exclude_none=True))
        if debug:
            commands.note(injection["content"])
            commands.note(json.dumps(messages[-1], ensure_ascii=False))
        ui.usage(usage)
        if message.content:
            ui.agent(message.content)
        if not message.tool_calls:
            return True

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
    # STEP 1 — CLI flags aur local session initialise karo.
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true", help="Continue latest chat")
    parser.add_argument("--debug", action="store_true", help="Show model response and reminder")
    args = parser.parse_args()
    ui.banner()
    chat = session.Session()
    try:
        if args.resume:
            rows = session.available()
            if rows:
                chat = session.Session(rows[0][1])
                commands.note(f"Resumed {len(chat.turns)} turns.")
            else:
                commands.note("No previous chat in this project.")

        while True:
            prompt = ui.ask().strip()
            if prompt.lower() in ("/exit", "/quit"):
                break
            if not prompt:
                continue
            # STEP 2 — Slash commands directly handle karo.
            if prompt.startswith("/"):
                try:
                    chat = commands.handle(prompt.lower(), chat)
                except (OSError, ValueError, KeyError, TypeError) as error:
                    commands.note(f"Session error: {error}")
                continue

            # STEP 3 — Latest system prompt aur saved conversation ko combine karo.
            system = SYSTEM_PROMPT + "\nPast tool outputs may be stale. Read files again before editing."
            messages = [{"role": "system", "content": system}] + chat.history()
            start = len(messages)
            messages.append({"role": "user", "content": prompt})
            if run_turn(messages, args.debug):
                chat.save(messages[start:])
            else:
                commands.note("Incomplete turn not saved. File changes may still exist.")
    except (KeyboardInterrupt, EOFError):
        commands.note("Stopped. Incomplete turn not saved.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        commands.note(f"Session error: {error}")
    finally:
        ui.summary()


if __name__ == "__main__":
    main()
