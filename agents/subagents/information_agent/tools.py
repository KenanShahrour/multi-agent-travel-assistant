from __future__ import annotations

from google.adk.tools import FunctionTool

from database.db import AsyncSessionLocal
from database import repositories as repo


# -------------------------
# Session helper (READ ONLY)
# -------------------------
async def _with_session_read(fn, *args, **kwargs):
    async with AsyncSessionLocal() as session:
        return await fn(session, *args, **kwargs)


# -------------------------
# Tools
# -------------------------
async def get_activity_images(payload: dict) -> dict:
    """
    payload: { "activity_slug": str }
    returns: { "images": [ {url, alt_text, sort_order, ...} ] }
    """
    payload = payload or {}
    slug = payload.get("activity_slug")
    if not slug:
        return {"error": "activity_slug is required"}

    images = await _with_session_read(repo.get_activity_images, activity_slug=str(slug))
    return {"images": [i.__dict__ for i in images]}


async def get_policies(payload: dict) -> dict:
    """
    payload: { "activity_slug": str }
    returns: { "policies": [ {policy_type, policy_text, ...} ] }
    """
    payload = payload or {}
    slug = payload.get("activity_slug")
    if not slug:
        return {"error": "activity_slug is required"}

    policies = await _with_session_read(repo.get_activity_policies, activity_slug=str(slug))
    return {"policies": [p.__dict__ for p in policies]}


async def list_variations_and_prices(payload: dict) -> dict:
    """
    payload: { "activity_slug": str }
    returns: { "variations": [ {label, start_time, price_aed, is_available, capacity} ] }
    """
    payload = payload or {}
    slug = payload.get("activity_slug")
    if not slug:
        return {"error": "activity_slug is required"}

    variations = await _with_session_read(
        repo.list_variations_and_prices_by_activity_slug,
        activity_slug=str(slug),
    )
    return {"variations": [v.__dict__ for v in variations]}


# -------------------------
# Wrap tools
# -------------------------
get_activity_images_tool = FunctionTool(get_activity_images)
get_policies_tool = FunctionTool(get_policies)
list_variations_and_prices_tool = FunctionTool(list_variations_and_prices)