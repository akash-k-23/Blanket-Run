import { CalendarDays, RotateCcw } from "lucide-react";
import {
  HISTORY_MAX_DATE,
  HISTORY_MIN_DATE,
} from "../../data/weatherHistoryDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { SecondaryButton } from "../ui/SecondaryButton";
import { cn } from "../ui/cn";

export type DateRangePreset = "7d" | "14d" | "30d" | "custom";

export interface WeatherHistoryFiltersProps {
  preset: DateRangePreset;
  onPresetChange: (preset: DateRangePreset) => void;
  startDate: string;
  endDate: string;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
  validationError: string | null;
  onReset: () => void;
  minDate?: string;
  maxDate?: string;
  rangeLabel?: string;
}

const PRESETS: Array<{ id: DateRangePreset; label: string }> = [
  { id: "7d", label: "Last 7 Days" },
  { id: "14d", label: "Last 14 Days" },
  { id: "30d", label: "Last 30 Days" },
  { id: "custom", label: "Custom Range" },
];

const dateInputClass =
  "h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/65 px-3 text-xs font-medium text-shelter-charcoal transition-colors focus:border-shelter-forest focus:bg-shelter-white focus:outline-none focus:ring-2 focus:ring-shelter-forest/20 sm:w-44";

/**
 * Date range selector with preset buttons, custom native date inputs,
 * inline start/end validation, and reset control.
 */
export function WeatherHistoryFilters({
  preset,
  onPresetChange,
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  validationError,
  onReset,
  minDate = HISTORY_MIN_DATE,
  maxDate = HISTORY_MAX_DATE,
  rangeLabel,
}: WeatherHistoryFiltersProps) {
  const isCustomOrModified = preset !== "30d";
  const displayRangeLabel =
    rangeLabel ?? `Demo Window: ${HISTORY_MIN_DATE} to ${HISTORY_MAX_DATE}`;

  return (
    <DashboardCard padding="sm">
      <div className="flex flex-col gap-3">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Preset tabs */}
          <div
            role="tablist"
            aria-label="Historical weather date range"
            className="flex flex-wrap gap-1.5"
          >
            {PRESETS.map((item) => {
              const isActive = preset === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => onPresetChange(item.id)}
                  className={cn(
                    "inline-flex h-9 items-center rounded-xl px-3.5 text-xs font-semibold transition-colors duration-150",
                    "focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25",
                    isActive
                      ? "bg-shelter-forest text-shelter-white shadow-shelter-sm"
                      : "border border-shelter-sage bg-shelter-cream/60 text-shelter-charcoal/75 hover:bg-shelter-sage hover:text-shelter-charcoal"
                  )}
                >
                  {item.label}
                </button>
              );
            })}
          </div>

          {/* Range readout + Reset */}
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-xl border border-shelter-sage bg-shelter-cream/55 px-3 py-1.5 text-xs font-medium text-shelter-charcoal/75">
              <CalendarDays
                className="h-3.5 w-3.5 text-shelter-forest"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <span>{displayRangeLabel}</span>
            </span>

            {isCustomOrModified && (
              <SecondaryButton
                size="sm"
                tone="sage"
                onClick={onReset}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.9} />}
              >
                Reset Range
              </SecondaryButton>
            )}
          </div>
        </div>

        {/* Custom range inputs */}
        {preset === "custom" && (
          <div className="border-t border-shelter-sage pt-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <div>
                <label
                  htmlFor="wh-start-date"
                  className="mb-1 block text-[11px] font-semibold text-shelter-charcoal/70"
                >
                  Start Date
                </label>
                <input
                  id="wh-start-date"
                  type="date"
                  value={startDate}
                  min={minDate}
                  max={maxDate}
                  onChange={(e) => onStartDateChange(e.target.value)}
                  className={dateInputClass}
                />
              </div>

              <div>
                <label
                  htmlFor="wh-end-date"
                  className="mb-1 block text-[11px] font-semibold text-shelter-charcoal/70"
                >
                  End Date
                </label>
                <input
                  id="wh-end-date"
                  type="date"
                  value={endDate}
                  min={minDate}
                  max={maxDate}
                  onChange={(e) => onEndDateChange(e.target.value)}
                  className={dateInputClass}
                />
              </div>

              <SecondaryButton
                size="sm"
                onClick={onReset}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.9} />}
                className="h-10"
              >
                Clear Range
              </SecondaryButton>
            </div>

            {validationError && (
              <p
                role="alert"
                className="mt-2 text-xs font-semibold text-[#7A3528]"
              >
                {validationError}
              </p>
            )}
          </div>
        )}
      </div>
    </DashboardCard>
  );
}
