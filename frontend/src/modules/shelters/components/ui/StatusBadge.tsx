import type { ReactNode } from "react";
import type {
  RequirementStatus,
  ShelterVerificationStatus,
  WeatherFreshness,
} from "../../types";
import { cn } from "./cn";

export type BadgeTone =
  | "neutral"
  | "forest"
  | "solid-forest"
  | "amber"
  | "amber-soft"
  | "sage";

export type BadgeSize = "sm" | "md";

export interface StatusBadgeProps {
  children: ReactNode;
  tone?: BadgeTone;
  size?: BadgeSize;
  dot?: boolean;
  icon?: ReactNode;
  className?: string;
}

const toneStyles: Record<BadgeTone, { wrapper: string; dot: string }> = {
  neutral: {
    wrapper: "bg-shelter-sage text-shelter-charcoal border-shelter-sage",
    dot: "bg-shelter-charcoal/50",
  },
  sage: {
    wrapper: "bg-shelter-sage text-shelter-forest border-shelter-forest/15",
    dot: "bg-shelter-forest",
  },
  forest: {
    wrapper: "bg-shelter-forest/10 text-shelter-forest border-shelter-forest/20",
    dot: "bg-shelter-forest",
  },
  "solid-forest": {
    wrapper: "bg-shelter-forest text-shelter-white border-shelter-forest",
    dot: "bg-shelter-amber",
  },
  amber: {
    wrapper: "bg-shelter-amber/25 text-shelter-charcoal border-shelter-amber",
    dot: "bg-shelter-charcoal",
  },
  "amber-soft": {
    wrapper: "bg-shelter-amber/15 text-shelter-charcoal border-shelter-amber/50",
    dot: "bg-shelter-amber",
  },
};

const sizeStyles: Record<BadgeSize, string> = {
  sm: "px-2.5 py-0.5 text-[11px] gap-1.5",
  md: "px-3 py-1 text-xs gap-1.5",
};

/**
 * Reusable status badge strictly derived from the 6 Blanket Run brand colours.
 */
export function StatusBadge({
  children,
  tone = "neutral",
  size = "sm",
  dot = false,
  icon,
  className,
}: StatusBadgeProps) {
  const styles = toneStyles[tone];

  return (
    <span
      className={cn(
        "inline-flex items-center whitespace-nowrap rounded-full border font-semibold tracking-wide",
        styles.wrapper,
        sizeStyles[size],
        className
      )}
    >
      {dot && (
        <span
          className={cn("h-1.5 w-1.5 shrink-0 rounded-full", styles.dot)}
          aria-hidden="true"
        />
      )}
      {icon && (
        <span className="inline-flex shrink-0 items-center" aria-hidden="true">
          {icon}
        </span>
      )}
      <span>{children}</span>
    </span>
  );
}

const requirementStatusMap: Record<
  RequirementStatus,
  { label: string; tone: BadgeTone }
> = {
  open: { label: "Open", tone: "amber-soft" },
  partially_fulfilled: { label: "Partially Fulfilled", tone: "forest" },
  fulfilled: { label: "Fulfilled", tone: "solid-forest" },
  closed: { label: "Closed", tone: "neutral" },
};

export function RequirementStatusBadge({
  status,
  size = "sm",
}: {
  status: RequirementStatus;
  size?: BadgeSize;
}) {
  const meta = requirementStatusMap[status];
  return (
    <StatusBadge tone={meta.tone} size={size} dot>
      {meta.label}
    </StatusBadge>
  );
}

const freshnessMap: Record<
  WeatherFreshness,
  { label: string; tone: BadgeTone }
> = {
  fresh: { label: "Live / Fresh", tone: "forest" },
  stale: { label: "Stale Fallback", tone: "amber" },
  offline: { label: "Awaiting Sync", tone: "neutral" },
};

export function FreshnessBadge({
  status,
  size = "sm",
}: {
  status: WeatherFreshness;
  size?: BadgeSize;
}) {
  const meta = freshnessMap[status];
  return (
    <StatusBadge tone={meta.tone} size={size} dot>
      {meta.label}
    </StatusBadge>
  );
}

const verificationMap: Record<
  ShelterVerificationStatus,
  { label: string; tone: BadgeTone }
> = {
  verified: { label: "Verified Shelter", tone: "solid-forest" },
  under_review: { label: "Under Review", tone: "amber-soft" },
  pending: { label: "Pending Verification", tone: "neutral" },
  rejected: { label: "Action Required", tone: "amber" },
};

export function VerificationBadge({
  status,
  size = "sm",
}: {
  status: ShelterVerificationStatus;
  size?: BadgeSize;
}) {
  const meta = verificationMap[status];
  return (
    <StatusBadge tone={meta.tone} size={size} dot>
      {meta.label}
    </StatusBadge>
  );
}
