import { Link } from "react-router-dom";
import { ArrowRight, CalendarDays, Layers, Shirt } from "lucide-react";
import type { DemoUrgentRequirement } from "../../data/dashboardDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge } from "../ui/StatusBadge";
import { UrgencyBadge } from "../ui/UrgencyBadge";
import { cn } from "../ui/cn";

export interface UrgentRequirementsSectionProps {
  requirements: DemoUrgentRequirement[];
}

/**
 * Displays three priority shelter requirement cards with soft-tinted urgency badges
 * and a working link to My Requirements.
 */
export function UrgentRequirementsSection({
  requirements,
}: UrgentRequirementsSectionProps) {
  return (
    <DashboardCard
      padding="lg"
      className="flex h-full flex-col justify-between"
      title="Urgent Requirements"
      description="Resources that need immediate attention."
      action={
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge tone="neutral">Demo Data</StatusBadge>
          <Link
            to="/shelters/requirements"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-shelter-forest transition-colors hover:text-shelter-forest-hover focus:outline-none focus-visible:underline"
          >
            <span>View All Requirements</span>
            <ArrowRight className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />
          </Link>
        </div>
      }
    >
      <div className="space-y-3">
        {requirements.map((req) => {
          const isCritical = req.urgency === "critical";
          const Icon = req.category === "blanket" ? Layers : Shirt;

          return (
            <article
              key={req.id}
              className={cn(
                "rounded-2xl border p-4 transition-colors duration-150",
                isCritical
                  ? "border-shelter-forest/30 border-l-4 border-l-shelter-forest bg-shelter-cream/75"
                  : "border-shelter-sage bg-shelter-cream/45 hover:bg-shelter-cream/75"
              )}
            >
              <div className="flex flex-wrap items-start justify-between gap-2.5">
                <div className="flex items-center gap-3">
                  <div
                    className={cn(
                      "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl",
                      isCritical
                        ? "bg-shelter-forest text-shelter-amber"
                        : "bg-shelter-sage text-shelter-forest"
                    )}
                    aria-hidden="true"
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.8} />
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-shelter-forest">
                        {req.id}
                      </span>
                      <span className="text-sm font-bold text-shelter-charcoal">
                        {req.itemType}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-shelter-charcoal/65">
                      {req.note}
                    </p>
                  </div>
                </div>

                <UrgencyBadge level={req.urgency} />
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-shelter-sage pt-3 text-xs">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="text-shelter-charcoal/65">
                    Required:{" "}
                    <strong className="font-semibold tabular-nums text-shelter-charcoal">
                      {req.requiredQty}
                    </strong>
                  </span>
                  <span className="text-shelter-charcoal/65">
                    Remaining:{" "}
                    <strong className="font-semibold tabular-nums text-shelter-forest">
                      {req.remainingQty}
                    </strong>
                  </span>
                </div>

                <span className="inline-flex items-center gap-1.5 font-medium text-shelter-charcoal/70">
                  <CalendarDays
                    className="h-3.5 w-3.5 text-shelter-forest"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  <span>Needed by {req.neededBy}</span>
                </span>
              </div>
            </article>
          );
        })}
      </div>
    </DashboardCard>
  );
}
