import { useEffect, useRef, useState } from "react";
import { generate, generateStructured, listModels } from "../lib/api";

const TEMP_PRESETS = [
  { value: 0.0, label: "0.0 — deterministic" },
  { value: 0.5, label: "0.5 — balanced" },
  { value: 0.7, label: "0.7 — creative" },
];

function MetricPill({ label, value }) {
  if (value === null || value === undefined) return null;
  return (
    <span className="metric-pill">
      <span className="metric-pill__label">{label}</span>
      <span className="metric-pill__value">{value}</span>
    </span>
  );
}

function Message({ msg }) {
  const isUser = msg.role === "user";
  return (
    <div className={`message message--${msg.role}`}>
      <div className="message__role">{isUser ? "you" : msg.model || "assistant"}</div>
      <div className="message__body">
        {msg.error ? (
          <span className="message__error">{msg.error}</span>
        ) : msg.structured ? (
          <pre className="message__json">{JSON.stringify(msg.structured, null, 2)}</pre>
        ) : (
          <span>{msg.text}</span>
        )}
      </div>
      {msg.metrics && (
        <div className="message__metrics">
          <MetricPill label="TTFT" value={msg.metrics.ttft} />
          <MetricPill label="TPS" value={msg.metrics.tps} />
          <MetricPill label="latency" value={msg.metrics.latency} />
          {msg.metrics.attempts && <MetricPill label="attempts" value={msg.metrics.attempts} />}
        </div>
      )}
    </div>
  );
}

export default function ChatView() {
  const [models, setModels] = useState([]);
  const [model, setModel] = useState("");
  const [temperature, setTemperature] = useState(0.7);
  const [structuredMode, setStructuredMode] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef(null);

  useEffect(() => {
    listModels()
      .then((res) => {
        const available = res?.models || [];
        setModels(available);
        if (available.length > 0) setModel(available[0]);
      })
      .catch((err) => {
        console.error("Failed to fetch models:", err);
      });
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function handleSend() {
    const prompt = input.trim();
    if (!prompt || busy || !model) return;

    setMessages((prev) => [...prev, { role: "user", text: prompt }]);
    setInput("");
    setBusy(true);

    try {
      if (structuredMode) {
        const res = await generateStructured({ model, task: prompt, temperature });
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            model,
            structured: res.success ? res.data : { error: res.error },
            error: res.success ? null : `Validation failed after ${res.attempts} attempt(s): ${res.error}`,
            metrics: { attempts: res.attempts },
          },
        ]);
      } else {
        const res = await generate({ model, prompt, temperature });
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            model,
            text: res.text,
            metrics: {
              ttft: res.ttft_seconds ? `${Number(res.ttft_seconds).toFixed(2)}s` : "n/a",
              tps: res.tokens_per_second ? `${Number(res.tokens_per_second).toFixed(1)}/s` : "n/a",
              latency: `${Number(res.total_seconds).toFixed(2)}s`,
            },
          },
        ]);
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", error: err.message || "Request failed" }]);
    } finally {
      setBusy(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="chat-view">
      <div className="chat-controls">
        <label className="control">
          <span className="control__label">model</span>
          <select value={model} onChange={(e) => setModel(e.target.value)} disabled={!models.length}>
            {models.length === 0 && <option value="">no models found</option>}
            {models.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </label>

        <label className="control">
          <span className="control__label">temperature</span>
          <select value={temperature} onChange={(e) => setTemperature(parseFloat(e.target.value))}>
            {TEMP_PRESETS.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>

        <label className="control control--toggle">
          <input
            type="checkbox"
            checked={structuredMode}
            onChange={(e) => setStructuredMode(e.target.checked)}
          />
          <span>structured JSON mode</span>
        </label>
      </div>

      <div className="chat-log" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="chat-log__empty">
            <p>
              Send a prompt to {model || "a model"}. Inference is executed locally via Ollama.
            </p>
            {structuredMode && (
              <p className="chat-log__hint">
                Structured mode enforces Pydantic schema validation with automatic corrective re-prompts on failure.
              </p>
            )}
          </div>
        )}
        {messages.map((msg, i) => (
          <Message key={i} msg={msg} />
        ))}
        {busy && <div className="message message--assistant message--pending">generating...</div>}
      </div>

      <div className="chat-input">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={structuredMode ? "Describe a task to extract structured JSON..." : "Ask something..."}
          rows={2}
        />
        <button onClick={handleSend} disabled={busy || !input.trim() || !model}>
          send
        </button>
      </div>
    </div>
  );
}