import os
import json
import uuid
from typing import Optional, List, Dict, Any

import httpx
from fastapi import FastAPI, Form, HTTPException, Query  # ✅ added Query
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from backend.conversation import ConversationHandler

from database.db import AsyncSessionLocal
from database import repositories as repo

# -----------------------------
# Config
# -----------------------------
ADK_BASE_URL = os.getenv("ADK_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
ADK_APP_NAME = os.getenv("ADK_APP_NAME", "agents")
DEFAULT_USER_ID = os.getenv("ADK_USER_ID", "user")
conv_handler = ConversationHandler(buffer_ms=350)
app = FastAPI()

# CORS for your Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------
# Models
# -----------------------------
class CreateSessionResponse(BaseModel):
    session_id: str
    conversation_id: str  # ✅ add this so frontend can poll


class ChatRequest(BaseModel):
    session_id: str
    message: str
    user_id: str = DEFAULT_USER_ID
    message_id: Optional[str] = None  # NEW


class ChatResponse(BaseModel):
    text: str
    images: List[str]


# -----------------------------
# Helpers: ADK API calls
# -----------------------------
async def adk_ensure_session(user_id: str, session_id: str) -> None:
    """
    Creates an ADK session if it doesn't exist.
    ADK returns 409 if it already exists → treat as OK.
    """
    url = f"{ADK_BASE_URL}/apps/{ADK_APP_NAME}/users/{user_id}/sessions/{session_id}"
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(url)
        if r.status_code == 409:
            return
        r.raise_for_status()


async def _adk_stream_sse(url: str, headers: dict, payload: dict) -> Optional[str]:
    """
    Stream /run_sse and return the LAST non-empty text seen in content.parts[].text
    """
    last_text: Optional[str] = None

    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("POST", url, headers=headers, json=payload) as resp:
            resp.raise_for_status()

            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue

                raw = line.removeprefix("data: ").strip()
                try:
                    evt = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                content = evt.get("content") or {}
                parts = content.get("parts") or []
                for p in parts:
                    if not isinstance(p, dict):
                        continue
                    t = p.get("text")
                    if isinstance(t, str) and t.strip():
                        last_text = t

    return last_text


async def adk_run_sse_get_final_text(user_id: str, session_id: str, message: str) -> Optional[str]:
    """
    Calls ADK /run_sse and returns the LAST text chunk emitted.

    ADK payload schema can differ:
    - Some accept 'new_message' structured parts
    - Some accept 'message' plain string
    We'll try structured first, then fallback.
    """
    url = f"{ADK_BASE_URL}/run_sse"
    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "Accept": "text/event-stream",
    }

    payload_structured = {
        "session_id": session_id,
        "app_name": ADK_APP_NAME,
        "user_id": user_id,
        "new_message": {
            "role": "user",
            "parts": [{"text": message}],
        },
    }

    payload_simple = {
        "session_id": session_id,
        "app_name": ADK_APP_NAME,
        "user_id": user_id,
        "message": message,
    }

    try:
        return await _adk_stream_sse(url, headers, payload_structured)
    except httpx.HTTPStatusError as e:
        try:
            return await _adk_stream_sse(url, headers, payload_simple)
        except Exception:
            raise e


# -----------------------------
# Normalization (FIXED)
# -----------------------------
def _extract_first_json_object(s: str) -> Optional[dict]:
    """
    Extracts a JSON object from:
      - raw JSON
      - ```json ... ``` fenced code blocks
      - text that contains a JSON object somewhere inside

    Returns dict or None.
    """
    if not s:
        return None

    s = s.strip()

    # Strip markdown code fences if present
    if s.startswith("```"):
        # remove first line ``` or ```json
        first_nl = s.find("\n")
        if first_nl != -1:
            s = s[first_nl + 1 :]
        # remove trailing ```
        if s.strip().endswith("```"):
            s = s.strip()[:-3].strip()

    # Direct parse
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass

    # Find first balanced {...}
    start = s.find("{")
    if start == -1:
        return None

    depth = 0
    for i in range(start, len(s)):
        ch = s[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                candidate = s[start : i + 1]
                try:
                    obj = json.loads(candidate)
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None

    return None


def normalize_to_ui_contract(last_text: Optional[str]) -> Dict[str, Any]:
    """
    Ensures we ALWAYS return: {"text": "...", "images": []}

    Works for:
      - plain text replies
      - fenced ```json {..} ``` replies (your tool results)
    """
    if not last_text:
        return {"text": "Sorry, I couldn't generate a response.", "images": []}

    raw = last_text.strip()

    obj = _extract_first_json_object(raw)
    if obj and "text" in obj:
        text = str(obj.get("text") or "").strip()
        images = obj.get("images") or []
        if not isinstance(images, list):
            images = []
        images = [str(x) for x in images]
        return {"text": text if text else " ", "images": images}

    # Fallback: keep plain text
    return {"text": last_text, "images": []}


# -----------------------------
# Health
# -----------------------------
@app.get("/health")
def health():
    return {
        "ok": True,
        "adk_base_url": ADK_BASE_URL,
        "adk_app_name": ADK_APP_NAME,
        "backend_version": "v4-fenced-json-normalizer",
    }


# -----------------------------
# Chat API
# -----------------------------
@app.post("/api/session", response_model=CreateSessionResponse)
async def create_session():
    session_id = f"session_{uuid.uuid4().hex[:12]}"
    await adk_ensure_session(user_id=DEFAULT_USER_ID, session_id=session_id)

    # ✅ simplest: treat conversation_id == session_id everywhere
    conversation_id = session_id

    return CreateSessionResponse(session_id=session_id, conversation_id=conversation_id)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    await adk_ensure_session(user_id=req.user_id, session_id=req.session_id)

    msg_id = req.message_id or f"msg_{uuid.uuid4().hex[:12]}"

    turn = await conv_handler.submit_and_wait_turn(
        user_id=req.user_id,
        session_id=req.session_id,
        message_text=req.message,
        message_id=msg_id,
    )

    # idempotent duplicate -> no-op response
    if turn is None:
        return ChatResponse(text=" ", images=[])

    meta = (
        f"[CONTEXT]"
        f" conversation_id={turn.session_id}"
        f" session_id={turn.session_id}"
        f" turn_id={turn.turn_id}"
        f" message_ids={','.join(turn.message_ids)}"
    )

    agent_input = f"{meta}\n{turn.text}"

    last_text = await adk_run_sse_get_final_text(
        user_id=req.user_id,
        session_id=req.session_id,
        message=agent_input,
    )

    payload = normalize_to_ui_contract(last_text)
    return ChatResponse(**payload)


# -----------------------------
# Supervisor endpoints
# -----------------------------
@app.get("/supervisor/respond", response_class=HTMLResponse)
async def supervisor_reply_form(ticket_id: str):
    return f"""
    <html>
      <body style="font-family: Arial; max-width: 720px; margin: 40px auto;">
        <h2>Supervisor Reply</h2>
        <p><b>Ticket ID:</b> {ticket_id}</p>
        <form method="post" action="/supervisor/respond">
          <input type="hidden" name="ticket_id" value="{ticket_id}" />
          <label>Reply message:</label><br/>
          <textarea name="message" rows="8" cols="80" required></textarea><br/><br/>
          <label>Your email (optional):</label><br/>
          <input name="from_email" type="text" style="width: 400px;" /><br/><br/>
          <button type="submit">Send Reply</button>
        </form>
      </body>
    </html>
    """


@app.post("/supervisor/respond", response_class=HTMLResponse)
async def supervisor_reply_submit(
    ticket_id: str = Form(...),
    message: str = Form(...),
    from_email: str = Form(None),
):
    async with AsyncSessionLocal() as session:
        async with session.begin():
            esc = await repo.get_escalation_by_ticket_id(session, ticket_id)
            if not esc:
                raise HTTPException(status_code=404, detail="Unknown ticket_id")

            await repo.add_supervisor_reply(
                session,
                escalation_id=esc.id,
                ticket_id=ticket_id,
                body_text=message,
                from_email=from_email,
                subject=f"Supervisor reply for {ticket_id}",
                provider_message_id=None,
            )

            # ✅ this is the "injection" into the chat stream
            await repo.append_conversation_event(
                session,
                conversation_id=esc.conversation_id,
                turn_id=f"supervisor_reply:{ticket_id}",
                role="SUPERVISOR",
                content=message,
                ticket_id=ticket_id,
            )

    return f"""
    <html>
      <body style="font-family: Arial; max-width: 720px; margin: 40px auto;">
        <h2>✅ Reply submitted</h2>
        <p>Your reply has been saved and injected into the conversation.</p>
        <p><b>Ticket:</b> {ticket_id}</p>
      </body>
    </html>
    """


# -----------------------------
# Polling endpoint for frontend
# -----------------------------
@app.get("/api/conversation/{conversation_id}/events")
async def get_conversation_events(conversation_id: str, after_id: int = Query(0)):
    async with AsyncSessionLocal() as session:
        events = await repo.get_conversation_events_after_id(
            session=session,
            conversation_id=conversation_id,
            after_id=after_id,
        )
    return {"events": events}