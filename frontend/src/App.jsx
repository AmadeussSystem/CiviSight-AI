import React, { useEffect, useState, useCallback } from "react";
import { api } from "./api.js";
import Login from "./components/Login.jsx";
import KpiSummary from "./components/KpiSummary.jsx";
import ViolationQueue from "./components/ViolationQueue.jsx";
import EvidenceReviewPanel from "./components/EvidenceReviewPanel.jsx";
import StreamStarter from "./components/StreamStarter.jsx";

export default function App() {
  const [role, setRole] = useState(localStorage.getItem("civisight_role") || null);
  const [violations, setViolations] = useState([]);
  const [selectedId, setSelectedId] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const res = await api.listViolations();
      setViolations(res);
    } catch {
      /* not authenticated yet, or backend offline */
    }
  }, []);

  useEffect(() => {
    if (!role) return;
    refresh();
    const interval = setInterval(refresh, 4000); // near-real-time alert polling
    return () => clearInterval(interval);
  }, [role, refresh]);

  if (!role) {
    return <Login onLogin={setRole} />;
  }

  const selected = violations.find((v) => v.event_id === selectedId) || null;

  function handleLogout() {
    localStorage.removeItem("civisight_token");
    localStorage.removeItem("civisight_role");
    setRole(null);
  }

  return (
    <div className="app-shell">
      <div className="topbar">
        <h1>CiviSight AI — Operator Dashboard</h1>
        <div>
          <span style={{ marginRight: 16, color: "var(--muted)", fontSize: 13 }}>Role: {role}</span>
          <button className="secondary" onClick={handleLogout}>Sign out</button>
        </div>
      </div>

      <div className="layout">
        <div className="panel">
          <h2>Live Stream Status & KPIs</h2>
          {(role === "operator" || role === "admin") && <StreamStarter onStarted={refresh} />}
          <KpiSummary violations={violations} />
          <h2>Flagged Violations Queue</h2>
          <ViolationQueue violations={violations} selectedId={selectedId} onSelect={setSelectedId} />
        </div>

        <div className="panel">
          <h2>Evidence & Challan-Ready Review</h2>
          <EvidenceReviewPanel violation={selected} onUpdated={refresh} />
        </div>
      </div>
    </div>
  );
}
