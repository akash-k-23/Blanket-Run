import { Link } from "react-router-dom";
import { ArrowRight, ShieldAlert } from "lucide-react";
import type { MonitorUrgencyLevel } from "../../data/weatherDemoData";
import type { MonitorCardWeather } from "../../services/weatherAdapters";
import { buttonClasses } from "../ui/Button";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";
import { ReqUrgencyBadge } from "../requirements/RequirementsBadges";
import { cn } from "../ui/cn";

export interface ColdNightRiskCardProps {
  weather: MonitorCardWeather;
  isStale: boolean;
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
  description?: string;
  footerNote?: string;
}

const urgencyLevels: Array<{ id: MonitorUrgencyLevel; label: string }> = [
  { id: "low", label: "Low" },
  { id: "medium", label: "Medium" },
  { id: "high", label: "High" },
  { id: "critical", label: "Critical" },
];

/**
 * Cold-Night Risk Assessment card presenting qualitative winter urgency
 * levels only (no arbitrary numeric risk score presented as medical/meteorological fact).
 */
export function ColdNightRiskCard({
  weather,
  isStale,
  dataSourceLabel = "Demo Only",
  dataSourceTone = "neutral",
  description = "Qualitative winter urgency summary based on demonstration forecast values.",
  footerNote = "Demonstration urgency indicator — not a live weather advisory.",
}: ColdNightRiskCardProps) {
  return (
    <DashboardCard
      padding="lg"
      className="flex h-full flex-col justify-between"
      title="Cold-Night Risk Assessment"
      description={description}
      action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
      footer={
        <>
          <p className="text-[11px] font-medium text-shelter-charcoal/60">
            {footerNote}
          </p>
          <Link
            to="/shelters/requirements"
            className={buttonClasses({ variant: "primary", size: "md" })}
          >
            <span>View Requirements</span>
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </>
      }
    >
      <div className="space-y-5">
        {/* Top active urgency readout */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-shelter-amber/50 bg-shelter-amber/15 px-4 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-shelter-forest text-shelter-amber">
              <ShieldAlert className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/65">
                Current Urgency
              </p>
              <p className="text-sm font-bold capitalize text-shelter-charcoal">
                {weather.urgency ?? "Unavailable"}
              </p>
            </div>
          </div>

          {weather.urgency !== null ? (
            <ReqUrgencyBadge urgency={weather.urgency} size="md" />
          ) : (
            <StatusBadge tone="neutral" size="md" dot>
              Unavailable
            </StatusBadge>
          )}
        </div>

        {/* 4-level visual urgency indicator */}
        <div className="space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/60">
            Urgency Scale
          </p>
          <div
            className="grid grid-cols-4 gap-1.5"
            role="list"
            aria-label="Urgency levels"
          >
            {urgencyLevels.map((lvl) => {
              const isActive = lvl.id === weather.urgency;
              return (
                <div
                  key={lvl.id}
                  role="listitem"
                  aria-current={isActive ? "true" : undefined}
                  className={cn(
                    "rounded-xl border px-2 py-2 text-center text-xs font-semibold transition-colors",
                    isActive
                      ? "border-shelter-forest bg-shelter-forest text-shelter-white"
                      : "border-shelter-sage bg-shelter-cream/65 text-shelter-charcoal/55"
                  )}
                >
                  {lvl.label}
                </div>
              );
            })}
          </div>
        </div>

        {/* Risk factors breakdown */}
        <dl className="grid grid-cols-2 gap-2.5">
          <div className="rounded-xl border border-shelter-sage bg-shelter-cream/55 px-3.5 py-2.5">
            <dt className="text-[11px] font-medium text-shelter-charcoal/60">
              Temperature Risk
            </dt>
            <dd className="mt-1 text-sm font-bold text-shelter-charcoal">
              {weather.temperatureRisk}
            </dd>
          </div>
          <div className="rounded-xl border border-shelter-sage bg-shelter-cream/55 px-3.5 py-2.5">
            <dt className="text-[11px] font-medium text-shelter-charcoal/60">
              Forecast Risk
            </dt>
            <dd className="mt-1 text-sm font-bold text-shelter-forest">
              {weather.forecastRisk}
            </dd>
          </div>
          <div className="rounded-xl border border-shelter-sage bg-shelter-cream/55 px-3.5 py-2.5">
            <dt className="text-[11px] font-medium text-shelter-charcoal/60">
              Weather Freshness
            </dt>
            <dd className="mt-1">
              <StatusBadge tone={isStale ? "amber" : "forest"} dot>
                {isStale ? "Stale" : "Fresh"}
              </StatusBadge>
            </dd>
          </div>
          <div className="rounded-xl border border-shelter-sage bg-shelter-cream/55 px-3.5 py-2.5">
            <dt className="text-[11px] font-medium text-shelter-charcoal/60">
              Resource Preparedness
            </dt>
            <dd className="mt-1 text-sm font-bold text-shelter-charcoal">
              {weather.preparednessLabel}
            </dd>
          </div>
        </dl>

        {/* Required explanatory text */}
        <p className="rounded-xl border border-shelter-sage bg-shelter-sage/55 px-4 py-3 text-xs leading-relaxed text-shelter-charcoal/85 sm:text-[13px]">
          Cold weather conditions may increase the need for blankets and jackets.
          Review available resources and prepare for additional shelter demand.
        </p>
      </div>
    </DashboardCard>
  );
}
