from __future__ import annotations

import asyncio
from typing import Dict, Optional, Tuple, List

from .models import BufferedMessage, Turn, now_ms, new_turn_id


class ConversationHandler:
    """
    Infra layer:
    - Buffers messages per (user_id, session_id) for buffer_ms
    - Merges buffered messages into one Turn
    - Guarantees ordering with per-session locks
    - Guarantees idempotency via message_id
    """

    def __init__(self, buffer_ms: int = 350, max_buffered: int = 20):
        self.buffer_ms = buffer_ms
        self.max_buffered = max_buffered

        # key = (user_id, session_id)
        self._buffers: Dict[Tuple[str, str], List[BufferedMessage]] = {}

        # seen message ids per session for idempotency
        self._seen_ids: Dict[Tuple[str, str], set[str]] = {}

        # per-session locks to preserve ordering
        self._locks: Dict[Tuple[str, str], asyncio.Lock] = {}

        # a "flush task" per session so multiple posts share same timer
        self._flush_tasks: Dict[Tuple[str, str], asyncio.Task] = {}

        # futures waiting for the current batch/turn to flush
        self._waiters: Dict[Tuple[str, str], List[asyncio.Future]] = {}

    def _lock_for(self, key: Tuple[str, str]) -> asyncio.Lock:
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]

    async def submit_and_wait_turn(
        self,
        user_id: str,
        session_id: str,
        message_text: str,
        message_id: str,
    ) -> Optional[Turn]:
        """
        Submit a message and wait until the buffer window closes,
        then return the merged Turn.

        Returns None if message_id was already processed (idempotent duplicate).
        """
        key = (user_id, session_id)

        # Ordering: serialize submissions per session
        lock = self._lock_for(key)
        async with lock:
            seen = self._seen_ids.setdefault(key, set())
            if message_id in seen:
                return None  # duplicate, ignore
            seen.add(message_id)

            buf = self._buffers.setdefault(key, [])
            if len(buf) >= self.max_buffered:
                # prevent unbounded growth (guardrail)
                buf.pop(0)

            buf.append(
                BufferedMessage(
                    message_id=message_id,
                    text=message_text,
                    received_at_ms=now_ms(),
                )
            )

            fut = asyncio.get_event_loop().create_future()
            self._waiters.setdefault(key, []).append(fut)

            # Start (or restart) a flush timer task
            if key in self._flush_tasks and not self._flush_tasks[key].done():
                # Cancel and restart to extend window with latest message (true "aggregation")
                self._flush_tasks[key].cancel()

            self._flush_tasks[key] = asyncio.create_task(self._flush_after_window(key))

        # Wait outside the lock
        return await fut

    async def _flush_after_window(self, key: Tuple[str, str]) -> None:
        try:
            await asyncio.sleep(self.buffer_ms / 1000.0)
        except asyncio.CancelledError:
            return

        # Flush under the per-session lock to guarantee ordering
        lock = self._lock_for(key)
        async with lock:
            buf = self._buffers.get(key, [])
            waiters = self._waiters.get(key, [])

            if not buf:
                # complete waiters with None (should be rare)
                for w in waiters:
                    if not w.done():
                        w.set_result(None)
                self._waiters[key] = []
                return

            # Merge
            merged_text = "\n".join([m.text.strip() for m in buf if m.text and m.text.strip()]).strip()
            ids = [m.message_id for m in buf]
            first_ts = buf[0].received_at_ms
            last_ts = buf[-1].received_at_ms

            user_id, session_id = key
            turn = Turn(
                turn_id=new_turn_id(),
                session_id=session_id,
                user_id=user_id,
                created_at_ms=now_ms(),
                message_ids=ids,
                text=merged_text if merged_text else " ",
                first_received_at_ms=first_ts,
                last_received_at_ms=last_ts,
            )

            # Clear buffer + waiters
            self._buffers[key] = []
            self._waiters[key] = []

            # Wake everyone waiting for this batch with the same Turn
            for w in waiters:
                if not w.done():
                    w.set_result(turn)