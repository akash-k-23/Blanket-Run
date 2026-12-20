import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Building2, Flame, ShieldCheck, UserCheck } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  Input,
} from "../../../components";
import { getFriendlyApiError, getHomePathForRole } from "../../../utils/format";
import { validateLoginForm } from "../../../utils/validation";
import { useAuth } from "../AuthContext";

export function LoginPage({ adminMode = false }) {
  const { isAuthenticated, user, login, sessionNotice, dismissNotice } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState(null);
  const [errorMeta, setErrorMeta] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const registrationNotice = location.state?.registeredMessage || null;

  if (isAuthenticated && user) {
    return <Navigate to={getHomePathForRole(user.role)} replace />;
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    dismissNotice();
    setSubmitError(null);
    setErrorMeta(null);

    const errors = validateLoginForm({ email, password });
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      const signedInUser = await login({
        email: email.trim().toLowerCase(),
        password,
      });

      const from = location.state?.from;
      const target =
        from && from !== "/login" && from !== "/register"
          ? from
          : getHomePathForRole(signedInUser.role);
      navigate(target, { replace: true });
    } catch (err) {
      setErrorMeta(err);
      setSubmitError(getFriendlyApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-layout">
      <section className="auth-hero" aria-label="About Blanket Run – Warm Chain">
        <span className="auth-hero-eyebrow">
          <Flame size={13} aria-hidden="true" />
          Warm Chain · Verified Winter Relief
        </span>
        <h1>
          {adminMode
            ? "Administrator verification access."
            : "Every blanket accounted for, from drive to shelter."}
        </h1>
        <p className="auth-hero-copy">
          {adminMode
            ? "Review pending shelter and donor organizations with clear audit trails. Admin accounts are provisioned internally — never through public sign-up."
            : "Sign in to manage your verified donor or shelter profile, check your approval status, and prepare for coordinated winter deliveries."}
        </p>

        <ul className="auth-trust-list">
          <li className="auth-trust-item">
            <span className="auth-trust-icon" aria-hidden="true">
              <ShieldCheck size={17} />
            </span>
            <div>
              <div className="auth-trust-title">Verified Organizations</div>
              <div className="auth-trust-desc">
                All shelters and donors start as Pending until reviewed by an admin.
              </div>
            </div>
          </li>
          <li className="auth-trust-item">
            <span className="auth-trust-icon" aria-hidden="true">
              <UserCheck size={17} />
            </span>
            <div>
              <div className="auth-trust-title">Role-Based Access</div>
              <div className="auth-trust-desc">
                Donor, Shelter, and Admin portals stay strictly separated server-side.
              </div>
            </div>
          </li>
          <li className="auth-trust-item">
            <span className="auth-trust-icon" aria-hidden="true">
              <Building2 size={17} />
            </span>
            <div>
              <div className="auth-trust-title">Ready for Cold Nights</div>
              <div className="auth-trust-desc">
                Accurate shelter addresses and coordinates power winter urgency tracking.
              </div>
            </div>
          </li>
        </ul>
      </section>

      <Card>
        <CardHeader
          title={adminMode ? "Admin sign in" : "Sign in to Blanket Run"}
          description={
            adminMode
              ? "Use your administrator email and password to open the verification queue."
              : "Enter your account email and password to continue."
          }
        />
        <CardBody>
          <form className="auth-form-stack" onSubmit={handleSubmit} noValidate>
            {sessionNotice && (
              <Alert variant="warning" title="Session ended">
                {sessionNotice}
              </Alert>
            )}

            {registrationNotice && !submitError && (
              <Alert variant="success" title="Account created">
                {registrationNotice}
              </Alert>
            )}

            {submitError && (
              <Alert
                variant={errorMeta?.isDatabaseNotConfigured ? "warning" : "danger"}
                title={
                  errorMeta?.isDatabaseNotConfigured
                    ? "Database integration pending"
                    : "Could not sign in"
                }
              >
                {submitError}
              </Alert>
            )}

            <Input
              label="Email address"
              type="email"
              name="email"
              autoComplete="email"
              placeholder="name@organization.org"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (fieldErrors.email) setFieldErrors((prev) => ({ ...prev, email: null }));
              }}
              error={fieldErrors.email}
              required
            />

            <Input
              label="Password"
              type="password"
              name="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password) {
                  setFieldErrors((prev) => ({ ...prev, password: null }));
                }
              }}
              error={fieldErrors.password}
              required
            />

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={submitting}
            >
              {submitting ? "Signing in..." : adminMode ? "Sign in as Admin" : "Sign in"}
            </Button>

            <hr className="section-divider" />

            <div className="auth-footer-link">
              {adminMode ? (
                <>
                  Donor or shelter account? <Link to="/login">Standard sign in</Link>
                </>
              ) : (
                <>
                  New to Blanket Run?{" "}
                  <Link to="/register">Create a Donor or Shelter account</Link>
                </>
              )}
            </div>
          </form>
        </CardBody>
      </Card>
    </div>
  );
}
