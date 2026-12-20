import { Link } from "react-router-dom";
import { ArrowRight, Layers, Shirt } from "lucide-react";
import type { DemoRequirementProgress } from "../../data/dashboardDemoData";
import { buttonClasses } from "../ui/Button";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge } from "../ui/StatusBadge";
import { cn } from "../ui/cn";

export interface RequirementOverviewCardProps {
  items: DemoRequirementProgress[];
}

/**
 * Displays Blanket and Jacket fulfilment progress bars using Forest Green
 * and Amber accents, with direct navigation to My Requirements.
 */
export function RequirementOverviewCard({
  items,
}: RequirementOverviewCardProps) {
  return (
    <DashboardCard
      padding="lg"
      className="flex h-full flex-col justify-between"
      title="Requirement Overview"
      description="Track your shelter's current winter resource requirements."
      action={<StatusBadge tone="neutral">Demo Data</StatusBadge>}
      footer={
        <>
          <p className="text-xs text-shelter-charcoal/60">
            Totals reflect demonstration shelter demand.
          </p>
          <Link
            to="/shelters/requirements"
            className={buttonClasses({ variant: "secondary", size: "md" })}
          >
            <span>Manage Requirements</span>
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </>
      }
    >
      <div className="space-y-5">
        {items.map((item) => {
          const isBlanket = item.id === "blanket";
          const Icon = isBlanket ? Layers : Shirt;

          return (
            <div
              key={item.id}
              className="rounded-2xl border border-shelter-sage bg-shelter-cream/65 p-4 sm:p-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-3">
                  <div
                    className={cn(
                      "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl",
                      isBlanket
                        ? "bg-shelter-forest text-shelter-white"
                        : "bg-shelter-amber text-shelter-charcoal"
                    )}
                    aria-hidden="true"
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.9} />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-shelter-charcoal">
                      {item.label}
                    </p>
                    <p className="text-xs text-shelter-charcoal/65">
                      {item.fulfilled} of {item.required} fulfilled
                    </p>
                  </div>
                </div>

                <span
                  className={cn(
                    "text-base font-bold tabular-nums sm:text-lg",
                    isBlanket ? "text-shelter-forest" : "text-shelter-charcoal"
                  )}
                >
                  {item.progressPct.toFixed(1)}%
                </span>
              </div>

              {/* Progress bar */}
              <div
                className={cn(
                  "mt-4 h-2.5 w-full overflow-hidden rounded-full",
                  item.trackTintClass
                )}
                role="progressbar"
                aria-valuenow={item.progressPct}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label={`${item.label} fulfilment progress`}
              >
                <div
                  className={cn(
                    "h-full rounded-full transition-all duration-300",
                    item.barColorClass
                  )}
                  style={{ width: `${item.progressPct}%` }}
                />
              </div>

              {/* Clear quantity breakdown */}
              <div className="mt-4 grid grid-cols-3 gap-2 text-center sm:text-left">
                <div>
                  <p className="text-[11px] font-medium text-shelter-charcoal/60">
                    Required
                  </p>
                  <p className="mt-0.5 text-sm font-bold tabular-nums text-shelter-charcoal">
                    {item.required}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] font-medium text-shelter-charcoal/60">
                    Fulfilled
                  </p>
                  <p className="mt-0.5 text-sm font-bold tabular-nums text-shelter-forest">
                    {item.fulfilled}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] font-medium text-shelter-charcoal/60">
                    Remaining
                  </p>
                  <p className="mt-0.5 text-sm font-bold tabular-nums text-shelter-charcoal">
                    {item.remaining}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </DashboardCard>
  );
}
