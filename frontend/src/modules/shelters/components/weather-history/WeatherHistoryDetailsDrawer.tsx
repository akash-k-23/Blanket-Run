import { useEffect } from "react";
import { CloudSnow, Droplets, Wind, X } from "lucide-react";
import type { HistoricalWeatherRecord } from "../../data/weatherHistoryDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { SecondaryButton } from "../ui/SecondaryButton";
import { StatusBadge } from "../ui/StatusBadge";

export interface WeatherHistoryDetailsDrawerProps {
  record: HistoricalWeatherRecord | null;
  onClose: () => void;
}

/**
 * Right-side details drawer on desktop (`md+`) and bottom-sheet panel on mobile (`<md`).
 */
export function WeatherHistoryDetailsDrawer({
  record,
  onClose,
}: WeatherHistoryDetailsDrawerProps) {
  useEffect(() => {
    if (!record) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [record, onClose]);

  if (!record) return null;

  const statusTone =
    record.status === "Cold Alert"
      ? "amber"
      : record.status === "Normal"
        ? "sage"
        : "neutral";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="wh-details-title"
      className="fixed inset-0 z-50 flex items-end justify-center md:items-stretch md:justify-end"
    >
      <div
        onClick={onClose}
        className="absolute inset-0 bg-shelter-charcoal/50"
      />

      <aside className="relative z-10 flex max-h-[92vh] w-full flex-col rounded-t-2xl border-t border-shelter-sage bg-shelter-white shadow-shelter-dropdown md:h-full md:max-h-none md:max-w-[440px] md:rounded-none md:border-l md:border-t-0">
        {/* Header */}
        <div className="flex shrink-0 items-start justify-between gap-3 border-b border-shelter-sage bg-shelter-cream/65 px-5 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-shelter-forest text-shelter-amber">
              <CloudSnow className="h-5 w-5" strokeWidth={1.85} aria-hidden="true" />
            </div>
            <div>
              <p className="font-mono text-xs font-bold text-shelter-forest">
                {record.id}
              </p>
              <h2
                id="wh-details-title"
                className="text-lg font-bold tracking-tight text-shelter-charcoal"
              >
                {record.fullDateLabel}
              </h2>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close weather details"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-shelter-charcoal/60 transition-colors hover:bg-shelter-sage hover:text-shelter-charcoal"
          >
            <X className="h-4 w-4" strokeWidth={1.85} />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-5 py-5 sm:px-6">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone={statusTone} size="md" dot>
              {record.status}
            </StatusBadge>
            <StatusBadge tone="neutral" size="md">
              {record.condition}
            </StatusBadge>
            <StatusBadge tone="neutral" size="md">
              Demo Data
            </StatusBadge>
          </div>

          {/* Temperatures grid */}
          <dl className="grid grid-cols-3 gap-3 rounded-2xl border border-shelter-sage bg-shelter-cream/60 p-4 text-center">
            <div>
              <dt className="text-[11px] font-medium text-shelter-charcoal/60">
                Minimum
              </dt>
              <dd className="mt-1 text-2xl font-bold tabular-nums text-shelter-forest">
                {formatMeasurement(record.minTempC, "°C")}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-medium text-shelter-charcoal/60">
                Maximum
              </dt>
              <dd className="mt-1 text-2xl font-bold tabular-nums text-shelter-charcoal">
                {formatMeasurement(record.maxTempC, "°C")}
              </dd>
            </div>
            <div>
              <dt className="text-[11px] font-medium text-shelter-charcoal/60">
                Average
              </dt>
              <dd className="mt-1 text-2xl font-bold tabular-nums text-shelter-charcoal/85">
                {formatMeasurement(record.avgTempC, "°C", 1)}
              </dd>
            </div>
          </dl>

          {/* Wind & Humidity */}
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-shelter-sage bg-shelter-white p-3.5">
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/60">
                <Wind className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                Wind Speed
              </p>
              <p className="mt-1 text-base font-bold tabular-nums text-shelter-charcoal">
                {formatMeasurement(record.windKph, " km/h")}
              </p>
            </div>

            <div className="rounded-xl border border-shelter-sage bg-shelter-white p-3.5">
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/60">
                <Droplets className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                Humidity
              </p>
              <p className="mt-1 text-base font-bold tabular-nums text-shelter-charcoal">
                {formatMeasurement(record.humidityPct, "%")}
              </p>
            </div>
          </div>

          {/* Explanatory description */}
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-[0.1em] text-shelter-charcoal/60">
              Condition Summary
            </h3>
            <p className="rounded-2xl border border-shelter-sage bg-shelter-cream/50 p-4 text-sm leading-relaxed text-shelter-charcoal/85">
              {record.summaryNote}
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="flex shrink-0 justify-end border-t border-shelter-sage bg-shelter-white px-5 py-4 sm:px-6">
          <SecondaryButton onClick={onClose}>Close</SecondaryButton>
        </div>
      </aside>
    </div>
  );
}
