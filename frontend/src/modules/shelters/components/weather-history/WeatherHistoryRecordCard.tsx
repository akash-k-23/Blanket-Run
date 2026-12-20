import { Droplets, Eye, Wind } from "lucide-react";
import type { HistoricalWeatherRecord } from "../../data/weatherHistoryDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge } from "../ui/StatusBadge";

export interface WeatherHistoryRecordCardProps {
  record: HistoricalWeatherRecord;
  onViewDetails: (record: HistoricalWeatherRecord) => void;
}

/**
 * Compact stacked card rendered on tablet & mobile instead of the wide table.
 */
export function WeatherHistoryRecordCard({
  record,
  onViewDetails,
}: WeatherHistoryRecordCardProps) {
  const statusTone =
    record.status === "Cold Alert"
      ? "amber"
      : record.status === "Normal"
        ? "sage"
        : "neutral";

  return (
    <DashboardCard padding="md" className="space-y-3.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-sm font-bold text-shelter-charcoal">
            {record.fullDateLabel}
          </p>
          <p className="text-xs font-medium text-shelter-charcoal/65">
            {record.condition}
          </p>
        </div>
        <StatusBadge tone={statusTone} dot>
          {record.status}
        </StatusBadge>
      </div>

      <dl className="grid grid-cols-3 gap-2 rounded-xl border border-shelter-sage bg-shelter-cream/65 p-3 text-center">
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
            Min
          </dt>
          <dd className="mt-0.5 text-sm font-bold tabular-nums text-shelter-forest">
            {formatMeasurement(record.minTempC, "°C")}
          </dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
            Max
          </dt>
          <dd className="mt-0.5 text-sm font-bold tabular-nums text-shelter-charcoal">
            {formatMeasurement(record.maxTempC, "°C")}
          </dd>
        </div>
        <div>
          <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
            Avg
          </dt>
          <dd className="mt-0.5 text-sm font-bold tabular-nums text-shelter-charcoal/85">
            {formatMeasurement(record.avgTempC, "°C", 1)}
          </dd>
        </div>
      </dl>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-shelter-sage pt-3">
        <div className="flex items-center gap-3 text-xs font-medium text-shelter-charcoal/70">
          <span className="inline-flex items-center gap-1">
            <Wind className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
            {formatMeasurement(record.windKph, " km/h")}
          </span>
          <span className="inline-flex items-center gap-1">
            <Droplets className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
            {formatMeasurement(record.humidityPct, "%")}
          </span>
        </div>

        <button
          type="button"
          onClick={() => onViewDetails(record)}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-shelter-sage bg-shelter-white px-3 text-xs font-semibold text-shelter-forest transition-colors hover:bg-shelter-cream"
        >
          <Eye className="h-3.5 w-3.5" strokeWidth={1.85} aria-hidden="true" />
          <span>View Details</span>
        </button>
      </div>
    </DashboardCard>
  );
}
