import { CalendarDays, Eye, Layers, Pencil, Shirt, Trash2 } from "lucide-react";
import {
  formatShortDate,
  getFulfilmentPct,
  getRemainingQty,
  type ManagedRequirement,
} from "../../data/requirementsDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import {
  FulfilmentBar,
  ReqStatusBadge,
  ReqUrgencyBadge,
} from "./RequirementsBadges";
import { cn } from "../ui/cn";

export interface RequirementCardProps {
  requirement: ManagedRequirement;
  onViewDetails: (req: ManagedRequirement) => void;
  onEdit: (req: ManagedRequirement) => void;
  onDelete: (req: ManagedRequirement) => void;
}

/**
 * Stacked touch-friendly requirement card rendered on tablet & mobile viewports
 * instead of the wide desktop table.
 */
export function RequirementCard({
  requirement,
  onViewDetails,
  onEdit,
  onDelete,
}: RequirementCardProps) {
  const remaining = getRemainingQty(requirement);
  const pct = getFulfilmentPct(requirement);
  const Icon = requirement.itemType === "Blankets" ? Layers : Shirt;

  return (
    <DashboardCard padding="md" className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div
            className={cn(
              "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
              requirement.itemType === "Blankets"
                ? "bg-shelter-sage text-shelter-forest"
                : "bg-shelter-amber/20 text-shelter-charcoal"
            )}
            aria-hidden="true"
          >
            <Icon className="h-4 w-4" strokeWidth={1.85} />
          </div>
          <div className="min-w-0">
            <p className="font-mono text-sm font-bold text-shelter-forest">
              {requirement.id}
            </p>
            <p className="text-xs font-medium text-shelter-charcoal/70">
              {requirement.itemType}
            </p>
          </div>
        </div>

        <ReqUrgencyBadge urgency={requirement.urgency} />
      </div>

      {/* Quantity breakdown */}
      <dl className="grid grid-cols-3 gap-2 rounded-xl border border-shelter-sage bg-shelter-cream/65 p-3 text-center">
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
            Required
          </dt>
          <dd className="mt-0.5 text-sm font-bold tabular-nums text-shelter-charcoal">
            {requirement.requiredQty}
          </dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
            Fulfilled
          </dt>
          <dd className="mt-0.5 text-sm font-bold tabular-nums text-shelter-forest">
            {requirement.fulfilledQty}
          </dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
            Remaining
          </dt>
          <dd className="mt-0.5 text-sm font-bold tabular-nums text-shelter-charcoal">
            {remaining}
          </dd>
        </div>
      </dl>

      {/* Progress */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-[11px] font-medium text-shelter-charcoal/65">
          <span>Fulfilment progress</span>
          <span className="inline-flex items-center gap-1">
            <CalendarDays className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
            {formatShortDate(requirement.neededBy)}
          </span>
        </div>
        <FulfilmentBar percentage={pct} />
      </div>

      {/* Status + touch-friendly actions */}
      <div className="flex flex-wrap items-center justify-between gap-2.5 border-t border-shelter-sage pt-3.5">
        <ReqStatusBadge status={requirement.status} />

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onViewDetails(requirement)}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-shelter-sage bg-shelter-white px-3 text-xs font-semibold text-shelter-charcoal transition-colors hover:bg-shelter-cream"
          >
            <Eye className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.8} />
            <span>Details</span>
          </button>
          <button
            type="button"
            onClick={() => onEdit(requirement)}
            aria-label={`Edit ${requirement.id}`}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-shelter-sage bg-shelter-white text-shelter-forest transition-colors hover:bg-shelter-cream"
          >
            <Pencil className="h-3.5 w-3.5" strokeWidth={1.8} />
          </button>
          <button
            type="button"
            onClick={() => onDelete(requirement)}
            aria-label={`Delete ${requirement.id}`}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#DFB9B1] bg-[#F7ECEA] text-[#7A3528] transition-colors hover:bg-[#EFDDD9]"
          >
            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.8} />
          </button>
        </div>
      </div>
    </DashboardCard>
  );
}
