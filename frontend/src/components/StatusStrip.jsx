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
      if (health?.ollama_reachable) {
        setStatus("online");
        const m = await listModels();
        setModels(m?.models || []);
      } else {
        setStatus("offline");
        setModels([]);
      }
    } catch {
      setStatus("offline");
      setModels([]);
    } finally {
      setLastChecked(new Date());
    }
  }

  useEffect(() => {
    poll();
    const intervalId = setInterval(poll, POLL_INTERVAL_MS);
    return () => clearInterval(intervalId);
  }, []);

  return (
    <div className="status-strip">
      <div className="status-strip__brand">
        <span className="status-strip__dot" data-state={status} aria-hidden="true" />
        <span className="status-strip__name">Offline AI Assistant</span>
      </div>

      <div className="status-strip__mid">
        <span className="status-strip__label">
          {status === "checking" && "Connecting to local Ollama server..."}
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
        <span className="status-strip__hw-note" title="Local Ollama runtime (100% offline inference)">
          Local Inference Rig
        </span>
        {lastChecked && (
          <span className="status-strip__time">
            Checked {lastChecked.toLocaleTimeString()}
          </span>
        )}
      </div>
    </div>
  );
}