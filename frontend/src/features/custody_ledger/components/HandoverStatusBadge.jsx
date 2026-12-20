import { Badge } from "../../../components";

const HANDOVER_STATUS_MAP = {
  IN_TRANSIT: { variant: "info", label: "In Transit" },
  AWAITING_DONOR_ACK: { variant: "warning", label: "Awaiting Donor Ack" },
  CONFIRMED: { variant: "success", label: "Confirmed" },
  CONFIRMED_WITH_SHORTFALL: { variant: "warning", label: "Confirmed (Shortfall)" },
  DISPUTED: { variant: "danger", label: "Disputed" },
  RESOLVED: { variant: "success", label: "Resolved" },
  OPEN: { variant: "danger", label: "Open" },
  UNDER_REVIEW: { variant: "warning", label: "Under Review" },
  ACTIVE: { variant: "info", label: "Active" },
  USED: { variant: "success", label: "Used" },
  EXPIRED: { variant: "warning", label: "Expired" },
  LOCKED: { variant: "danger", label: "Locked" },
  SUPERSEDED: { variant: "neutral", label: "Superseded" },
  HEALTHY: { variant: "success", label: "Healthy" },
  MISMATCH_FOUND: { variant: "danger", label: "Mismatch Found" },
  NOT_RUN: { variant: "neutral", label: "Not Run Yet" },
};

export function HandoverStatusBadge({ status }) {
  const cfg = HANDOVER_STATUS_MAP[status] || {
    variant: "neutral",
    label: status || "Unknown",
  };
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}
