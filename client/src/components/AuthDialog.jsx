import { useEffect, useRef } from "react";
import AuthPanel from "./AuthPanel";

export default function AuthDialog({ open, onClose, onAuthenticated }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      className="auth-dialog"
      aria-label="Sign in or create a Tufike account"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === dialogRef.current) onClose();
      }}
    >
      <button
        type="button"
        className="auth-dialog-close"
        aria-label="Close sign in dialog"
        onClick={onClose}
      >
        <span aria-hidden="true">×</span>
      </button>
      <AuthPanel onAuthenticated={onAuthenticated} />
    </dialog>
  );
}
