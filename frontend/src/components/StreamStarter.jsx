import React, { useState } from "react";
import { api } from "../api.js";

export default function StreamStarter({ onStarted }) {
  const [cameraId, setCameraId] = useState("CAM-01");
  const [source, setSource] = useState("data/sample_videos/demo_traffic.mp4");
  const [zone, setZone] = useState("Main Intersection");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function handleStart() {
    setBusy(true);
    setMessage("");
    try {
      await api.startStream({ camera_id: cameraId, stream_source: source, location_zone: zone });
      setMessage("Stream starting — the violation queue will populate as events are confirmed.");
      onStarted?.();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ marginBottom: 16 }}>
      <div className="field-row">
        <input
          style={{ flex: 1, marginRight: 8, padding: 6, borderRadius: 6, border: "1px solid var(--border)",
            background: "var(--bg)", color: "var(--text)" }}
          value={cameraId}
          onChange={(e) => setCameraId(e.target.value)}
          placeholder="Camera ID"
        />
        <input
          style={{ flex: 2, marginRight: 8, padding: 6, borderRadius: 6, border: "1px solid var(--border)",
            background: "var(--bg)", color: "var(--text)" }}
          value={source}
          onChange={(e) => setSource(e.target.value)}
          placeholder="Video file path or RTSP URL"
        />
        <button onClick={handleStart} disabled={busy}>{busy ? "Starting..." : "Start Stream"}</button>
      </div>
      {message && <p style={{ fontSize: 12, color: "var(--muted)" }}>{message}</p>}
    </div>
  );
}
