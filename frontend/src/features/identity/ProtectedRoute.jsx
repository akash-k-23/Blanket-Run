import { Link, Navigate, useLocation } from "react-router-dom";
import { RefreshCw, ShieldAlert } from "lucide-react";
import { Alert, Button, Card, CardBody, PageLoader } from "../../components";
import { getHomePathForRole, getRoleLabel } from "../../utils/format";
import { useAuth } from "./AuthContext";

export function ProtectedRoute({ allowedRoles, children }) {
  const { token, user, initializing, authError, refreshUser, logout } = useAuth();
  const location = useLocation();

  if (initializing) {
    return <PageLoader label="Verifying your session..." />;
  }

  if (!token) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (!user && authError) {
    return (
      <div style={{ maxWidth: 560, margin: "2rem auto" }}>
        <Card>
          <CardBody>
            <Alert variant="warning" title="Unable to verify session right now">
              {authError}
            </Alert>
            <div
              style={{
                display: "flex",
                gap: "0.75rem",
                marginTop: "1rem",
                flexWrap: "wrap",
              }}
            >
              <Button variant="primary" onClick={() => refreshUser(token)}>
                <RefreshCw size={16} aria-hidden="true" />
                Retry connection
              </Button>
              <Button variant="secondary" onClick={logout}>
                Sign out
              </Button>
            </div>
          </CardBody>
        </Card>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const home = getHomePathForRole(user.role);
    return (
      <div style={{ maxWidth: 540, margin: "2rem auto" }}>
        <Card>
          <CardBody>
            <div style={{ display: "flex", gap: "0.85rem", alignItems: "flex-start" }}>
              <ShieldAlert
                size={24}
                style={{ color: "var(--color-danger-text)", flexShrink: 0 }}
              />
              <div>
                <h2 className="card-title">Access restricted</h2>
                <p className="text-sm text-muted" style={{ marginTop: "0.35rem" }}>
                  Your account is signed in as <strong>{getRoleLabel(user.role)}</strong>,
                  which does not have permission to open this page.
                </p>
                <div style={{ marginTop: "1.1rem" }}>
                  <Link to={home} className="btn btn-primary btn-sm">
                    Go to my dashboard
                  </Link>
                </div>
              </div>
            </div>
          </CardBody>
        </Card>
      </div>
    );
  }

  return children;
}
