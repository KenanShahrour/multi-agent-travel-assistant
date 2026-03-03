import asyncio
import os
from dotenv import load_dotenv

from google.adk.agents import Agent
from google.adk.runners import InMemoryRunner
from google.genai.types import GenerateContentConfig

from agents.subagents.information_agent.prompt import INFORMATION_AGENT_INSTR
from agents.subagents.information_agent.tools import (
    get_activity_images_tool,
    get_policies_tool,
    list_variations_and_prices_tool,
)

load_dotenv()

information_agent = Agent(
    name="InformationAgent",
    description="Provides activity images, policies, and variation pricing.",
    model=os.getenv("GOOGLE_MODEL", "gemini-2.5-flash"),
    instruction=INFORMATION_AGENT_INSTR,
    tools=[
        get_activity_images_tool,
        get_policies_tool,
        list_variations_and_prices_tool,
    ],
    generate_content_config=GenerateContentConfig(
        temperature=0.2,
        top_p=0.8,
    ),
)


def _pretty_print_event(evt) -> None:
    etype = getattr(evt, "type", None) or getattr(evt, "event_type", None) or evt.__class__.__name__
    print(f"\n--- EVENT: {etype} ---")

    content = getattr(evt, "content", None) or getattr(evt, "message", None) or None
    parts = getattr(content, "parts", None) if content is not None else None

    response = getattr(evt, "response", None)
    if parts is None and response is not None:
        candidates = getattr(response, "candidates", None)
        if candidates:
            c0 = candidates[0]
            c0_content = getattr(c0, "content", None)
            if c0_content is not None:
                parts = getattr(c0_content, "parts", None)

    if parts:
        for p in parts:
            text = getattr(p, "text", None)
            if text:
                print(f"[TEXT]\n{text}")

            fc = getattr(p, "function_call", None)
            if fc:
                name = getattr(fc, "name", "<unknown>")
                args = getattr(fc, "args", None) or getattr(fc, "arguments", None)
                print(f"[TOOL CALL] {name}")
                if args is not None:
                    print(f"  args: {args}")

            fr = getattr(p, "function_response", None)
            if fr:
                name = getattr(fr, "name", "<unknown>")
                resp = getattr(fr, "response", None)
                print(f"[TOOL RESULT] {name}")
                if resp is not None:
                    print(f"  result: {resp}")


async def main():
    print("\n### Created new session: info_debug_session\n")
    print("Type 'exit' to quit.\n")

    runner = InMemoryRunner(agent=information_agent)

    while True:
        user_query = input("User > ").strip()
        if user_query.lower() in {"exit", "quit"}:
            break

        events = await runner.run_debug(user_query)
        if not events:
            print("(no events returned)")
            continue

        for evt in events:
            _pretty_print_event(evt)


if __name__ == "__main__":
    asyncio.run(main())