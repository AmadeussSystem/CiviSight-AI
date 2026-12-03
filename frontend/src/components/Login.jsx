import React, { useState } from "react";
import { api } from "../api.js";

export default function Login({ onLogin }) {
  const [email, setEmail] = useState("operator@civisight.ai");
  const [password, setPassword] = useState("operator123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.login(email, password);
      localStorage.setItem("civisight_token", res.access_token);
      localStorage.setItem("civisight_role", res.role);
      onLogin(res.role);
    } catch (err) {
      setError(err.message || "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-shell">
      <form className="login-card" onSubmit={handleSubmit}>
        <h2>CiviSight AI</h2>
        <p style={{ color: "var(--muted)", fontSize: 13 }}>Operator / Reviewer sign-in</p>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" />
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Password"
        />
        {error && <p className="error-text">{error}</p>}
        <button type="submit" disabled={loading} style={{ width: "100%" }}>
          {loading ? "Signing in..." : "Sign in"}
        </button>
        <p style={{ fontSize: 11, color: "var(--muted)", marginTop: 12 }}>
          Demo accounts (after running scripts/init_db.py):<br />
          operator@civisight.ai / operator123<br />
          reviewer@civisight.ai / reviewer123
        </p>
      </form>
    </div>
  );
}
