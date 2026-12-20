import type { ReactNode } from "react";
import { DashboardCard } from "./DashboardCard";
import { cn } from "./cn";

export type StatCardAccent = "forest" | "amber" | "sage" | "neutral-slate";

export interface StatCardProps {
  label: string;
  value: string;
  hint?: string;
  icon: ReactNode;
  badge?: ReactNode;
  accent?: StatCardAccent;
  className?: string;
}

const iconWellStyles: Record<StatCardAccent, string> = {
  forest: "bg-shelter-forest text-shelter-white",
  amber:
    "bg-shelter-amber/20 text-shelter-charcoal border border-shelter-amber/40",
  sage: "bg-shelter-sage text-shelter-forest border border-shelter-forest/15",
  "neutral-slate":
    "bg-shelter-sage/80 text-shelter-charcoal border border-shelter-charcoal/15",
};

const cardTintStyles: Record<StatCardAccent, string> = {
  forest: "bg-shelter-white",
  amber: "bg-shelter-white",
  sage: "bg-shelter-white",
  "neutral-slate": "bg-shelter-white",
};

const stripTintStyles: Record<StatCardAccent, string> = {
  forest: "bg-shelter-forest/5",
  amber: "bg-shelter-amber/10",
  sage: "bg-shelter-sage/55",
  "neutral-slate": "bg-shelter-charcoal/5",
};

/**
 * Clean KPI metric card for shelter readiness & Cold-Night telemetry.
 * Scales smoothly from 2-column mobile grids to 4-column desktop rows.
 */
export function StatCard({
  label,
  value,
  hint,
  icon,
  badge,
  accent = "sage",
  className,
}: StatCardProps) {
  return (
    <DashboardCard
      padding="none"
      className={cn(
        "flex h-full flex-col justify-between overflow-hidden transition-shadow duration-150 hover:shadow-shelter-dropdown",
        cardTintStyles[accent],
        className
      )}
    >
      <div className="flex flex-1 flex-col justify-between p-4 sm:p-5">
        <div className="flex items-start justify-between gap-2">
          <div
            className={cn(
              "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl sm:h-10 sm:w-10",
              iconWellStyles[accent]
            )}
            aria-hidden="true"
          >
            {icon}
          </div>
          {badge && <div className="hidden shrink-0 sm:block">{badge}</div>}
        </div>

        <div className="mt-4 min-w-0 sm:mt-5">
          <p className="text-[11px] font-semibold leading-snug text-shelter-charcoal/65 sm:text-xs">
            {label}
          </p>
          <p className="mt-1 truncate text-2xl font-bold tracking-tight text-shelter-charcoal sm:text-[1.875rem] sm:leading-none">
            {value}
          </p>
        </div>
      </div>

      {hint && (
        <div
          className={cn(
            "border-t border-shelter-sage px-4 py-2.5 text-[11px] font-medium leading-snug text-shelter-charcoal/70 sm:px-5 sm:text-xs",
            stripTintStyles[accent]
          )}
        >
          {hint}
        </div>
      )}
    </DashboardCard>
  );
}
