import {
  CloudSnow,
  Thermometer,
  ThermometerSnowflake,
  ThermometerSun,
} from "lucide-react";
import type { WeatherHistoryStats } from "../../data/weatherHistoryDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";

export interface WeatherHistoryInsightsProps {
  stats: WeatherHistoryStats;
  recordCount: number;
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
  description?: string;
}

/**
 * Calculated factual observations derived strictly from the currently displayed
 * historical dataset (no fabricated percentages or predictions).
 */
export function WeatherHistoryInsights({
  stats,
  recordCount,
  dataSourceLabel = "Calculated",
  dataSourceTone = "sage",
  description = "Calculated directly from the filtered demonstration records above.",
}: WeatherHistoryInsightsProps) {
  const insights = [
    {
      label: "Cold-Alert Days",
      value: `${stats.coldDaysCount} of ${recordCount}`,
      detail: "Days with minimum temp ≤ 5°C",
      icon: CloudSnow,
    },
    {
      label: "Average Minimum Temp",
      value: formatMeasurement(stats.avgMinTempC, "°C", 1),
      detail: "Mean overnight low in selected range",
      icon: Thermometer,
    },
    {
      label: "Coldest Recorded Day",
      value: stats.coldestDay
        ? `${stats.coldestDay.shortDateLabel} (${formatMeasurement(stats.coldestDay.minTempC, "°C")})`
        : "—",
      detail: "Lowest overnight reading in range",
      icon: ThermometerSnowflake,
    },
    {
      label: "Warmest Recorded Day",
      value: stats.warmestDay
        ? `${stats.warmestDay.shortDateLabel} (${formatMeasurement(stats.warmestDay.maxTempC, "°C")})`
        : "—",
      detail: "Highest daytime reading in range",
      icon: ThermometerSun,
    },
  ];

  return (
    <DashboardCard
      padding="lg"
      title="Historical Weather Insights"
      description={description}
      action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {insights.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.label}
              className="rounded-2xl border border-shelter-sage bg-shelter-cream/60 p-4"
            >
              <div className="flex items-center gap-2 text-xs font-medium text-shelter-charcoal/65">
                <Icon
                  className="h-4 w-4 shrink-0 text-shelter-forest"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </div>
              <p className="mt-2 text-base font-bold tabular-nums text-shelter-charcoal">
                {item.value}
              </p>
              <p className="mt-0.5 text-[11px] text-shelter-charcoal/60">
                {item.detail}
              </p>
            </div>
          );
        })}
      </div>
    </DashboardCard>
  );
}
