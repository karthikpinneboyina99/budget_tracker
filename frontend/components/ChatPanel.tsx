"use client";
import { useState, useEffect, useRef } from "react";
import { MessageSquare, X, Send, Trash2, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

type Message = { id: number; role: string; content: string; created_at: string };

const SUGGESTIONS = [
  "How much did I spend on food last month?",
  "Am I over budget in any category?",
  "What are my top 3 expenses?",
];

export function ChatPanel() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open && !loaded) {
      api.chat.history(20).then((msgs) => { setMessages(msgs); setLoaded(true); }).catch(() => setLoaded(true));
    }
    if (open) setTimeout(() => inputRef.current?.focus(), 50);
  }, [open, loaded]);

  useEffect(() => {
    if (open) bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, open]);

  const send = async () => {
    const text = input.trim();
    if (!text || sending) return;
    setInput("");
    setSending(true);
    try {
      const reply = await api.chat.send(text);
      setMessages((ms) => [...ms, reply.user_message, reply.assistant_reply]);
    } catch {
      setMessages((ms) => [...ms,
        { id: Date.now(), role: "user", content: text, created_at: new Date().toISOString() },
        { id: Date.now() + 1, role: "assistant", content: "Couldn't reach the AI — check your API key.", created_at: new Date().toISOString() },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      {/* FAB */}
      <button
        onClick={() => setOpen((o) => !o)}
        aria-label="Open AI chat"
        style={{
          position: "fixed", bottom: 24, right: 24, zIndex: 50,
          width: 44, height: 44, borderRadius: "50%",
          background: "#8b5cf6", border: "none", cursor: "pointer",
          display: "flex", alignItems: "center", justifyContent: "center",
          boxShadow: "0 4px 12px rgba(139,92,246,0.4)",
          transition: "transform 0.15s, box-shadow 0.15s",
        }}
        onMouseEnter={e => (e.currentTarget.style.transform = "scale(1.05)")}
        onMouseLeave={e => (e.currentTarget.style.transform = "scale(1)")}
      >
        {open ? <X size={18} color="white" /> : <MessageSquare size={18} color="white" />}
      </button>

      {/* Panel */}
      {open && (
        <div style={{
          position: "fixed", bottom: 80, right: 24, zIndex: 50,
          width: 360, height: 500,
          background: "#18181b", border: "1px solid #3f3f46",
          borderRadius: 12, display: "flex", flexDirection: "column",
          boxShadow: "0 20px 60px rgba(0,0,0,0.6)",
        }}>
          {/* Header */}
          <div style={{ padding: "14px 16px", borderBottom: "1px solid #27272a", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <MessageSquare size={14} color="#8b5cf6" />
              <span style={{ fontSize: 13, fontWeight: 600, color: "#fafafa" }}>SpendLens AI</span>
            </div>
            <button
              onClick={async () => { await api.chat.clear(); setMessages([]); }}
              title="Clear history"
              style={{ background: "none", border: "none", cursor: "pointer", color: "#71717a", padding: 4, borderRadius: 4 }}
              onMouseEnter={e => (e.currentTarget.style.color = "#fafafa")}
              onMouseLeave={e => (e.currentTarget.style.color = "#71717a")}
            >
              <Trash2 size={13} />
            </button>
          </div>

          {/* Messages */}
          <div style={{ flex: 1, overflowY: "auto", padding: "16px", display: "flex", flexDirection: "column", gap: 10 }}>
            {messages.length === 0 && (
              <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 12, textAlign: "center" }}>
                <MessageSquare size={28} color="#3f3f46" />
                <p style={{ fontSize: 12, color: "#71717a" }}>Ask about your spending, budgets, or subscriptions.</p>
                <div style={{ display: "flex", flexDirection: "column", gap: 6, width: "100%" }}>
                  {SUGGESTIONS.map((q) => (
                    <button
                      key={q}
                      onClick={() => setInput(q)}
                      style={{
                        background: "#27272a", border: "1px solid #3f3f46", borderRadius: 6,
                        padding: "7px 12px", fontSize: 12, color: "#a1a1aa",
                        cursor: "pointer", textAlign: "left", transition: "background 0.1s",
                      }}
                      onMouseEnter={e => (e.currentTarget.style.background = "#3f3f46")}
                      onMouseLeave={e => (e.currentTarget.style.background = "#27272a")}
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((m) => (
              <div key={m.id} style={{ display: "flex", justifyContent: m.role === "user" ? "flex-end" : "flex-start" }}>
                <div style={{
                  maxWidth: "84%", padding: "9px 12px", borderRadius: 8, fontSize: 13, lineHeight: 1.5,
                  background: m.role === "user" ? "#8b5cf6" : "#27272a",
                  color: "#fafafa",
                }}>
                  {m.content}
                </div>
              </div>
            ))}
            {sending && (
              <div style={{ display: "flex", justifyContent: "flex-start" }}>
                <div style={{ padding: "9px 12px", borderRadius: 8, background: "#27272a" }}>
                  <Loader2 size={13} color="#71717a" className="animate-spin" />
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Input */}
          <div style={{ padding: "12px 16px", borderTop: "1px solid #27272a", display: "flex", gap: 8 }}>
            <input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
              placeholder="Ask about your finances…"
              style={{
                flex: 1, background: "#27272a", border: "1px solid #3f3f46",
                borderRadius: 6, padding: "7px 12px", fontSize: 13, color: "#fafafa",
                outline: "none",
              }}
              onFocus={e => (e.currentTarget.style.borderColor = "#8b5cf6")}
              onBlur={e => (e.currentTarget.style.borderColor = "#3f3f46")}
            />
            <button
              onClick={send}
              disabled={sending || !input.trim()}
              style={{
                width: 36, height: 36, borderRadius: 6, border: "none",
                background: "#8b5cf6", cursor: "pointer", display: "flex",
                alignItems: "center", justifyContent: "center",
                opacity: (!input.trim() || sending) ? 0.4 : 1,
                transition: "opacity 0.12s",
              }}
            >
              {sending ? <Loader2 size={14} color="white" className="animate-spin" /> : <Send size={14} color="white" />}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
