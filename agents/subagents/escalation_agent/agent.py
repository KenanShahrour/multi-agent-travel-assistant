import os
import asyncio
from dotenv import load_dotenv

from google.adk.agents import Agent
from google.adk.runners import InMemoryRunner
from google.genai.types import GenerateContentConfig

from agents.subagents.escalation_agent.prompt import ESCALATION_AGENT_INSTR
from agents.subagents.escalation_agent.tools import escalate_and_email_tool


load_dotenv()

escalation_agent = Agent(
    name="EscalationAgent",
    description="Handles human escalation and supervisor email notifications.",
    model=os.getenv("GOOGLE_MODEL", "gemini-2.5-flash"),
    instruction=ESCALATION_AGENT_INSTR,
    tools=[escalate_and_email_tool],
    generate_content_config=GenerateContentConfig(
        temperature=0.1,
        top_p=0.7,
    ),
)


async def main():
    print("\n### Escalation Agent Debug Session\n")

    runner = InMemoryRunner(agent=escalation_agent)

    while True:
        user_query = input("User > ").strip()
        if user_query.lower() in {"exit", "quit"}:
            break

        events = await runner.run_debug(user_query)
        for evt in events:
            print(evt)


if __name__ == "__main__":
    asyncio.run(main())