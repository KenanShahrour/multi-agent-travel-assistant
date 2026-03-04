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
  // expected: { session_id, conversation_id }
  return res.json();
}

async function apiChat(sessionId, message, messageId) {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      user_id: "user",
      message_id: messageId,
    }),
  });
  if (!res.ok) throw new Error("Chat request failed");
  return res.json(); // { text, images }
}

async function apiPollEvents(conversationId, afterId) {
  const res = await fetch(
    `${API_BASE}/api/conversation/${encodeURIComponent(
      conversationId
    )}/events?after_id=${afterId}`
  );
  if (!res.ok) throw new Error("Events poll failed");
  return res.json(); // { events: [...] }
}

export default function App() {
  const [sessionId, setSessionId] = useState(null);
  const [conversationId, setConversationId] = useState(null);
  const [connecting, setConnecting] = useState(true);

  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);

  const bottomRef = useRef(null);

  // last seen conversation_event id from backend
  const lastEventIdRef = useRef(0);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        setConnecting(true);
        const data = await apiCreateSession();
        const { session_id, conversation_id } = data || {};

        if (!session_id) throw new Error("Session response missing session_id");
        if (!conversation_id) throw new Error("Session response missing conversation_id");

        if (mounted) {
          setSessionId(session_id);
          setConversationId(conversation_id);
          lastEventIdRef.current = 0;
        }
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

  // ---- POLLING: fetch supervisor events and inject into chat ----
  useEffect(() => {
    if (!conversationId) return;

    let cancelled = false;
    let timer = null;

    const pollOnce = async () => {
      const data = await apiPollEvents(conversationId, lastEventIdRef.current);
      const events = Array.isArray(data?.events) ? data.events : [];

      if (events.length > 0) {
        // advance cursor robustly (max id)
        const maxId = events.reduce(
          (m, e) => (typeof e?.id === "number" ? Math.max(m, e.id) : m),
          lastEventIdRef.current
        );
        lastEventIdRef.current = maxId;

        // Inject SUPERVISOR events (and optionally SYSTEM ones)
        const injected = events
          .filter((e) => e && typeof e.id === "number")
          .filter((e) => e.role === "SUPERVISOR"); // keep strict for now

        if (injected.length > 0) {
          setMessages((prev) => {
            const existingEventIds = new Set(
              prev.map((m) => m.event_id).filter((x) => typeof x === "number")
            );

            const newMsgs = injected
              .filter((e) => !existingEventIds.has(e.id))
              .map((e) => ({
                id: `evt_${e.id}`,
                event_id: e.id,
                role: e.role, // SUPERVISOR
                text: String(e.content ?? ""),
                images: [],
                ticket_id: e.ticket_id ?? null,
              }));

            return newMsgs.length ? [...prev, ...newMsgs] : prev;
          });
        }
      }
    };

    const loop = async () => {
      try {
        await pollOnce();
      } catch (e) {
        // silent: polling errors are OK during dev
        // console.error(e);
      } finally {
        if (!cancelled) timer = setTimeout(loop, 1200);
      }
    };

    loop();

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [conversationId]);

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

  const pollNow = async () => {
    if (!conversationId) return;
    try {
      await apiPollEvents(conversationId, lastEventIdRef.current);
      // If you want to see it in devtools:
      // console.log("Polled OK", conversationId, lastEventIdRef.current);
    } catch (e) {
      console.error("Poll now failed:", e);
    }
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
              {conversationId ? ` • conv: ${conversationId}` : ""}
            </div>
          </div>

          <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
            <button className="icon-btn" type="button" title="Poll now" onClick={pollNow}>
              ↻
            </button>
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