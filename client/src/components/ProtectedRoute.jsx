import { useAuth } from "../context/useAuth";

export default function ProtectedRoute({
  allowedRoles = null,
  children,
  fallback = null,
}) {
  const { isAuthenticated, user, authLoading } = useAuth();

  if (authLoading) {
    return (
      <div role="status" aria-live="polite" className="state-box">
        Checking session…
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      fallback || (
        <div role="alert" className="state-box state-error">
          <p>Please sign in to access this area.</p>
        </div>
      )
    );
  }

  if (allowedRoles && (!user?.role || !allowedRoles.includes(user.role))) {
    return (
      <div role="alert" className="state-box state-error">
        <p>Your account role does not have permission to view this section.</p>
      </div>
    );
  }

  return children;
}
