import { Alert } from "../../../components";
import { formatDateTime } from "../../../utils/format";

export function ProfileVerificationBanner({
  roleLabel,
  verificationStatus,
  verifiedAt,
  rejectionReason,
}) {
  if (verificationStatus === "VERIFIED") {
    return (
      <Alert variant="success" title={`${roleLabel} profile verified`}>
        Your {roleLabel.toLowerCase()} account is approved and active
        {verifiedAt ? ` (verified ${formatDateTime(verifiedAt)})` : ""}.
      </Alert>
    );
  }

  if (verificationStatus === "REJECTED") {
    return (
      <Alert variant="danger" title="Verification rejected">
        <div>
          Your {roleLabel.toLowerCase()} verification request was declined by an
          administrator.
        </div>
        {rejectionReason && (
          <div style={{ marginTop: "0.4rem" }}>
            <strong>Reason:</strong> {rejectionReason}
          </div>
        )}
      </Alert>
    );
  }

  return (
    <Alert variant="warning" title="Pending administrator verification">
      {roleLabel === "Shelter"
        ? "Your shelter profile has been submitted for review. You cannot receive donations until an administrator approves your organization."
        : "Your donor profile is awaiting administrator verification. You can keep your contact details up to date while under review."}
    </Alert>
  );
}
