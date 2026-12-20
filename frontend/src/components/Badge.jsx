const VARIANT_LABELS = {
  VERIFIED: "Verified",
  PENDING: "Pending Review",
  REJECTED: "Rejected",
  PROFILE_REQUIRED: "Profile Required",
  LOW: "Low Urgency",
  MEDIUM: "Medium Urgency",
  HIGH: "High Urgency",
  CRITICAL: "Critical Urgency",
};

const VARIANT_CLASSES = {
  VERIFIED: "badge-verified",
  PENDING: "badge-pending",
  REJECTED: "badge-rejected",
  PROFILE_REQUIRED: "badge-neutral",
  LOW: "badge-low",
  MEDIUM: "badge-medium",
  HIGH: "badge-high",
  CRITICAL: "badge-critical",
  verified: "badge-verified",
  pending: "badge-pending",
  rejected: "badge-rejected",
  success: "badge-success",
  warning: "badge-warning",
  danger: "badge-danger",
  info: "badge-info",
  role: "badge-role",
  neutral: "badge-neutral",
  sage: "badge-sage",
};

export function Badge({ status, variant, dot = true, className = "", children }) {
  const key = status || variant || "neutral";
  const badgeClass = VARIANT_CLASSES[key] || "badge-neutral";
  const label = children ?? VARIANT_LABELS[key] ?? key;

  return (
    <span className={["badge", badgeClass, className].filter(Boolean).join(" ")}>
      {dot && <span className="badge-dot" aria-hidden="true" />}
      {label}
    </span>
  );
}
