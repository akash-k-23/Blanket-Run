import { AlertCircle, Flame, Info, ShieldAlert } from "lucide-react";
import type { PriorityFeedItem } from "../../data/priorityFeedDemoData";
import { StatCard } from "../ui/StatCard";
import { StatusBadge } from "../ui/StatusBadge";

export interface PrioritySummaryCardsProps {
  items: PriorityFeedItem[];
}

/**
 * Four responsive urgency breakdown cards computed live from the Priority Feed state.
 * With the initial demonstration dataset, counts equal: 3 Critical, 5 High, 4 Medium, 2 Low.
 */
export function PrioritySummaryCards({ items }: PrioritySummaryCardsProps) {
  const criticalCount = items.filter((i) => i.urgency === "critical").length;
  const highCount = items.filter((i) => i.urgency === "high").length;
  const mediumCount = items.filter((i) => i.urgency === "medium").length;
  const lowCount = items.filter((i) => i.urgency === "low").length;

  return (
    <section aria-labelledby="priority-summary-heading" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="priority-summary-heading"
          className="text-xs font-semibold uppercase tracking-[0.12em] text-shelter-charcoal/60"
        >
          Priority Breakdown
        </h2>
        <StatusBadge tone="neutral" size="sm">
          Demo Data
        </StatusBadge>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard
          label="Critical Alerts"
          value={criticalCount.toLocaleString()}
          hint="Immediate attention required"
          accent="forest"
          icon={<ShieldAlert className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
          badge={<StatusBadge tone="solid-forest" dot>Critical</StatusBadge>}
        />
        <StatCard
          label="High Priority"
          value={highCount.toLocaleString()}
          hint="Action needed today"
          accent="amber"
          icon={<Flame className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
          badge={<StatusBadge tone="amber" dot>High</StatusBadge>}
        />
        <StatCard
          label="Medium Priority"
          value={mediumCount.toLocaleString()}
          hint="Monitor & coordinate"
          accent="neutral-slate"
          icon={<AlertCircle className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
          badge={<StatusBadge tone="amber-soft" dot>Medium</StatusBadge>}
        />
        <StatCard
          label="Low Priority"
          value={lowCount.toLocaleString()}
          hint="Informational updates"
          accent="sage"
          icon={<Info className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
          badge={<StatusBadge tone="sage" dot>Low</StatusBadge>}
        />
      </div>
    </section>
  );
}
