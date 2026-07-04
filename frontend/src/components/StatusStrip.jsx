// src/components/StatusStrip.jsx
// =================================
// The page's signature element. This project's real differentiator is
// hardware-awareness (the Mistral 7B / 4GB VRAM story documented in the
// report), so the status strip foregrounds connection + model state
// rather than hiding it behind a settings page -- it's always visible,
// always live, and never decorative.

import { useEffect, useState } from "react";
import { checkHealth, listModels } from "../lib/api";

const POLL_INTERVAL_MS = 15000;

export default function StatusStrip() {
  const [status, setStatus] = useState("checking"); // checking | online | offline
  const [models, setModels] = useState([]);
  const [lastChecked, setLastChecked] = useState(null);

  async function poll() {
    try {
      const health = await checkHealth();
      if (health.ollama_reachable) {
        setStatus("online");
        const m = await listModels();
        setModels(m.models || []);
      } else {
        setStatus("offline");
        setModels([]);
      }
    } catch {
      setStatus("offline");
      setModels([]);
    }
    setLastChecked(new Date());
  }

  useEffect(() => {
    poll();
    const id = setInterval(poll, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="status-strip">
      <div className="status-strip__brand">
        <span className="status-strip__dot" data-state={status} aria-hidden="true" />
        <span className="status-strip__name">offline-ai-assistant</span>
      </div>

      <div className="status-strip__mid">
        <span className="status-strip__label">
          {status === "checking" && "connecting to local Ollama server..."}
          {status === "online" && `${models.length} model${models.length === 1 ? "" : "s"} available`}
          {status === "offline" && "Ollama not reachable on localhost:11434"}
        </span>
        {status === "online" && (
          <span className="status-strip__models">
            {models.map((m) => (
              <code key={m} className="status-strip__model-pill">
                {m}
              </code>
            ))}
          </span>
        )}
      </div>

      <div className="status-strip__meta">
        <span className="status-strip__hw-note" title="This deployment's test hardware has 4GB VRAM; Mistral 7B is excluded from full benchmarking for that reason -- see the dashboard tab.">
          4GB VRAM test rig
        </span>
        {lastChecked && (
          <span className="status-strip__time">
            checked {lastChecked.toLocaleTimeString()}
          </span>
        )}
      </div>
    </div>
  );
}
