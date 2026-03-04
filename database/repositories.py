from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import (
    Activity,
    ActivityVariation,
    ActivityImage,
    ActivityPolicy,
    Booking,
    Conversation,
    ConversationEvent,
    Escalation,
    SupervisorReply,
)


# -------------------------
# DTOs returned to tools
# -------------------------
@dataclass
class ActivitySearchResult:
    id: int
    slug: str
    name: str
    description: str
    city: str
    category: str
    is_active: bool


@dataclass
class VariationResult:
    id: int
    activity_id: int
    label: str
    start_time: str
    capacity: int
    min_party_size: int
    max_party_size: int | None
    price_aed: int
    is_available: bool


@dataclass
class ActivityImageResult:
    id: int
    activity_id: int
    url: str
    alt_text: str | None
    sort_order: int


@dataclass
class ActivityPolicyResult:
    id: int
    activity_id: int
    policy_type: str
    policy_text: str
    is_active: bool

@dataclass
class VariationPriceResult:
    id: int
    activity_id: int
    label: str
    start_time: str
    price_aed: int
    capacity: int
    is_available: bool

# -------------------------
# Conversation helpers
# -------------------------
async def get_or_create_conversation(session: AsyncSession, conversation_id: str) -> Conversation:
    existing = (await session.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )).scalar_one_or_none()

    if existing:
        # Mark as active; no commit here
        existing.last_active_at = func.now()
        return existing

    conv = Conversation(id=conversation_id)
    session.add(conv)
    return conv

async def get_escalation_by_ticket_id(session, ticket_id: str):
    q = select(Escalation).where(Escalation.ticket_id == ticket_id)
    res = await session.execute(q)
    return res.scalars().first()


async def get_conversation_events_after_id(
    session,
    conversation_id: str,
    after_id: int,
    limit: int = 50,
):
    q = (
        select(ConversationEvent)
        .where(ConversationEvent.conversation_id == conversation_id)
        .where(ConversationEvent.id > after_id)
        .order_by(ConversationEvent.id.asc())
        .limit(limit)
    )
    res = await session.execute(q)
    rows = res.scalars().all()

    return [
        {
            "id": r.id,
            "role": r.role,
            "content": r.content,
            "created_at": r.created_at.isoformat() if getattr(r, "created_at", None) else None,
            "ticket_id": getattr(r, "ticket_id", None),
            "turn_id": getattr(r, "turn_id", None),
        }
        for r in rows
    ]

async def append_conversation_event(
    session: AsyncSession,
    conversation_id: str,
    turn_id: str,
    role: str,
    content: str,
    ticket_id: str | None = None,
) -> int:
    await get_or_create_conversation(session, conversation_id)

    evt = ConversationEvent(
        conversation_id=conversation_id,
        turn_id=turn_id,
        role=role,
        content=content,
        ticket_id=ticket_id,
    )
    session.add(evt)

    # Ensure PK is generated without committing
    await session.flush()
    return evt.id


# -------------------------
# Activities
# -------------------------
async def search_activities(
    session: AsyncSession,
    query: str,
    city: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 10,
) -> list[ActivitySearchResult]:
    stmt = select(Activity).where(Activity.is_active.is_(True))

    if query:
        q = query.strip().lower()
        if q in {"activity", "activities", "things to do", "things", "do", "fun"}:
            q = ""

        if q:
            like = f"%{q}%"
            stmt = stmt.where(
                func.lower(Activity.name).like(like)
                | func.lower(Activity.description).like(like)
                | func.lower(Activity.category).like(like)
                | func.lower(Activity.slug).like(like)
            )

    if city:
        stmt = stmt.where(func.lower(Activity.city) == city.strip().lower())

    if category:
        stmt = stmt.where(func.lower(Activity.category) == category.strip().lower())

    stmt = stmt.limit(limit)
    rows = (await session.execute(stmt)).scalars().all()

    return [
        ActivitySearchResult(
            id=a.id,
            slug=a.slug,
            name=a.name,
            description=a.description,
            city=a.city,
            category=a.category,
            is_active=a.is_active,
        )
        for a in rows
    ]


async def get_variations_by_activity_slug(
    session: AsyncSession,
    activity_slug: str,
) -> list[VariationResult]:
    activity = (await session.execute(
        select(Activity).where(Activity.slug == activity_slug)
    )).scalar_one_or_none()

    if not activity:
        return []

    rows = (await session.execute(
        select(ActivityVariation).where(ActivityVariation.activity_id == activity.id)
    )).scalars().all()

    return [
        VariationResult(
            id=v.id,
            activity_id=v.activity_id,
            label=v.label,
            start_time=v.start_time,
            capacity=v.capacity,
            min_party_size=v.min_party_size,
            max_party_size=v.max_party_size,
            price_aed=v.price_aed,
            is_available=v.is_available,
        )
        for v in rows
    ]


async def list_variations_and_prices_by_activity_slug(
    session: AsyncSession,
    activity_slug: str,
) -> list[VariationPriceResult]:
    activity = (await session.execute(
        select(Activity).where(Activity.slug == activity_slug)
    )).scalar_one_or_none()

    if not activity:
        return []

    rows = (await session.execute(
        select(ActivityVariation).where(ActivityVariation.activity_id == activity.id)
    )).scalars().all()

    return [
        VariationPriceResult(
            id=v.id,
            activity_id=v.activity_id,
            label=v.label,
            start_time=v.start_time,
            price_aed=v.price_aed,
            capacity=v.capacity,
            is_available=v.is_available,
        )
        for v in rows
    ]

async def get_activity_images(
    session: AsyncSession,
    activity_slug: str,
) -> list[ActivityImageResult]:
    activity = (await session.execute(
        select(Activity).where(Activity.slug == activity_slug)
    )).scalar_one_or_none()
    if not activity:
        return []

    rows = (await session.execute(
        select(ActivityImage)
        .where(ActivityImage.activity_id == activity.id)
        .order_by(ActivityImage.sort_order.asc(), ActivityImage.id.asc())
    )).scalars().all()

    return [
        ActivityImageResult(
            id=i.id,
            activity_id=i.activity_id,
            url=i.url,
            alt_text=i.alt_text,
            sort_order=i.sort_order,
        )
        for i in rows
    ]


async def get_activity_policies(
    session: AsyncSession,
    activity_slug: str,
) -> list[ActivityPolicyResult]:
    activity = (await session.execute(
        select(Activity).where(Activity.slug == activity_slug)
    )).scalar_one_or_none()
    if not activity:
        return []

    rows = (await session.execute(
        select(ActivityPolicy)
        .where(ActivityPolicy.activity_id == activity.id)
        .where(ActivityPolicy.is_active.is_(True))
        .order_by(ActivityPolicy.policy_type.asc(), ActivityPolicy.id.asc())
    )).scalars().all()

    return [
        ActivityPolicyResult(
            id=p.id,
            activity_id=p.activity_id,
            policy_type=p.policy_type,
            policy_text=p.policy_text,
            is_active=p.is_active,
        )
        for p in rows
    ]


# -------------------------
# Booking + escalation
# -------------------------
async def create_booking(
    session: AsyncSession,
    conversation_id: str,
    activity_id: int,
    variation_id: Optional[int],
    party_size: int,
    requested_date: str,
    requested_time: str,
    status: str,
    customer_name: str | None = None,
    customer_email: str | None = None,
    customer_phone: str | None = None,
    special_requests: str | None = None,
) -> int:
    await get_or_create_conversation(session, conversation_id)

    booking = Booking(
        conversation_id=conversation_id,
        activity_id=activity_id,
        variation_id=variation_id,
        party_size=party_size,
        requested_date=requested_date,
        requested_time=requested_time,
        status=status,
        customer_name=customer_name,
        customer_email=customer_email,
        customer_phone=customer_phone,
        special_requests=special_requests,
    )
    session.add(booking)
    await session.flush()
    return booking.id


async def create_escalation(
    session: AsyncSession,
    ticket_id: str,
    conversation_id: str,
    booking_id: Optional[int],
    reason: str,
) -> int:
    await get_or_create_conversation(session, conversation_id)

    esc = Escalation(
        ticket_id=ticket_id,
        conversation_id=conversation_id,
        booking_id=booking_id,
        reason=reason,
        status="OPEN",
    )
    session.add(esc)
    await session.flush()
    return esc.id

async def get_escalation_by_ticket_id(session, ticket_id: str) -> Escalation | None:
    return (await session.execute(
        select(Escalation).where(Escalation.ticket_id == ticket_id)
    )).scalar_one_or_none()


async def add_supervisor_reply(
    session: AsyncSession,
    escalation_id: int,
    ticket_id: str,
    body_text: str,
    from_email: str | None = None,
    subject: str | None = None,
    provider_message_id: str | None = None,
) -> int:
    reply = SupervisorReply(
        escalation_id=escalation_id,
        ticket_id=ticket_id,
        from_email=from_email,
        subject=subject,
        body_text=body_text,
        provider_message_id=provider_message_id,
    )
    session.add(reply)
    await session.flush()
    return reply.id