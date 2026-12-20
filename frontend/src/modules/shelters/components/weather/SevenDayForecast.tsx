import {
  Cloud,
  CloudFog,
  CloudSnow,
  CloudSun,
  Sun,
  Wind,
} from "lucide-react";
import {
  isColdNightTemp,
  type DemoForecastDay,
  type ForecastIconType,
} from "../../data/weatherDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";
import { cn } from "../ui/cn";

export interface SevenDayForecastProps {
  days: DemoForecastDay[];
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
}

function ForecastIcon({
  type,
  highlighted,
}: {
  type: ForecastIconType;
  highlighted: boolean;
}) {
  const iconClass = cn(
    "h-5 w-5",
    highlighted ? "text-shelter-charcoal" : "text-shelter-forest"
  );
  switch (type) {
    case "cloud-snow":
      return <CloudSnow className={iconClass} strokeWidth={1.75} />;
    case "wind":
      return <Wind className={iconClass} strokeWidth={1.75} />;
    case "cloud-fog":
      return <CloudFog className={iconClass} strokeWidth={1.75} />;
    case "sun":
      return <Sun className={iconClass} strokeWidth={1.75} />;
    case "cloud-sun":
      return <CloudSun className={iconClass} strokeWidth={1.75} />;
    case "cloud":
    default:
      return <Cloud className={iconClass} strokeWidth={1.75} />;
  }
}

/**
 * Compact 7-day forecast cards:
 * - Horizontal row (`lg:grid-cols-7`) on desktop
 * - Responsive wrapping grid on tablet
 * - Locally scrollable horizontal strip on mobile (no page overflow)
 */
export function SevenDayForecast({
  days,
  dataSourceLabel = "Sample Forecast",
  dataSourceTone = "neutral",
}: SevenDayForecastProps) {
  return (
    <DashboardCard
      padding="lg"
      title="7-Day Temperature Forecast"
      description="Days with overnight lows at or below 5°C are highlighted in Amber."
      action={<StatusBadge tone={dataSourceTone}>{dataSourceLabel}</StatusBadge>}
    >
      <div className="overflow-x-auto pb-1">
        <div className="flex gap-3 sm:grid sm:grid-cols-4 lg:grid-cols-7">
          {days.map((day) => {
            const isCold = day.isColdHighlight && isColdNightTemp(day.minTempC);
            return (
              <article
                key={day.id}
                className={cn(
                  "flex min-w-[126px] shrink-0 flex-col items-center justify-between rounded-2xl border p-4 text-center transition-colors sm:min-w-0",
                  isCold
                    ? "border-shelter-amber/55 bg-shelter-amber/15"
                    : "border-shelter-sage bg-shelter-cream/55"
                )}
              >
                <div>
                  <p className="text-sm font-bold text-shelter-charcoal">
                    {day.day}
                  </p>
                  <p className="text-[11px] font-medium text-shelter-charcoal/60">
                    {day.dateLabel}
                  </p>
                </div>

                <div
                  className={cn(
                    "my-3 flex h-10 w-10 items-center justify-center rounded-xl",
                    isCold
                      ? "bg-shelter-amber text-shelter-charcoal"
                      : "bg-shelter-white border border-shelter-sage"
                  )}
                  aria-hidden="true"
                >
                  <ForecastIcon type={day.icon} highlighted={isCold} />
                </div>

                <div className="space-y-1">
                  <p className="text-xs font-medium text-shelter-charcoal/70">
                    {day.condition}
                  </p>
                  <div className="flex items-center justify-center gap-2 text-sm tabular-nums">
                    <span className="font-bold text-shelter-charcoal">
                      {formatMeasurement(day.maxTempC, "°")}
                    </span>
                    <span className="text-shelter-charcoal/35">/</span>
                    <span className="font-semibold text-shelter-forest">
                      {formatMeasurement(day.minTempC, "°")}
                    </span>
                  </div>
                  {isCold && (
                    <span className="mt-1 inline-block rounded-full bg-shelter-forest px-2 py-0.5 text-[10px] font-semibold text-shelter-white">
                      Cold Night
                    </span>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </DashboardCard>
  );
}
