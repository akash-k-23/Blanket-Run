import { Link } from "react-router-dom";
import { ArrowRight, Layers, Shirt } from "lucide-react";
import type { DemoPreparednessItem } from "../../data/weatherDemoData";
import { buttonClasses } from "../ui/Button";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge } from "../ui/StatusBadge";
import { cn } from "../ui/cn";

export interface ResourcePreparednessCardProps {
  items: DemoPreparednessItem[];
}

/**
 * Shows Blanket and Jacket winter resource preparedness with progress bars
 * and direct navigation to My Requirements.
 */
export function ResourcePreparednessCard({
  items,
}: ResourcePreparednessCardProps) {
  return (
    <DashboardCard
      padding="lg"
      title="Winter Resource Preparedness"
      description="Compare current demonstration fulfilment against winter demand."
      action={
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge tone="neutral">Demo Data</StatusBadge>
          <Link
            to="/shelters/requirements"
            className={buttonClasses({ variant: "secondary", size: "sm" })}
          >
            <span>My Requirements</span>
            <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </div>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {items.map((item) => {
          const isBlanket = item.id === "blankets";
          const Icon = isBlanket ? Layers : Shirt;
          const pct =
            item.required > 0
              ? Math.min(100, (item.fulfilled / item.required) * 100)
              : 0;

          return (
            <div
              key={item.id}
              className="rounded-2xl border border-shelter-sage bg-shelter-cream/65 p-5"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div
                    className={cn(
                      "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
                      isBlanket
                        ? "bg-shelter-forest text-shelter-white"
                        : "bg-shelter-amber text-shelter-charcoal"
                    )}
                    aria-hidden="true"
                  >
                    <Icon className="h-4 w-4" strokeWidth={1.85} />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-shelter-charcoal">
                      {item.label}
                    </h3>
                    <p className="text-xs text-shelter-charcoal/65">
                      {item.availabilityLabel}
                    </p>
                  </div>
                </div>

                <StatusBadge tone={pct >= 60 ? "forest" : "amber-soft"} dot>
                  {pct >= 60 ? "Partial Ready" : "Needs Support"}
                </StatusBadge>
              </div>

              <div className="mt-4 flex items-end justify-between text-xs">
                <span className="text-shelter-charcoal/70">
                  Fulfilled:{" "}
                  <strong className="font-bold tabular-nums text-shelter-charcoal">
                    {item.fulfilled}
                  </strong>{" "}
                  / {item.required} required
                </span>
                <span className="font-bold tabular-nums text-shelter-forest">
                  {pct.toFixed(1)}%
                </span>
              </div>

              <div
                className={cn(
                  "mt-2 h-2.5 w-full overflow-hidden rounded-full",
                  isBlanket ? "bg-shelter-sage" : "bg-shelter-amber/20"
                )}
                role="progressbar"
                aria-valuenow={Math.round(pct)}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label={`${item.label} preparedness`}
              >
                <div
                  className={cn(
                    "h-full rounded-full transition-all duration-300",
                    isBlanket ? "bg-shelter-forest" : "bg-shelter-amber"
                  )}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </DashboardCard>
  );
}
