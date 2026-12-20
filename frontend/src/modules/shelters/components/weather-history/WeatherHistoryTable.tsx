import { Eye } from "lucide-react";
import type { HistoricalWeatherRecord } from "../../data/weatherHistoryDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge } from "../ui/StatusBadge";

export interface WeatherHistoryTableProps {
  records: HistoricalWeatherRecord[];
  onViewDetails: (record: HistoricalWeatherRecord) => void;
}

/**
 * Full-width desktop historical weather records table.
 */
export function WeatherHistoryTable({
  records,
  onViewDetails,
}: WeatherHistoryTableProps) {
  return (
    <DashboardCard padding="none" className="hidden overflow-hidden lg:block">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[860px] border-collapse text-left">
          <thead>
            <tr className="border-b border-shelter-sage bg-shelter-cream/55 text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/60">
              <th className="py-3.5 pl-6 pr-3">Date</th>
              <th className="px-3 py-3.5">Condition</th>
              <th className="px-3 py-3.5 text-right">Min Temp</th>
              <th className="px-3 py-3.5 text-right">Max Temp</th>
              <th className="px-3 py-3.5 text-right">Avg Temp</th>
              <th className="px-3 py-3.5 text-right">Wind</th>
              <th className="px-3 py-3.5 text-right">Humidity</th>
              <th className="px-3 py-3.5">Status</th>
              <th className="py-3.5 pl-3 pr-6 text-right">Action</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-shelter-sage text-sm">
            {records.map((record) => {
              const statusTone =
                record.status === "Cold Alert"
                  ? "amber"
                  : record.status === "Normal"
                    ? "sage"
                    : "neutral";
              return (
                <tr
                  key={record.id}
                  className="transition-colors duration-100 hover:bg-shelter-cream/55"
                >
                  <td className="whitespace-nowrap py-3.5 pl-6 pr-3 font-semibold text-shelter-charcoal">
                    {record.fullDateLabel}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5 text-shelter-charcoal/80">
                    {record.condition}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5 text-right font-bold tabular-nums text-shelter-forest">
                    {formatMeasurement(record.minTempC, "°C")}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5 text-right font-semibold tabular-nums text-shelter-charcoal">
                    {formatMeasurement(record.maxTempC, "°C")}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5 text-right font-medium tabular-nums text-shelter-charcoal/80">
                    {formatMeasurement(record.avgTempC, "°C", 1)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5 text-right text-xs font-medium tabular-nums text-shelter-charcoal/70">
                    {formatMeasurement(record.windKph, " km/h")}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5 text-right text-xs font-medium tabular-nums text-shelter-charcoal/70">
                    {formatMeasurement(record.humidityPct, "%")}
                  </td>
                  <td className="whitespace-nowrap px-3 py-3.5">
                    <StatusBadge tone={statusTone} dot>
                      {record.status}
                    </StatusBadge>
                  </td>
                  <td className="whitespace-nowrap py-3.5 pl-3 pr-6 text-right">
                    <button
                      type="button"
                      onClick={() => onViewDetails(record)}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-shelter-sage bg-shelter-white px-2.5 text-xs font-semibold text-shelter-forest transition-colors hover:border-shelter-forest/30 hover:bg-shelter-cream"
                    >
                      <Eye className="h-3.5 w-3.5" strokeWidth={1.85} aria-hidden="true" />
                      <span>View Details</span>
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </DashboardCard>
  );
}
