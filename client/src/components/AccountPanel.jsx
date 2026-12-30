import { useState } from "react";
import { useAuth } from "../context/useAuth";

export default function AccountPanel({ onDeleted }) {
  const { user, deleteAccount } = useAuth();
  const [password, setPassword] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleDelete(e) {
    e.preventDefault();
    setError("");

    if (!confirmed) {
      setError("Please confirm that you want to delete your account.");
      return;
    }

    setSubmitting(true);
    try {
      await deleteAccount(password);
      setPassword("");
      if (onDeleted) onDeleted();
    } catch (err) {
      setError(err.message || "Could not delete account.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="account-heading" className="detail-card">
      <div className="detail-header">
        <h2 id="account-heading">Your account</h2>
      </div>

      <p>
        <strong>{user?.full_name}</strong> · {user?.email}
      </p>
      <p className="subtle-meta">Role: {user?.role || "user"}</p>

      {error && (
        <div role="alert" className="state-box state-error">
          <p>{error}</p>
        </div>
      )}

      <h3>Delete account</h3>
      <p>
        This permanently deletes your account, the trips you own, your guide
        posts and ratings, and your trip memberships. This cannot be undone.
      </p>

      <form onSubmit={handleDelete} className="auth-form">
        <div className="field">
          <label htmlFor="delete-account-password">Password</label>
          <input
            id="delete-account-password"
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        <label className="consent-row">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => setConfirmed(e.target.checked)}
          />
          <span>
            I understand this permanently deletes my account and associated data.
          </span>
        </label>

        <button type="submit" className="btn-primary" disabled={submitting}>
          {submitting ? "Deleting…" : "Delete my account"}
        </button>
      </form>
    </section>
  );
}
