// src/App.jsx
// =============
// App shell: status strip (always visible) + two tabs, Chat and
// Dashboard. Kept deliberately simple -- no router dependency needed
// for two views.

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
        <button className={tab === "chat" ? "tab tab--active" : "tab"} onClick={() => setTab("chat")}>
          chat
        </button>
        <button
          className={tab === "dashboard" ? "tab tab--active" : "tab"}
          onClick={() => setTab("dashboard")}
        >
          benchmark dashboard
        </button>
      </nav>

      <main className="app__content">
        {tab === "chat" ? <ChatView /> : <DashboardView />}
      </main>
    </div>
  );
}
