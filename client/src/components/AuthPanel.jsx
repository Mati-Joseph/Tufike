import { useState } from "react";
import { useAuth } from "../context/useAuth";

export default function AuthPanel({ onAuthenticated }) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [privacyConsent, setPrivacyConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (mode === "register" && !privacyConsent) {
      setError(
        "Please accept the privacy policy consent checkbox to register.",
      );
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({
          email,
          full_name: fullName,
          password,
          privacy_consent: privacyConsent,
        });
      }
      if (onAuthenticated) onAuthenticated();
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="auth-panel-heading" className="detail-card">
      <div className="detail-header">
        <h2 id="auth-panel-heading">
          {mode === "login" ? "Sign in to Tufike" : "Create a Tufike account"}
        </h2>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => {
            setError("");
            setMode((m) => (m === "login" ? "register" : "login"));
          }}
        >
          {mode === "login"
            ? "Need an account? Register"
            : "Have an account? Sign in"}
        </button>
      </div>

      {error && (
        <div role="alert" className="state-box state-error">
          <p>{error}</p>
        </div>
      )}

      <form onSubmit={handleSubmit} className="auth-form">
        {mode === "register" && (
          <div className="field">
            <label htmlFor="auth-fullname">Full Name</label>
            <input
              id="auth-fullname"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </div>
        )}

        <div className="field">
          <label htmlFor="auth-email">Email</label>
          <input
            id="auth-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        <div className="field">
          <label htmlFor="auth-password">Password</label>
          <input
            id="auth-password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        {mode === "register" && (
          <label className="consent-row">
            <input
              type="checkbox"
              checked={privacyConsent}
              onChange={(e) => setPrivacyConsent(e.target.checked)}
              required
            />
            <span>
              I consent to Tufike processing my account details in line with the
              Privacy Policy (Kenya Data Protection Act, 2019).
            </span>
          </label>
        )}

        <button type="submit" className="btn-primary" disabled={submitting}>
          {submitting
            ? "Please wait…"
            : mode === "login"
              ? "Sign in"
              : "Register"}
        </button>
      </form>
    </section>
  );
}
