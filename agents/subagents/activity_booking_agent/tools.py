from __future__ import annotations

import uuid
from google.adk.tools import FunctionTool

from database.db import AsyncSessionLocal
from database import repositories as repo


# -------------------------
# Session helpers
# -------------------------
async def _with_session_read(fn, *args, **kwargs):
    async with AsyncSessionLocal() as session:
        return await fn(session, *args, **kwargs)


async def _with_session_tx(fn, *args, **kwargs):
    async with AsyncSessionLocal() as session:
        async with session.begin():  # one commit/rollback per tool call
            return await fn(session, *args, **kwargs)


# -------------------------
# Tools
# -------------------------
async def tool_search_activities(payload: dict) -> dict:
    """
    payload: { "query": str, "city": str|null, "category": str|null, "limit": int|null }
    """
    payload = payload or {}

    query = payload.get("query", "") or ""
    city = payload.get("city")
    category = payload.get("category")
    limit = payload.get("limit") or 10

    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 10

    results = await _with_session_read(
        repo.search_activities,
        query=query,
        city=city,
        category=category,
        limit=limit,
    )
    return {"activities": [r.__dict__ for r in results]}


async def tool_get_variations(payload: dict) -> dict:
    """
    payload: { "activity_slug": str }
    """
    payload = payload or {}

    slug = payload.get("activity_slug")
    if not slug:
        return {"error": "activity_slug is required"}

    variations = await _with_session_read(
        repo.get_variations_by_activity_slug,
        activity_slug=str(slug),
    )
    return {"variations": [v.__dict__ for v in variations]}


async def tool_get_activity_images(payload: dict) -> dict:
    """
    payload: { "activity_slug": str }
    """
    payload = payload or {}

    slug = payload.get("activity_slug")
    if not slug:
        return {"error": "activity_slug is required"}

    images = await _with_session_read(
        repo.get_activity_images,
        activity_slug=str(slug),
    )
    return {"images": [i.__dict__ for i in images]}


async def tool_get_activity_policies(payload: dict) -> dict:
    """
    payload: { "activity_slug": str }
    """
    payload = payload or {}

    slug = payload.get("activity_slug")
    if not slug:
        return {"error": "activity_slug is required"}

    policies = await _with_session_read(
        repo.get_activity_policies,
        activity_slug=str(slug),
    )
    return {"policies": [p.__dict__ for p in policies]}


async def tool_create_booking(payload: dict) -> dict:
    """
    payload: {
      "conversation_id": str,
      "activity_id": int,
      "variation_id": int|null,
      "party_size": int,
      "requested_date": "YYYY-MM-DD",
      "requested_time": "HH:MM",
      "status": "PENDING|CONFIRMED|ESCALATED|REJECTED",
      "customer_name": str|null,
      "customer_email": str|null,
      "customer_phone": str|null,
      "special_requests": str|null
    }
    """
    payload = payload or {}

    required = ["conversation_id", "activity_id", "party_size", "requested_date", "requested_time", "status"]
    for k in required:
        if payload.get(k) in (None, ""):
            return {"error": f"{k} is required"}

    # Normalize / cast
    conversation_id = str(payload["conversation_id"])
    try:
        activity_id = int(payload["activity_id"])
    except (TypeError, ValueError):
        return {"error": "activity_id must be an integer"}

    variation_id = payload.get("variation_id")
    if variation_id is not None:
        try:
            variation_id = int(variation_id)
        except (TypeError, ValueError):
            return {"error": "variation_id must be an integer or null"}

    try:
        party_size = int(payload["party_size"])
    except (TypeError, ValueError):
        return {"error": "party_size must be an integer"}

    booking_id = await _with_session_tx(  # ✅ TX wrapper (commit once)
        repo.create_booking,
        conversation_id=conversation_id,
        activity_id=activity_id,
        variation_id=variation_id,
        party_size=party_size,
        requested_date=str(payload["requested_date"]),
        requested_time=str(payload["requested_time"]),
        status=str(payload["status"]),
        customer_name=payload.get("customer_name"),
        customer_email=payload.get("customer_email"),
        customer_phone=payload.get("customer_phone"),
        special_requests=payload.get("special_requests"),
    )
    return {"booking_id": booking_id}


async def tool_create_escalation(payload: dict) -> dict:
    """
    payload: { "conversation_id": str, "booking_id": int|null, "reason": str }
    """
    payload = payload or {}

    conversation_id = payload.get("conversation_id")
    reason = payload.get("reason")

    if not conversation_id:
        return {"error": "conversation_id is required"}
    if not reason:
        return {"error": "reason is required"}

    booking_id = payload.get("booking_id")
    if booking_id is not None:
        try:
            booking_id = int(booking_id)
        except (TypeError, ValueError):
            return {"error": "booking_id must be an integer or null"}

    ticket_id = f"TKT-{uuid.uuid4().hex[:10].upper()}"

    esc_id = await _with_session_tx(  # ✅ TX wrapper (commit once)
        repo.create_escalation,
        ticket_id=ticket_id,
        conversation_id=str(conversation_id),
        booking_id=booking_id,
        reason=str(reason),
    )
    return {"escalation_id": esc_id, "ticket_id": ticket_id}


# -------------------------
# Wrap tools
# -------------------------
search_activities_tool = FunctionTool(tool_search_activities)
get_variations_tool = FunctionTool(tool_get_variations)
get_activity_images_tool = FunctionTool(tool_get_activity_images)
get_activity_policies_tool = FunctionTool(tool_get_activity_policies)
create_booking_tool = FunctionTool(tool_create_booking)
create_escalation_tool = FunctionTool(tool_create_escalation)