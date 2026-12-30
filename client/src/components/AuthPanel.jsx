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
    <section aria-labelledby="auth-panel-heading" className="auth-layout">
      <aside className="auth-context" aria-label="How Tufike helps plan trips">
        <div>
          <p className="auth-context-label">Tufike · Kenya</p>
          <h2 className="auth-context-title">A place. A price. A plan.</h2>
          <p className="auth-context-copy">
            Pick a Kenyan destination, see which fees are confirmed, and plan
            the trip with your group.
          </p>
        </div>
        <ol className="auth-steps">
          <li>
            <span>01</span>
            <span>Find a place</span>
          </li>
          <li>
            <span>02</span>
            <span>Check listed fees</span>
          </li>
          <li>
            <span>03</span>
            <span>Share the plan</span>
          </li>
        </ol>
        <div className="auth-credit">
          <span>Built by Mati</span>
          <a href="mailto:mati.joseph.dev@gmail.com">
            mati.joseph.dev@gmail.com
          </a>
        </div>
      </aside>

      <div className="auth-content">
        <div className="auth-heading">
          <p className="eyebrow">Your Tufike account</p>
          <h2 id="auth-panel-heading">
            {mode === "login" ? "Sign in" : "Create your account"}
          </h2>
          <p>
            {mode === "login"
              ? "Continue planning on Tufike."
              : "Start planning your next trip together."}
          </p>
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
                autoComplete="name"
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
              autoComplete="email"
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
              autoComplete={
                mode === "login" ? "current-password" : "new-password"
              }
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
                I consent to Tufike processing my account details in line with
                the Privacy Policy (Kenya Data Protection Act, 2019).
              </span>
            </label>
          )}

          <button
            type="submit"
            className="btn-primary auth-submit"
            disabled={submitting}
          >
            {submitting
              ? "Please wait…"
              : mode === "login"
                ? "Sign in"
                : "Create account"}
          </button>
        </form>

        <div className="auth-switch">
          <span>
            {mode === "login" ? "New to Tufike?" : "Already have an account?"}
          </span>
          <button
            type="button"
            className="auth-switch-button"
            onClick={() => {
              setError("");
              setMode((m) => (m === "login" ? "register" : "login"));
            }}
          >
            {mode === "login" ? "Create an account" : "Sign in"}
          </button>
        </div>
      </div>
    </section>
  );
}
