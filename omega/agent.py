import argparse
import json

from openai import OpenAIError
from rich.text import Text

from .llm import SYSTEM_PROMPT, call_llm
from .tools import TOOLS
from .ui import ui
from .context import reminder
from .permissions import check
from .todos import TODOS, TODO_PROMPT, active_form, todos_note

from . import commands
from . import session
from . import compact
from . import history
from . import config


# ============================================================
# STEP 1 — AGENT CONFIGURATION
# ============================================================

# Infinite agentic loop prevent karne ke liye
# maximum iterations define kar rahe hain.

MAX_ITERATIONS = 50


# ============================================================
# STEP 2 — AUTOMATIC CONTEXT COMPACTION
# ============================================================

def auto_compact(chat, system, usage=None):

    # Current conversation history retrieve karo.

    messages = [
        {
            "role": "system",
            "content": system
        }
    ] + chat.history()

    # Current context ka estimated token count.

    before = history.estimate(messages)

    # Automatic compaction threshold calculate karo.

    threshold = (
        config.CONTEXT_WINDOW
        * config.COMPACT_AT
    )

    # Agar estimated aur actual token usage dono
    # threshold ke andar hain toh compaction skip karo.

    if before < threshold and not compact.needed(usage or {}):

        return

    try:

        commands.note(
            f"Compacting context... "
            f"({before:,} estimated tokens)"
        )

        # Older conversation summarize karo.

        with ui.working():

            reduced = compact.compact(messages)

        # Compaction ke baad token count calculate karo.

        after = history.estimate(reduced)

        # Successful compaction persist karo.

        if after < before:

            chat.save_compaction(reduced)

            ui.compacted(before, after)

        else:

            commands.note(
                "No older messages available for compaction."
            )

    except (OpenAIError, ValueError, OSError) as error:

        # Compaction failure par original conversation
        # preserve rahegi.

        commands.note(
            f"Compaction failed: {error}"
        )


# ============================================================
# STEP 3 — AGENTIC LOOP
# ============================================================

def run_turn(messages, debug=False, last_usage=None):

    # Har new user request ke liye fresh todo list.

    TODOS.clear()

    # Ek user request multiple LLM calls aur
    # tool executions require kar sakti hai.

    for _ in range(MAX_ITERATIONS):

        try:

            # ================================================
            # STEP 3.1 — DYNAMIC LOADING SPINNER
            # ================================================

            # Currently executing todo retrieve karo.

            current = active_form()

            # Active task hai toh uska description dikhao.
            # Otherwise default thinking spinner use karo.

            spinner = (
                ui.console.status(
                    Text(current, style="cyan")
                )
                if current
                else ui.working()
            )

            with spinner:

                # ============================================
                # STEP 3.2 — LATE CONTEXT INJECTION
                # ============================================

                # Current date, time, Git branch aur
                # file changes retrieve karo.

                injection = reminder()

                # Current todo list dynamically inject karo.

                injection["content"] += todos_note()

                # ============================================
                # STEP 3.3 — CONTEXT OVERFLOW PROTECTION
                # ============================================

                # Original history modify kiye bina
                # fresh API request prepare karo.

                request = messages + [injection]

                # Approximate token count calculate karo.

                estimated = history.estimate(request)

                # Context limit exceed hone par
                # previous large tool outputs remove karo.

                if estimated >= config.CONTEXT_WINDOW:

                    request = (
                        history.strip(messages)
                        + [injection]
                    )

                    estimated = history.estimate(request)

                # Context abhi bhi excessive hai toh
                # API request prevent karo.

                if estimated >= config.CONTEXT_WINDOW:

                    commands.note(
                        "Context limit reached. "
                        "Use /compact or start a new session."
                    )

                    return False

                # ============================================
                # STEP 3.4 — CALL GEMINI
                # ============================================

                message, usage = call_llm(request)

        except OpenAIError as error:

            ui.console.print(
                f"API Error: {error}",
                style="red",
                markup=False
            )

            return False

        # ====================================================
        # STEP 3.5 — STORE ASSISTANT RESPONSE
        # ====================================================

        # Gemini response ko conversation history
        # mein append karo.

        messages.append(
            message.model_dump(exclude_none=True)
        )

        # Debug mode mein internal information display karo.

        if debug:

            commands.note(injection["content"])

            commands.note(
                json.dumps(
                    messages[-1],
                    ensure_ascii=False
                )
            )

        # ====================================================
        # STEP 3.6 — TOKEN USAGE TRACKING
        # ====================================================

        ui.usage(usage)

        # Latest API usage automatic compaction
        # ke liye store karo.

        if last_usage is not None:

            last_usage.clear()

            last_usage.update(usage or {})

        # ====================================================
        # STEP 3.7 — DISPLAY AGENT RESPONSE
        # ====================================================

        if message.content:

            ui.agent(message.content)

        # Agar Gemini ko additional tools ki
        # requirement nahi hai toh turn complete hai.

        if not message.tool_calls:

            return True

        # ====================================================
        # STEP 4 — TOOL EXECUTION LOOP
        # ====================================================

        # Gemini ek response mein multiple
        # tools request kar sakta hai.

        for call in message.tool_calls:

            name = call.function.name

            args = {}

            try:

                # ============================================
                # STEP 4.1 — PARSE TOOL ARGUMENTS
                # ============================================

                # Gemini JSON string format mein
                # arguments provide karta hai.

                parsed = json.loads(
                    call.function.arguments
                )

                # Arguments dictionary hona compulsory hai.

                if not isinstance(parsed, dict):

                    raise ValueError(
                        "Tool arguments must be a JSON object."
                    )

                args = parsed

                # ============================================
                # STEP 4.2 — TOOL PERMISSION CHECK
                # ============================================

                # Tool execution se pehle permission
                # engine decision lega.

                action, reason = check(name, args)

                # Unknown tool handle karo.

                if name not in TOOLS:

                    result = f"Unknown tool: {name}"

                # Dangerous operation block karo.

                elif action == "deny":

                    result = f"Blocked by policy: {reason}"

                    commands.note(result)

                # File editing approval tools.py mein
                # diff preview ke baad liya jayega.

                elif action == "ask" and name == "str_replace":

                    result = TOOLS[name](**args)

                # User confirmation required hai.

                elif action == "ask":

                    if ui.approve(reason):

                        result = TOOLS[name](**args)

                    else:

                        result = (
                            "User denied this action. "
                            "Do not retry or bypass this decision."
                        )

                # Automatically approved operation.

                elif action == "allow":

                    result = TOOLS[name](**args)

                # Unexpected permission decision.

                else:

                    result = (
                        "Blocked: Invalid permission decision."
                    )

            except (ValueError, TypeError, OSError) as error:

                result = f"Tool execution error: {error}"

            # =================================================
            # STEP 4.3 — DISPLAY TOOL RESULTS
            # =================================================

            # Todo planning ke liye dedicated UI use karo.

            if name == "write_todos":

                if not str(result).startswith(
                    ("[~]", "[x]", "[ ]")
                ):

                    commands.note(result)

                else:

                    ui.todos()

            # Remaining tools ka normal UI use karo.

            else:

                ui.tool(name, args, result)

            # =================================================
            # STEP 4.4 — LARGE TOOL OUTPUT MANAGEMENT
            # =================================================

            # Excessively large tool outputs truncate karo.
            # Complete output temporary storage mein rahega.

            limited_result = history.cap(str(result))

            # =================================================
            # STEP 4.5 — RETURN TOOL RESULT TO GEMINI
            # =================================================

            # Tool result corresponding tool_call_id
            # ke saath conversation mein append karo.

            messages.append({

                "role": "tool",

                "tool_call_id": call.id,

                "content": limited_result
            })

        # Ab agentic loop dobara Gemini ko call karega.
        # Gemini previous tool results observe karke
        # next action decide karega.

    # ========================================================
    # STEP 5 — MAXIMUM ITERATION PROTECTION
    # ========================================================

    ui.console.print(
        "Maximum iteration limit reached.",
        style="red"
    )

    return False


# ============================================================
# STEP 6 — MAIN APPLICATION ENTRY POINT
# ============================================================

def main():

    # Command-line arguments handle karna.

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--resume",
        action="store_true",
        help="Continue latest chat"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show model response and reminder"
    )

    args = parser.parse_args()

    # ========================================================
    # STEP 7 — DISPLAY WELCOME BANNER
    # ========================================================

    # Omega banner aur Docker sandbox status.

    ui.banner()

    # Fresh conversation initialize karo.

    chat = session.Session()

    try:

        # ====================================================
        # STEP 8 — RESUME PREVIOUS SESSION
        # ====================================================

        if args.resume:

            rows = session.available()

            if rows:

                # Latest saved conversation load karo.

                chat = session.Session(rows[0][1])

                commands.note(
                    f"Resumed {len(chat.turns)} turns."
                )

            else:

                commands.note("No previous chat in this project.")

        # ====================================================
        # STEP 9 — CONTINUOUS CONVERSATION LOOP
        # ====================================================

        while True:

            # Prompt toolkit se user input receive karo.

            prompt = ui.ask().strip()

            # Exit commands handle karo.

            if prompt.lower() in ("/exit", "/quit"):

                break

            # Empty prompts ignore karo.

            if not prompt:

                continue

            # ================================================
            # STEP 10 — SLASH COMMAND HANDLING
            # ================================================

            # Slash commands ke liye normal agentic
            # loop execute nahi karenge.

            if prompt.startswith("/"):

                try:

                    chat = commands.handle(
                        prompt.lower(),
                        chat
                    )

                except (
                    OSError,
                    ValueError,
                    KeyError,
                    TypeError
                ) as error:

                    commands.note(
                        f"Session error: {error}"
                    )

                continue

            # ================================================
            # STEP 11 — PREPARE SYSTEM PROMPT
            # ================================================

            # Base system instructions aur todo planning
            # instructions combine karo.

            system = (
                SYSTEM_PROMPT
                + TODO_PROMPT
                + "\nPast tool outputs may be stale. "
                "Read files again before editing."
            )

            # ================================================
            # STEP 12 — PRE-CHECK CONTEXT SIZE
            # ================================================

            # New user request process karne se pehle
            # existing context size check karo.

            auto_compact(chat, system)

            # ================================================
            # STEP 13 — BUILD CONVERSATION HISTORY
            # ================================================

            # System prompt aur saved conversation combine karo.

            messages = [
                {
                    "role": "system",
                    "content": system
                }
            ] + chat.history()

            # Current turn ka starting position remember karo.

            start = len(messages)

            # Current user request append karo.

            messages.append({
                "role": "user",
                "content": prompt
            })

            # Latest API usage track karne ke liye dictionary.

            last_usage = {}

            # ================================================
            # STEP 14 — EXECUTE AGENTIC LOOP
            # ================================================

            try:

                success = run_turn(
                    messages,
                    args.debug,
                    last_usage
                )

                # ============================================
                # STEP 15 — SAVE COMPLETED CONVERSATION
                # ============================================

                if success:

                    # Sirf current completed turn save karo.

                    chat.save(messages[start:])

                    # ========================================
                    # STEP 16 — AUTOMATIC COMPACTION CHECK
                    # ========================================

                    # Actual token usage ke basis par
                    # conversation compact karo.

                    auto_compact(
                        chat,
                        system,
                        last_usage
                    )

                else:

                    commands.note(
                        "Incomplete turn not saved. "
                        "File changes may still exist."
                    )

            finally:

                # ============================================
                # STEP 17 — TEMPORARY FILE CLEANUP
                # ============================================

                # Current turn ke temporary tool outputs
                # automatically remove karo.

                history.sweep()

    # ========================================================
    # STEP 18 — ERROR HANDLING
    # ========================================================

    except (KeyboardInterrupt, EOFError):

        commands.note(
            "Stopped. Incomplete turn not saved."
        )

    except (OSError, ValueError, KeyError, TypeError) as error:

        commands.note(
            f"Session error: {error}"
        )

    finally:

        # ====================================================
        # STEP 19 — SESSION SUMMARY
        # ====================================================

        # Remaining temporary files cleanup karo.

        history.sweep()

        # Complete session token usage display karo.

        ui.summary()


# ============================================================
# STEP 20 — START OMEGA
# ============================================================

if __name__ == "__main__":

    main()