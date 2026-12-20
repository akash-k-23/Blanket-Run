import { Link } from "react-router-dom";
import {
  ArrowRight,
  Clock,
  CloudSnow,
  Droplets,
  ThermometerSnowflake,
  Wind,
} from "lucide-react";
import type { DemoWeatherSnapshot } from "../../data/dashboardDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";
import { buttonClasses } from "../ui/Button";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";
import { UrgencyBadge } from "../ui/UrgencyBadge";

export interface ColdNightAlertCardProps {
  weather: DemoWeatherSnapshot;
  dataSourceLabel?: string;
  dataSourceTone?: BadgeTone;
}

/**
 * Visually prominent Cold-Night Trigger weather card using warm Amber accents
 * over a crisp warm surface. Accepts optional provenance badge props so Demo Mode
 * and authenticated live weather modes are always labelled honestly.
 */
export function ColdNightAlertCard({
  weather,
  dataSourceLabel = "Demo Data",
  dataSourceTone = "neutral",
}: ColdNightAlertCardProps) {
  return (
    <section
      aria-labelledby="cold-night-alert-heading"
      className="flex h-full flex-col justify-between overflow-hidden rounded-2xl border border-shelter-amber/55 bg-shelter-white shadow-shelter-card"
    >
      {/* Top warm-tinted header & prominent temperature */}
      <div className="border-b border-shelter-amber/30 bg-shelter-amber/15 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3.5">
            <div
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-shelter-amber text-shelter-charcoal shadow-shelter-sm"
              aria-hidden="true"
            >
              <CloudSnow className="h-5 w-5" strokeWidth={2} />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2
                  id="cold-night-alert-heading"
                  className="text-lg font-bold tracking-tight text-shelter-charcoal"
                >
                  Cold-Night Alert
                </h2>
                <StatusBadge tone={dataSourceTone} size="sm">
                  {dataSourceLabel}
                </StatusBadge>
              </div>
              <p className="mt-0.5 text-sm text-shelter-charcoal/70">
                Weather conditions around your shelter.
              </p>
            </div>
          </div>

          {weather.urgency !== null ? (
            <UrgencyBadge level={weather.urgency} size="md" showPrefix />
          ) : (
            <StatusBadge tone="neutral" size="md" dot>
              Urgency: Unavailable
            </StatusBadge>
          )}
        </div>

        {/* Hero temperature + forecast low row */}
        <div className="mt-6 flex flex-wrap items-end justify-between gap-4">
          <div className="flex items-baseline gap-3">
            <span className="text-5xl font-bold tracking-tight text-shelter-charcoal sm:text-[3.5rem] sm:leading-none">
              {formatMeasurement(weather.currentTempC, "°C")}
            </span>
            <div className="space-y-0.5 pb-1">
              <p className="text-sm font-semibold text-shelter-charcoal">
                {weather.condition}
              </p>
              <p className="text-xs font-medium text-shelter-charcoal/70">
                Forecast low:{" "}
                <span className="font-bold text-shelter-forest">
                  {formatMeasurement(weather.forecastLowC, "°C")}
                </span>
                {weather.forecastHighC !== undefined && (
                  <>
                    {" · "}high:{" "}
                    <span className="font-bold text-shelter-charcoal">
                      {formatMeasurement(weather.forecastHighC, "°C")}
                    </span>
                  </>
                )}
              </p>
            </div>
          </div>

          <div className="inline-flex items-center gap-1.5 rounded-full border border-shelter-amber/45 bg-shelter-white px-3 py-1 text-[11px] font-medium text-shelter-charcoal/75">
            <Clock className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
            <span>Updated {weather.lastUpdated}</span>
          </div>
        </div>
      </div>

      {/* Metrics, advisory message, and navigation CTA */}
      <div className="flex flex-1 flex-col justify-between p-5 sm:p-6">
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
            <div className="rounded-xl border border-shelter-sage bg-shelter-cream px-3 py-2.5">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/65">
                <ThermometerSnowflake className="h-3.5 w-3.5 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                <span className="truncate">Low</span>
              </div>
              <p className="mt-1 text-sm font-bold text-shelter-charcoal sm:text-base">
                {formatMeasurement(weather.forecastLowC, "°C")}
              </p>
            </div>

            <div className="rounded-xl border border-shelter-sage bg-shelter-cream px-3 py-2.5">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/65">
                <Wind className="h-3.5 w-3.5 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                <span className="truncate">Wind</span>
              </div>
              <p className="mt-1 text-sm font-bold text-shelter-charcoal sm:text-base">
                {formatMeasurement(weather.windSpeedKph, " km/h")}
              </p>
            </div>

            <div className="rounded-xl border border-shelter-sage bg-shelter-cream px-3 py-2.5">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/65">
                <Droplets className="h-3.5 w-3.5 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                <span className="truncate">Humidity</span>
              </div>
              <p className="mt-1 text-sm font-bold text-shelter-charcoal sm:text-base">
                {formatMeasurement(weather.humidityPct, "%")}
              </p>
            </div>
          </div>

          <p className="rounded-xl border border-shelter-sage bg-shelter-sage/55 px-4 py-3 text-xs leading-relaxed text-shelter-charcoal/85 sm:text-[13px]">
            {weather.advisoryMessage}
          </p>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-shelter-sage pt-4">
          <p className="text-xs font-medium text-shelter-charcoal/60">
            {weather.locationLabel}
          </p>
          <Link
            to="/shelters/cold-night"
            className={buttonClasses({ variant: "primary", size: "md" })}
          >
            <span>View Weather Details</span>
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  );
}
