import type { UrgencyLevel } from "../../types";
import { StatusBadge, type BadgeSize, type BadgeTone } from "./StatusBadge";

const urgencyConfig: Record<
  UrgencyLevel,
  { label: string; tone: BadgeTone }
> = {
  critical: { label: "Critical", tone: "solid-forest" },
  high: { label: "High", tone: "amber" },
  moderate: { label: "Moderate", tone: "amber-soft" },
  low: { label: "Low", tone: "sage" },
};

export interface UrgencyBadgeProps {
  level: UrgencyLevel;
  size?: BadgeSize;
  showPrefix?: boolean;
  className?: string;
}

/**
 * Cold-Night urgency indicator badge styled exclusively in the Blanket Run palette.
 */
export function UrgencyBadge({
  level,
  size = "sm",
  showPrefix = false,
  className,
}: UrgencyBadgeProps) {
  const meta = urgencyConfig[level];
  return (
    <StatusBadge tone={meta.tone} size={size} dot className={className}>
      {showPrefix ? `Urgency: ${meta.label}` : meta.label}
    </StatusBadge>
  );
}
