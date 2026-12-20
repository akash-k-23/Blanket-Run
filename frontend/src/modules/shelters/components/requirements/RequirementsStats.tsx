import { ClipboardList, Clock, Package, Shirt } from "lucide-react";
import {
  getRemainingQty,
  type ManagedRequirement,
} from "../../data/requirementsDemoData";
import { StatCard } from "../ui/StatCard";
import { StatusBadge } from "../ui/StatusBadge";

export interface RequirementsStatsProps {
  requirements: ManagedRequirement[];
}

/**
 * Dynamic summary cards computed live from the current requirements list state.
 */
export function RequirementsStats({ requirements }: RequirementsStatsProps) {
  const totalCount = requirements.length;
  const blanketsNeeded = requirements
    .filter((r) => r.itemType === "Blankets")
    .reduce((sum, r) => sum + r.requiredQty, 0);
  const jacketsNeeded = requirements
    .filter((r) => r.itemType === "Jackets")
    .reduce((sum, r) => sum + r.requiredQty, 0);
  const pendingFulfilment = requirements.reduce(
    (sum, r) => sum + getRemainingQty(r),
    0
  );

  return (
    <section aria-labelledby="requirements-stats-heading" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="requirements-stats-heading"
          className="text-xs font-semibold uppercase tracking-[0.12em] text-shelter-charcoal/60"
        >
          Requirements Summary
        </h2>
        <StatusBadge tone="neutral" size="sm">
          Demonstration Data
        </StatusBadge>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard
          label="Total Requirements"
          value={totalCount.toLocaleString()}
          hint="All tracked requests"
          accent="forest"
          icon={<ClipboardList className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
          badge={<StatusBadge tone="forest">Auto</StatusBadge>}
        />
        <StatCard
          label="Blankets Needed"
          value={blanketsNeeded.toLocaleString()}
          hint="Total blanket units requested"
          accent="sage"
          icon={<Package className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
        />
        <StatCard
          label="Jackets Needed"
          value={jacketsNeeded.toLocaleString()}
          hint="Total jacket units requested"
          accent="amber"
          icon={<Shirt className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
        />
        <StatCard
          label="Pending Fulfilment"
          value={pendingFulfilment.toLocaleString()}
          hint="Remaining units awaiting delivery"
          accent="neutral-slate"
          icon={<Clock className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
        />
      </div>
    </section>
  );
}
