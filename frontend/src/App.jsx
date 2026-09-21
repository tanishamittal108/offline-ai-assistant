import { useState } from "react";
import StatusStrip from "./components/StatusStrip";
import ChatView from "./components/ChatView";
import DashboardView from "./components/DashboardView";
import "./App.css";

export default function App() {
  const [tab, setTab] = useState("chat");

  return (
    <div className="app">
      <StatusStrip />

      <nav className="tabs">
        <button
          className={`tab ${tab === "chat" ? "tab--active" : ""}`}
          onClick={() => setTab("chat")}
        >
          Chat
        </button>
        <button
          className={`tab ${tab === "dashboard" ? "tab--active" : ""}`}
          onClick={() => setTab("dashboard")}
        >
          Benchmark Dashboard
        </button>
      </nav>

      <main className="app__content">
        {tab === "chat" ? <ChatView /> : <DashboardView />}
      </main>
    </div>
  );
}