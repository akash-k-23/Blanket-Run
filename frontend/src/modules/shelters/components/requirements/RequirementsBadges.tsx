import type {
  ManagedRequirementStatus,
  RequirementUrgency,
} from "../../data/requirementsDemoData";
import { StatusBadge, type BadgeSize, type BadgeTone } from "../ui/StatusBadge";
import { UrgencyBadge } from "../ui/UrgencyBadge";
import { cn } from "../ui/cn";

export function ReqUrgencyBadge({
  urgency,
  size = "sm",
}: {
  urgency: RequirementUrgency;
  size?: BadgeSize;
}) {
  if (urgency === "medium") {
    return (
      <StatusBadge tone="amber-soft" size={size} dot>
        Medium
      </StatusBadge>
    );
  }
  return <UrgencyBadge level={urgency} size={size} />;
}

const statusMeta: Record<
  ManagedRequirementStatus,
  { label: string; tone: BadgeTone }
> = {
  open: { label: "Open", tone: "amber-soft" },
  partially_fulfilled: { label: "Partially Fulfilled", tone: "forest" },
  fulfilled: { label: "Fulfilled", tone: "solid-forest" },
  expired: { label: "Expired", tone: "neutral" },
};

export function ReqStatusBadge({
  status,
  size = "sm",
}: {
  status: ManagedRequirementStatus;
  size?: BadgeSize;
}) {
  const meta = statusMeta[status];
  return (
    <StatusBadge tone={meta.tone} size={size} dot>
      {meta.label}
    </StatusBadge>
  );
}

export function FulfilmentBar({
  percentage,
  compact = false,
  className,
}: {
  percentage: number;
  compact?: boolean;
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(100, percentage));

  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div
        className={cn(
          "flex-1 overflow-hidden rounded-full bg-shelter-sage",
          compact ? "h-1.5 min-w-[56px]" : "h-2.5"
        )}
        role="progressbar"
        aria-valuenow={Math.round(clamped)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`Fulfilment progress ${Math.round(clamped)}%`}
      >
        <div
          className="h-full rounded-full bg-shelter-forest transition-all duration-300"
          style={{ width: `${clamped}%` }}
        />
      </div>
      <span
        className={cn(
          "shrink-0 text-right font-semibold tabular-nums text-shelter-charcoal",
          compact ? "w-9 text-[11px]" : "w-11 text-xs"
        )}
      >
        {Math.round(clamped)}%
      </span>
    </div>
  );
}
