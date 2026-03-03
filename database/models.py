from __future__ import annotations

from datetime import datetime
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship



class Base(DeclarativeBase):
    pass


# -------------------------
# Core catalog: activities
# -------------------------
class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text)  # required by assignment
    city: Mapped[str] = mapped_column(String(80), index=True)
    category: Mapped[str] = mapped_column(String(80), index=True)

    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meeting_point: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    variations: Mapped[list["ActivityVariation"]] = relationship(
        back_populates="activity", cascade="all, delete-orphan"
    )
    images: Mapped[list["ActivityImage"]] = relationship(
        back_populates="activity", cascade="all, delete-orphan"
    )
    policies: Mapped[list["ActivityPolicy"]] = relationship(
        back_populates="activity", cascade="all, delete-orphan"
    )


class ActivityVariation(Base):
    __tablename__ = "activity_variations"
    __table_args__ = (
        UniqueConstraint("activity_id", "label", name="uq_variation_activity_label"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)

    label: Mapped[str] = mapped_column(String(200))
    start_time: Mapped[str] = mapped_column(String(10))  # "18:00" (simple)
    capacity: Mapped[int] = mapped_column(Integer, default=0)
    min_party_size: Mapped[int] = mapped_column(Integer, default=1)
    max_party_size: Mapped[int | None] = mapped_column(Integer, nullable=True)

    price_aed: Mapped[int] = mapped_column(Integer)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    activity: Mapped["Activity"] = relationship(back_populates="variations")


class ActivityImage(Base):
    __tablename__ = "activity_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)

    url: Mapped[str] = mapped_column(Text)
    alt_text: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    activity: Mapped["Activity"] = relationship(back_populates="images")


class ActivityPolicy(Base):
    __tablename__ = "activity_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)

    policy_type: Mapped[str] = mapped_column(String(30))  # CANCELLATION | RESCHEDULE
    policy_text: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    activity: Mapped["Activity"] = relationship(back_populates="policies")


# -------------------------
# Conversations + events
# -------------------------
class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)  # conversation_id
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_active_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    events: Mapped[list["ConversationEvent"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    memory: Mapped[list["ConversationMemory"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class ConversationEvent(Base):
    __tablename__ = "conversation_events"
    __table_args__ = (
        UniqueConstraint(
            "conversation_id",
            "turn_id",
            "role",
            name="uq_conv_events_conversation_turn_role",
        ),
        Index("ix_conv_events_conversation_created", "conversation_id", "created_at"),
        Index("ix_conv_events_conversation_turn", "conversation_id", "turn_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)

    turn_id: Mapped[str] = mapped_column(String(80))  # idempotency key for aggregated turn
    role: Mapped[str] = mapped_column(String(20))     # USER | ASSISTANT | SUPERVISOR | SYSTEM
    content: Mapped[str] = mapped_column(Text)

    ticket_id: Mapped[str | None] = mapped_column(String(40), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="events")


class ConversationMemory(Base):
    __tablename__ = "conversation_memory"
    __table_args__ = (
        UniqueConstraint("conversation_id", "key", name="uq_conv_memory_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)

    key: Mapped[str] = mapped_column(String(80))
    value: Mapped[str] = mapped_column(Text)

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="memory")


# -------------------------
# Booking + escalation flow
# -------------------------
class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)

    activity_id: Mapped[int] = mapped_column(ForeignKey("activities.id"), index=True)
    variation_id: Mapped[int | None] = mapped_column(
        ForeignKey("activity_variations.id"), nullable=True
    )

    party_size: Mapped[int] = mapped_column(Integer)
    requested_date: Mapped[str] = mapped_column(String(10))  # "YYYY-MM-DD"
    requested_time: Mapped[str] = mapped_column(String(10))  # "HH:MM"
    status: Mapped[str] = mapped_column(String(20), default="PENDING")

    customer_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    customer_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    special_requests: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Escalation(Base):
    __tablename__ = "escalations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)

    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), nullable=True, index=True)

    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="OPEN")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    replies: Mapped[list["SupervisorReply"]] = relationship(
        back_populates="escalation", cascade="all, delete-orphan"
    )


class SupervisorReply(Base):
    __tablename__ = "supervisor_replies"
    __table_args__ = (
        UniqueConstraint("provider_message_id", name="uq_supervisor_provider_msg_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    escalation_id: Mapped[int] = mapped_column(ForeignKey("escalations.id"), index=True)

    ticket_id: Mapped[str] = mapped_column(String(40), index=True)
    from_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    subject: Mapped[str | None] = mapped_column(String(300), nullable=True)
    body_text: Mapped[str] = mapped_column(Text)

    provider_message_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    escalation: Mapped["Escalation"] = relationship(back_populates="replies")