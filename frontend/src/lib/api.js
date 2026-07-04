// src/lib/api.js
// ================
// Thin wrapper around the FastAPI backend (api.py). All network calls
// for the frontend go through here, so the rest of the app never deals
// with fetch() directly. Backend is expected at the same origin or at
// the configured API_BASE -- defaults to localhost:8000, matching the
// README's `uvicorn api:app --port 8000` instructions.

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json();
}

export function checkHealth() {
  return request("/health");
}

export function listModels() {
  return request("/models");
}

export function generate({ model, prompt, temperature = 0.7 }) {
  return request("/generate", {
    method: "POST",
    body: JSON.stringify({ model, prompt, temperature }),
  });
}

export function generateStructured({ model, task, temperature = 0.0, max_retries = 1 }) {
  return request("/generate/structured", {
    method: "POST",
    body: JSON.stringify({ model, task, temperature, max_retries }),
  });
}

export { API_BASE };
