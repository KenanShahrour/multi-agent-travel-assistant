import { useEffect, useRef, useState } from "react";
import "./styles.css";

// Backend base URL (FastAPI)
const API_BASE = "http://127.0.0.1:8000";

function makeId(prefix = "msg") {
  if (window.crypto && typeof crypto.randomUUID === "function") {
    return `${prefix}_${crypto.randomUUID()}`;
  }
  return `${prefix}_${Date.now()}_${Math.random().toString(16).slice(2)}`;
}

async function apiCreateSession() {
  const res = await fetch(`${API_BASE}/api/session`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to create session");
  return res.json(); // session_id 
}

async function apiChat(sessionId, message, messageId) {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      user_id: "user",
      message_id: messageId, // fix
    }),
  });
  if (!res.ok) throw new Error("Chat request failed");
  return res.json(); // text, images
}

export default function App() {
  const [sessionId, setSessionId] = useState(null);
  const [connecting, setConnecting] = useState(true);

  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);

  const bottomRef = useRef(null);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        setConnecting(true);
        const { session_id } = await apiCreateSession();
        if (mounted) setSessionId(session_id);
      } catch (e) {
        console.error(e);
      } finally {
        if (mounted) setConnecting(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = async () => {
    const text = input.trim();
    if (!text) return;

    if (!sessionId) {
      setMessages((m) => [
        ...m,
        { role: "SYSTEM", text: "Still connecting… try again in a moment.", images: [] },
      ]);
      return;
    }

    setInput("");

    // user message
    setMessages((m) => [...m, { role: "USER", text, images: [] }]);

    // assistant placeholder
    const assistantId = makeId("assistant");
    setMessages((m) => [
      ...m,
      { id: assistantId, role: "ASSISTANT", text: "", images: [], typing: true },
    ]);

    // per-user-message idempotency key (backend buffering + retries)
    const messageId = makeId("msg");

    try {
      const resp = await apiChat(sessionId, text, messageId);
      const safeText = typeof resp?.text === "string" ? resp.text : "";
      const safeImages = Array.isArray(resp?.images) ? resp.images.map(String) : [];

      setMessages((m) =>
        m.map((msg) =>
          msg.id === assistantId
            ? { ...msg, text: safeText || " ", images: safeImages, typing: false }
            : msg
        )
      );
    } catch (e) {
      console.error(e);
      setMessages((m) =>
        m.map((msg) =>
          msg.id === assistantId
            ? { ...msg, text: "Something went wrong. Please try again.", images: [], typing: false }
            : msg
        )
      );
    }
  };

  const onComposerKeyDown = (e) => {
    // Enter sends, Shift+Enter adds newline
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  const bubbleClass = (role) => {
    if (role === "USER") return "bubble bubble-user";
    if (role === "ASSISTANT") return "bubble bubble-assistant";
    if (role === "SUPERVISOR") return "bubble bubble-supervisor";
    return "bubble bubble-system";
  };

  const rowClass = (role) => {
    if (role === "USER") return "row row-right";
    if (role === "ASSISTANT" || role === "SUPERVISOR") return "row row-left";
    return "row row-system";
  };

  return (
    <div className="wa-shell">
      <div className="wa-app">
        <div className="wa-header">
          <div className="wa-avatar">AO</div>
          <div className="wa-header-text">
            <div className="wa-title">AllOut Concierge</div>
            <div className="wa-subtitle">
              {connecting ? "Connecting..." : sessionId ? "Online" : "Offline"}
            </div>
          </div>
        </div>

        <div className="wa-body">
          {messages.length === 0 && (
            <div className="wa-loading">
              Try: “find activities in Dubai” or “show pictures for desert safari”
            </div>
          )}

          {messages.map((msg, idx) => (
            <div key={msg.id || idx} className={rowClass(msg.role)}>
              <div className={bubbleClass(msg.role)}>
                {msg.images?.length > 0 && (
                  <div className="bubble-images">
                    {msg.images.map((url, i) => (
                      <a key={i} href={url} target="_blank" rel="noreferrer">
                        <img src={url} className="bubble-image" alt="activity" />
                      </a>
                    ))}
                  </div>
                )}

                {msg.typing ? (
                  <div className="bubble-typing">
                    <span className="dots">
                      <span></span>
                      <span></span>
                      <span></span>
                    </span>
                  </div>
                ) : (
                  <div className="bubble-text">{msg.text}</div>
                )}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        <div className="wa-composer">
          <button className="icon-btn" type="button" title="Emoji" onClick={() => {}}>
            🙂
          </button>

          <textarea
            className="composer-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onComposerKeyDown}
            placeholder="Type a message"
            rows={1}
          />

          <button
            className="send-btn"
            type="button"
            onClick={send}
            disabled={connecting || !sessionId}
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}