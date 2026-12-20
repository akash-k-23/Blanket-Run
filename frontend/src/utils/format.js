export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function getInitials(name, fallback = "BR") {
  if (!name || typeof name !== "string") return fallback;
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return fallback;
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function getRoleLabel(role) {
  switch (role) {
    case "DONOR":
      return "Donor";
    case "SHELTER":
      return "Shelter";
    case "ADMIN":
      return "Administrator";
    default:
      return role || "Account";
  }
}

export function getHomePathForRole(role) {
  switch (role) {
    case "DONOR":
      return "/donor/profile";
    case "SHELTER":
      return "/shelter/profile";
    case "ADMIN":
      return "/admin/verifications";
    default:
      return "/login";
  }
}

export function getFriendlyApiError(err, fallback = "Something went wrong. Please try again.") {
  if (!err) return fallback;
  if (err.isDatabaseNotConfigured) {
    return (
      "Backend database integration is pending: Member 2 has not provided " +
      "app.core.database.get_db yet (HTTP 503 DATABASE_NOT_CONFIGURED)."
    );
  }
  if (err.code === "EMAIL_ALREADY_EXISTS") {
    return "An account with this email address already exists. Try signing in instead.";
  }
  if (err.code === "INVALID_CREDENTIALS") {
    return "Invalid email or password. Please check your credentials and try again.";
  }
  if (err.code === "USER_INACTIVE") {
    return "This account has been deactivated. Contact an administrator for assistance.";
  }
  if (err.code === "TOKEN_EXPIRED") {
    return "Your session has expired. Please sign in again.";
  }
  if (err.code === "ALREADY_DECIDED") {
    return "A verification decision has already been recorded for this record. Refreshing the queue will show the latest state.";
  }
  return err.message || fallback;
}
