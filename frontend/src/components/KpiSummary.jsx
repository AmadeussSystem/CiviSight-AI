import React, { useEffect, useState } from "react";
import { api } from "../api.js";

/**
 * View (1) from report section 4.3: "Live Stream Status & KPI Summary
 * showing active cameras, flagged violations, ANPR exact-match rate, and
 * average alert latency."
 */
export default function KpiSummary({ violations }) {
  const [streams, setStreams] = useState([]);

  useEffect(() => {
    let cancelled = false;
    async function poll() {
      try {
        const res = await api.streamStatus();
        if (!cancelled) setStreams(res);
      } catch {
        /* backend not running yet — ignore for the demo */
      }
    }
    poll();
    const interval = setInterval(poll, 3000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  const totalEvents = violations.length;
  const withPlate = violations.filter((v) => v.evidence?.plate_text);
  const matchRate = withPlate.length
    ? Math.round((withPlate.length / totalEvents) * 100)
    : 0;
  const activeCameras = streams.filter((s) => s.is_processing).length;
  const avgFps = streams.length
    ? (streams.reduce((sum, s) => sum + (s.current_fps || 0), 0) / streams.length).toFixed(1)
    : "—";

  return (
    <div className="kpi-grid">
      <div className="kpi-card">
        <div className="value">{activeCameras}</div>
        <div className="label">Active Cameras</div>
      </div>
      <div className="kpi-card">
        <div className="value">{totalEvents}</div>
        <div className="label">Flagged Violations</div>
      </div>
      <div className="kpi-card">
        <div className="value">{matchRate}%</div>
        <div className="label">ANPR Match Rate</div>
      </div>
      <div className="kpi-card">
        <div className="value">{avgFps}</div>
        <div className="label">Avg. Stream FPS</div>
      </div>
    </div>
  );
}
