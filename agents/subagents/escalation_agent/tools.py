from __future__ import annotations

import os
import uuid
from google.adk.tools import FunctionTool

from database.db import AsyncSessionLocal
from database import repositories as repo
from agents.subagents.escalation_agent.sendgrid_emailer import send_email

async def escalate_and_email(payload: dict) -> dict:

    conversation_id = payload.get("conversation_id") or payload.get("session_id")

    if isinstance(conversation_id, str):
        bad = conversation_id.strip().lower()
        if bad in {"session_id", "conversation_id", "none", "null", ""}:
            conversation_id = None
    
    booking_id = payload.get("booking_id")
    reason = payload.get("reason")

    if not conversation_id:
        return {"error": "conversation_id is required"}
    if not reason:
        return {"error": "reason is required"}

    supervisor_email = os.getenv("SUPERVISOR_EMAIL")
    if not supervisor_email:
        return {"error": "SUPERVISOR_EMAIL not set in .env"}

    public_base_url = os.getenv("PUBLIC_BASE_URL")
    if not public_base_url:
        return {"error": "PUBLIC_BASE_URL not set in .env (set it to your ngrok url)"}

    ticket_id = f"TKT-{uuid.uuid4().hex[:10].upper()}"

    # IMPORTANT:
    # Persist escalation + conversation event in a single committed transaction.
    # Without this, AsyncSession will close and changes may never be committed.
    async with AsyncSessionLocal() as session:
        async with session.begin():
            escalation_id = await repo.create_escalation(
                session,
                ticket_id=ticket_id,
                conversation_id=conversation_id,
                booking_id=booking_id,
                reason=reason,
            )

            await repo.append_conversation_event(
                session,
                conversation_id=conversation_id,
                turn_id=f"escalation:{ticket_id}",
                role="SYSTEM",
                content=f"Escalation created. Ticket ID: {ticket_id}",
                ticket_id=ticket_id,
            )

    # Build the reply link AFTER commit (so we never email a non-existent ticket)
    reply_link = f"{public_base_url.rstrip('/')}/supervisor/respond?ticket_id={ticket_id}"

    subject = f"[All Out Escalation] Ticket {ticket_id}"
    body = (
        f"New Escalation Ticket\n\n"
        f"Ticket ID: {ticket_id}\n"
        f"Conversation ID: {conversation_id}\n"
        f"Booking ID: {booking_id}\n\n"
        f"Reason:\n{reason}\n\n"
        f"Supervisor Reply Link:\n{reply_link}\n\n"
        f"Please use the link to submit your reply."
    )

    # Send email after DB commit
    email_result = send_email(supervisor_email, subject, body)

    return {
        "ticket_id": ticket_id,
        "escalation_id": escalation_id,
        "emailed": True,
        "supervisor_email": supervisor_email,
        "email_result": email_result,
    }


escalate_and_email_tool = FunctionTool(escalate_and_email)