/**
 * Thin fetch wrapper for the CiviSight AI FastAPI backend.
 * Matches the endpoints in Appendix B of the project report.
 *
 * Uses VITE_API_BASE_URL when built for standalone hosting (e.g. Vercel -> HF Spaces),
 * falling back to "/api" for local Vite dev proxy and Docker nginx proxy.
 */
const _rawBase = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
const BASE_URL = _rawBase ? (_rawBase.endsWith("/api") ? _rawBase : `${_rawBase}/api`) : "/api";

export function evidencePreviewUrl(mediaPath) {
  return `${BASE_URL}/evidence-preview?path=${encodeURIComponent(mediaPath)}`;
}

function authHeaders() {
  const token = localStorage.getItem("civisight_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  login: (email, password) =>
    request("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),

  startStream: (payload) => request("/streams/start", { method: "POST", body: JSON.stringify(payload) }),
  streamStatus: () => request("/streams/status"),

  listViolations: (filters = {}) => {
    const qs = new URLSearchParams(filters).toString();
    return request(`/violations${qs ? `?${qs}` : ""}`);
  },
  getViolation: (eventId) => request(`/violations/${eventId}`),
  reviewViolation: (eventId, payload) =>
    request(`/violations/${eventId}/review`, { method: "PATCH", body: JSON.stringify(payload) }),

  prepareChallan: (eventId) => request(`/challans/prepare/${eventId}`, { method: "POST" }),

  downloadChallanPdf: async (eventId) => {
    const res = await fetch(`${BASE_URL}/challans/${eventId}/pdf`, {
      headers: { ...authHeaders() },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `Request failed: ${res.status}`);
    }
    return res.blob();
  },

  recentAlerts: () => request("/alerts/recent"),
};
