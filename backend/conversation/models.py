from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional
import time
import uuid


def now_ms() -> int:
    return int(time.time() * 1000)


def new_turn_id() -> str:
    return f"turn_{uuid.uuid4().hex[:12]}"


@dataclass
class BufferedMessage:
    message_id: str           # client-provided idempotency key
    text: str
    received_at_ms: int


@dataclass
class Turn:
    turn_id: str
    session_id: str
    user_id: str
    created_at_ms: int
    message_ids: List[str] = field(default_factory=list)
    text: str = ""
    first_received_at_ms: Optional[int] = None
    last_received_at_ms: Optional[int] = None