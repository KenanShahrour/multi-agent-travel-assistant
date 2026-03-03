export async function createSession() {
  const res = await fetch("http://127.0.0.1:8000/api/session", {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to create session");
  return res.json(); // { session_id }
}

export async function sendMessage({ sessionId, message }) {
  const res = await fetch("http://127.0.0.1:8000/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      user_id: "user",
    }),
  });
  if (!res.ok) throw new Error("Chat failed");
  return res.json(); // { text, images }
}