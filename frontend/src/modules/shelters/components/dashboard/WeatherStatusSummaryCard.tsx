import { Link } from "react-router-dom";
import { Activity, ArrowRight, Clock, ShieldAlert, Sparkles } from "lucide-react";
import type { DemoWeatherSnapshot } from "../../data/dashboardDemoData";
import { buttonClasses } from "../ui/Button";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";
import { cn } from "../ui/cn";

export interface WeatherStatusSummaryCardProps {
  weather: DemoWeatherSnapshot;
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
  freshnessLabel?: string;
}

/**
 * Compact supporting summary card presenting weather monitoring status,
 * freshness, last update, and urgency using restrained brand-harmonized indicators.
 */
export function WeatherStatusSummaryCard({
  weather,
  dataSourceLabel = "Demo",
  dataSourceTone = "neutral",
  freshnessLabel,
}: WeatherStatusSummaryCardProps) {
  const resolvedFreshnessLabel =
    freshnessLabel ??
    (weather.freshness === "fresh" ? "Fresh (Demo)" : "Stale Fallback");

  const urgencyStyles =
    weather.urgency === "critical"
      ? {
          container: "border-[#E5C5BE] bg-[#F7ECEA]",
          label: "text-[#6B2D21]",
          icon: "text-[#7A3528]",
          pill: "border-[#DFB9B1] bg-shelter-white text-[#7A3528]",
          dot: "bg-[#7A3528]",
        }
      : weather.urgency === "high" || weather.urgency === "moderate"
        ? {
            container: "border-shelter-amber/40 bg-shelter-amber/15",
            label: "text-shelter-charcoal/80",
            icon: "text-shelter-charcoal",
            pill: "border-shelter-amber/50 bg-shelter-white text-shelter-charcoal",
            dot: "bg-shelter-amber",
          }
        : weather.urgency === "low"
          ? {
              container: "border-shelter-sage bg-shelter-sage/60",
              label: "text-shelter-charcoal/80",
              icon: "text-shelter-forest",
              pill: "border-shelter-sage bg-shelter-white text-shelter-forest",
              dot: "bg-shelter-forest",
            }
          : {
              container: "border-shelter-sage bg-shelter-cream/65",
              label: "text-shelter-charcoal/70",
              icon: "text-shelter-charcoal/60",
              pill: "border-shelter-sage bg-shelter-white text-shelter-charcoal/70",
              dot: "bg-shelter-charcoal/40",
            };

  return (
    <DashboardCard
      padding="lg"
      className="flex h-full flex-col justify-between"
      title="Weather Status"
      description="Quick readout of Cold-Night telemetry health."
      action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
      footer={
        <Link
          to="/shelters/weather-history"
          className={buttonClasses({
            variant: "outline",
            size: "sm",
            fullWidth: true,
          })}
        >
          <span>Open Weather History</span>
          <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
        </Link>
      }
    >
      <div className="space-y-3">
        {/* Monitoring Status — Forest Green semantic */}
        <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-sage/60 px-4 py-3">
          <div className="flex items-center gap-2.5 text-xs font-medium text-shelter-charcoal/80">
            <Activity className="h-4 w-4 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
            <span>Monitoring</span>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-shelter-white px-2.5 py-0.5 text-[11px] font-semibold text-shelter-forest">
            <span className="h-1.5 w-1.5 rounded-full bg-shelter-forest" aria-hidden="true" />
            {weather.monitoringStatus}
          </span>
        </div>

        {/* Last Successful Update */}
        <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream/65 px-4 py-3">
          <div className="flex items-center gap-2.5 text-xs font-medium text-shelter-charcoal/80">
            <Clock className="h-4 w-4 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
            <span>Last Update</span>
          </div>
          <span className="text-right text-xs font-semibold text-shelter-charcoal">
            {weather.lastUpdated}
          </span>
        </div>

        {/* Current Urgency — restrained brand-harmonized indicator */}
        <div
          className={cn(
            "flex items-center justify-between gap-3 rounded-xl border px-4 py-3",
            urgencyStyles.container
          )}
        >
          <div
            className={cn(
              "flex items-center gap-2.5 text-xs font-medium",
              urgencyStyles.label
            )}
          >
            <ShieldAlert
              className={cn("h-4 w-4 shrink-0", urgencyStyles.icon)}
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span>Current Urgency</span>
          </div>
          <span
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize",
              urgencyStyles.pill
            )}
          >
            <span
              className={cn("h-1.5 w-1.5 rounded-full", urgencyStyles.dot)}
              aria-hidden="true"
            />
            {weather.urgency ?? "Unavailable"}
          </span>
        </div>

        {/* Weather Freshness — Amber semantic */}
        <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-amber/40 bg-shelter-amber/15 px-4 py-3">
          <div className="flex items-center gap-2.5 text-xs font-medium text-shelter-charcoal/80">
            <Sparkles className="h-4 w-4 shrink-0 text-shelter-charcoal" strokeWidth={1.75} aria-hidden="true" />
            <span>Freshness</span>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-shelter-amber/50 bg-shelter-white px-2.5 py-0.5 text-[11px] font-semibold text-shelter-charcoal">
            <span className="h-1.5 w-1.5 rounded-full bg-shelter-amber" aria-hidden="true" />
            {resolvedFreshnessLabel}
          </span>
        </div>
      </div>
    </DashboardCard>
  );
}
