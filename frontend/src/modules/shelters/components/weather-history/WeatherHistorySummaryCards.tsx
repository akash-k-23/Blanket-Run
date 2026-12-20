import {
  CloudSnow,
  Thermometer,
  ThermometerSnowflake,
  ThermometerSun,
} from "lucide-react";
import type { WeatherHistoryStats } from "../../data/weatherHistoryDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { StatCard } from "../ui/StatCard";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";

export interface WeatherHistorySummaryCardsProps {
  stats: WeatherHistoryStats;
  recordCount: number;
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
}

/**
 * Four responsive KPI summary cards computed dynamically from the displayed
 * historical weather records.
 */
export function WeatherHistorySummaryCards({
  stats,
  recordCount,
  dataSourceLabel = "Demo Calculations",
  dataSourceTone = "neutral",
}: WeatherHistorySummaryCardsProps) {
  return (
    <section
      aria-labelledby="weather-history-summary-heading"
      className="space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="weather-history-summary-heading"
          className="text-xs font-semibold uppercase tracking-[0.12em] text-shelter-charcoal/60"
        >
          Selected Period Summary ({recordCount}{" "}
          {recordCount === 1 ? "day" : "days"})
        </h2>
        <StatusBadge tone={dataSourceTone} size="sm">
          {dataSourceLabel}
        </StatusBadge>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <StatCard
          label="Average Temperature"
          value={formatMeasurement(stats.averageTempC, "°C", 1)}
          hint="Mean daily midpoint"
          accent="sage"
          icon={<Thermometer className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
        />
        <StatCard
          label="Lowest Temperature"
          value={formatMeasurement(stats.lowestTempC, "°C")}
          hint={
            stats.coldestDay
              ? `Recorded on ${stats.coldestDay.shortDateLabel}`
              : "No records in range"
          }
          accent="forest"
          icon={<ThermometerSnowflake className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
        />
        <StatCard
          label="Highest Temperature"
          value={formatMeasurement(stats.highestTempC, "°C")}
          hint={
            stats.warmestDay
              ? `Recorded on ${stats.warmestDay.shortDateLabel}`
              : "No records in range"
          }
          accent="amber"
          icon={<ThermometerSun className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
        />
        <StatCard
          label="Cold Days Recorded"
          value={stats.coldDaysCount.toLocaleString()}
          hint="Nights at or below 5°C"
          accent="neutral-slate"
          icon={<CloudSnow className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
          badge={
            stats.coldDaysCount > 0 ? (
              <StatusBadge tone="amber" dot>
                Cold Alert
              </StatusBadge>
            ) : undefined
          }
        />
      </div>
    </section>
  );
}
