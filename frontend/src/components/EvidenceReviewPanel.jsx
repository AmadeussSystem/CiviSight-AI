import React, { useEffect, useState } from "react";
import { api, evidencePreviewUrl } from "../api.js";

/**
 * View (3) from report section 4.3: "Evidence & Challan-Ready Review Panel
 * displaying the timestamped frame/clip, camera ID, rule triggered, OCR
 * plate text with confidence score, and Verify/Reject controls." Implements
 * UC-03 (Operator Reviews & Verifies Flagged Violation).
 */
export default function EvidenceReviewPanel({ violation, onUpdated }) {
  const [plateDraft, setPlateDraft] = useState(violation?.evidence?.plate_text || "");
  const [preparedChallanRef, setPreparedChallanRef] = useState(violation?.evidence?.challan_ref || "");
  const [imgError, setImgError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    setPlateDraft(violation?.evidence?.plate_text || "");
    setPreparedChallanRef(violation?.evidence?.challan_ref || "");
    setImgError(false);
    setMessage("");
  }, [violation?.event_id]);

  useEffect(() => {
    setImgError(false);
  }, [violation?.evidence?.media_path]);

  useEffect(() => {
    if (violation?.evidence?.challan_ref) {
      setPreparedChallanRef(violation.evidence.challan_ref);
    }
  }, [violation?.evidence?.challan_ref]);

  if (!violation) {
    return <p style={{ color: "var(--muted)" }}>Select a flagged event to review its evidence.</p>;
  }

  const evidence = violation.evidence;

  async function handleReview(status) {
    setBusy(true);
    setMessage("");
    try {
      await api.reviewViolation(violation.event_id, {
        review_status: status,
        corrected_plate_text: plateDraft || undefined,
      });
      setMessage(`Marked as ${status}.`);
      onUpdated?.();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handlePrepareChallan() {
    setBusy(true);
    setMessage("");
    try {
      const res = await api.prepareChallan(violation.event_id);
      setPreparedChallanRef(res.challan_ref);
      setMessage(`Challan-ready record: ${res.challan_ref}`);
      onUpdated?.();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadPdf() {
    setBusy(true);
    setMessage("");
    try {
      const blob = await api.downloadChallanPdf(violation.event_id);
      const url = URL.createObjectURL(blob);
      const refName = preparedChallanRef || evidence?.challan_ref || violation.event_id;
      const win = window.open(url, "_blank", "noopener,noreferrer");
      if (!win) {
        const a = document.createElement("a");
        a.href = url;
        a.download = `${refName}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="evidence-panel">
      {evidence?.media_path && !imgError && (
        <img
          key={`${violation.event_id}:${evidence.media_path}`}
          src={evidencePreviewUrl(evidence.media_path)}
          alt="Captured evidence frame"
          onError={() => setImgError(true)}
        />
      )}
      {evidence?.media_path && imgError && (
        <p style={{ fontSize: 12, color: "var(--muted)", marginBottom: 10 }}>
          Evidence snapshot unavailable ({evidence.media_path}).
        </p>
      )}

      <div className="field-row"><span>Camera</span><b>{violation.camera_id}</b></div>
      <div className="field-row"><span>Rule triggered</span><b>{violation.violation_type}</b></div>
      <div className="field-row"><span>Vehicle track</span><b>#{violation.vehicle_track_id} ({violation.object_class})</b></div>
      <div className="field-row"><span>Detection confidence</span><b>{(violation.detection_conf * 100).toFixed(1)}%</b></div>
      <div className="field-row"><span>Timestamp</span><b>{new Date(violation.event_timestamp).toLocaleString()}</b></div>
      <div className="field-row">
        <span>OCR confidence</span>
        <b>{evidence?.ocr_confidence != null ? `${(evidence.ocr_confidence * 100).toFixed(1)}%` : "—"}</b>
      </div>

      <div style={{ margin: "12px 0" }}>
        <label style={{ fontSize: 12, color: "var(--muted)" }}>Plate text (editable)</label>
        <input
          style={{ width: "100%", padding: 8, borderRadius: 6, border: "1px solid var(--border)",
            background: "var(--bg)", color: "var(--text)" }}
          value={plateDraft}
          onChange={(e) => setPlateDraft(e.target.value.toUpperCase())}
          placeholder="Low confidence — enter manually"
        />
      </div>

      <div>
        <button onClick={() => handleReview("verified")} disabled={busy}>Verify</button>
        <button className="reject" onClick={() => handleReview("rejected")} disabled={busy}>Reject</button>
        <button className="secondary" onClick={handlePrepareChallan} disabled={busy}>
          Prepare Challan
        </button>
        {(preparedChallanRef || evidence?.challan_ref) && (
          <button className="secondary" onClick={handleDownloadPdf} disabled={busy}>
            Download Challan PDF
          </button>
        )}
      </div>

      {message && <p style={{ marginTop: 10, fontSize: 13 }}>{message}</p>}
    </div>
  );
}
