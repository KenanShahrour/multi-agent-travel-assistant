import json
import httpx
from typing import Any, Dict, Optional


class ADKClient:
    """
    Minimal client for ADK api_server:
    - create session
    - run_sse and return final assistant JSON payload {text, images}
    """

    def __init__(self, base_url: str, app_name: str):
        self.base_url = base_url.rstrip("/")
        self.app_name = app_name

    async def ensure_session(self, user_id: str, session_id: str) -> Dict[str, Any]:
        # ADK creates session via POST /apps/<app>/users/<user>/sessions/<session>
        url = f"{self.base_url}/apps/{self.app_name}/users/{user_id}/sessions/{session_id}"
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(url)
            r.raise_for_status()
            return r.json()

    async def run_and_get_final_payload(
        self, user_id: str, session_id: str, message: str
    ) -> Dict[str, Any]:
        """
        Calls /run_sse and parses events, returning the last assistant text message.
        Your agents output JSON text like: {"text":"...", "images":[...]}
        """
        url = f"{self.base_url}/run_sse"
        headers = {
            "Content-Type": "application/json; charset=UTF-8",
            "Accept": "text/event-stream",
        }

        data = {
            "session_id": session_id,
            "app_name": self.app_name,
            "user_id": user_id,
            "new_message": {
                "role": "user",
                "parts": [{"text": message}],
            },
        }

        last_text: Optional[str] = None

        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", url, headers=headers, json=data) as resp:
                resp.raise_for_status()

                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    if not line.startswith("data: "):
                        continue

                    raw = line.removeprefix("data: ").strip()
                    try:
                        evt = json.loads(raw)
                    except json.JSONDecodeError:
                        continue

                    # ADK events: we look for content.parts containing text
                    content = evt.get("content")
                    if not content:
                        continue

                    parts = content.get("parts") or []
                    for p in parts:
                        if "text" in p:
                            last_text = p["text"]

        # Convert final text into UI contract
        if not last_text:
            return {"text": "Sorry, I couldn't generate a response.", "images": []}

        try:
            payload = json.loads(last_text)
            # Normalize
            text = str(payload.get("text", ""))
            images = payload.get("images", [])
            if not isinstance(images, list):
                images = []
            images = [str(x) for x in images]
            return {"text": text, "images": images}
        except Exception:
            # If a sub-agent ever returns plain text, wrap it
            return {"text": last_text, "images": []}