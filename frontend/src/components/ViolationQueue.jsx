import React from "react";

/**
 * View (2) from report section 4.3: "Flagged Violations Queue with
 * color-coded status badges (New, Under Review, Verified, Rejected)."
 */
export default function ViolationQueue({ violations, selectedId, onSelect }) {
  if (violations.length === 0) {
    return <p style={{ color: "var(--muted)" }}>No violations flagged yet. Start a stream to begin detection.</p>;
  }

  return (
    <div>
      {violations.map((v) => {
        const status = v.evidence?.review_status || "new";
        return (
          <div
            key={v.event_id}
            className={`violation-row ${v.event_id === selectedId ? "selected" : ""}`}
            onClick={() => onSelect(v.event_id)}
          >
            <div>
              <div>
                <b>{v.violation_type.replace("_", " ")}</b> — {v.object_class} (cam {v.camera_id})
              </div>
              <div style={{ fontSize: 12, color: "var(--muted)" }}>
                {new Date(v.event_timestamp).toLocaleString()} · track #{v.vehicle_track_id} ·{" "}
                {(v.detection_conf * 100).toFixed(0)}% conf.
              </div>
            </div>
            <span className={`badge ${status}`}>{status.replace("_", " ")}</span>
          </div>
        );
      })}
    </div>
  );
}
