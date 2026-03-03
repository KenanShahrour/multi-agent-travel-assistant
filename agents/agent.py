import os
import uuid
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.genai.types import GenerateContentConfig
from openinference.instrumentation import using_session

from agents.prompt import ROOT_AGENT_INSTR

from agents.subagents.activity_booking_agent.agent import activity_booking_agent
from agents.subagents.information_agent.agent import information_agent
from agents.subagents.escalation_agent.agent import escalation_agent

load_dotenv()

with using_session(session_id=uuid.uuid4()):
    root_agent = Agent(
        model=os.getenv("GOOGLE_MODEL", "gemini-2.5-flash"),
        name="allout_root_agent",
        description="Orchestrator agent that routes between Booking, Information, and HITL escalation agents.",
        instruction=ROOT_AGENT_INSTR,
        sub_agents=[
            activity_booking_agent,
            information_agent,
            escalation_agent,
        ],
        generate_content_config=GenerateContentConfig(
            temperature=0.1,
            top_p=0.8,
        ),
    )