import {
  CloudSnow,
  Droplets,
  MapPin,
  Thermometer,
  ThermometerSnowflake,
  ThermometerSun,
  Wind,
} from "lucide-react";
import type { DemoCurrentWeather } from "../../data/weatherDemoData";
import { formatMeasurement } from "../../services/weatherAdapters";

export interface WeatherOverviewCardProps {
  weather: DemoCurrentWeather;
  lastUpdated: string;
  dataSourceLabel?: string;
  isColdNightActive?: boolean;
}

/**
 * Hero weather overview card featuring Forest Green top panel, prominent temperature
 * typography, Amber highlights, and crisp White metric sections.
 */
export function WeatherOverviewCard({
  weather,
  lastUpdated,
  dataSourceLabel = "Demo Data",
  isColdNightActive = true,
}: WeatherOverviewCardProps) {
  const details = [
    {
      label: "Feels Like",
      value: formatMeasurement(weather.feelsLikeC, "°C"),
      icon: Thermometer,
    },
    {
      label: "Forecast Low",
      value: formatMeasurement(weather.forecastLowC, "°C"),
      icon: ThermometerSnowflake,
    },
    {
      label: "Forecast High",
      value: formatMeasurement(weather.forecastHighC, "°C"),
      icon: ThermometerSun,
    },
    {
      label: "Wind Speed",
      value: formatMeasurement(weather.windSpeedKph, " km/h"),
      icon: Wind,
    },
    {
      label: "Humidity",
      value: formatMeasurement(weather.humidityPct, "%"),
      icon: Droplets,
    },
  ];

  return (
    <section
      aria-labelledby="weather-overview-heading"
      className="flex h-full flex-col overflow-hidden rounded-2xl border border-shelter-forest bg-shelter-white shadow-shelter-card"
    >
      {/* Forest Green Hero Section */}
      <div className="bg-shelter-forest p-5 text-shelter-white sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-medium text-shelter-sage">
              <MapPin
                className="h-3.5 w-3.5 text-shelter-amber"
                strokeWidth={1.85}
                aria-hidden="true"
              />
              <span>{weather.locationLabel}</span>
            </div>
            <h2
              id="weather-overview-heading"
              className="text-lg font-bold tracking-tight text-shelter-white"
            >
              Current Shelter Weather
            </h2>
          </div>

          <span className="inline-flex items-center gap-1.5 rounded-full border border-shelter-amber/40 bg-shelter-amber/15 px-3 py-1 text-[11px] font-semibold text-shelter-amber">
            {dataSourceLabel}
          </span>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-6">
          <div className="flex items-center gap-4">
            <div
              className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl border border-shelter-white/15 bg-shelter-forest-hover text-shelter-amber sm:h-[72px] sm:w-[72px]"
              aria-hidden="true"
            >
              <CloudSnow className="h-8 w-8 sm:h-9 sm:w-9" strokeWidth={1.65} />
            </div>
            <div>
              <p className="text-5xl font-bold tracking-tight text-shelter-white sm:text-[3.75rem] sm:leading-none">
                {formatMeasurement(weather.temperatureC, "°C")}
              </p>
              <p className="mt-1.5 text-sm font-semibold text-shelter-amber">
                {weather.condition}
              </p>
            </div>
          </div>

          <div className="space-y-1.5 rounded-xl border border-shelter-white/10 bg-shelter-forest-hover/70 px-4 py-3 text-xs">
            <p className="font-medium text-shelter-sage/75">Last updated</p>
            <p className="font-semibold text-shelter-white">{lastUpdated}</p>
            {isColdNightActive ? (
              <span className="mt-1 inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-shelter-amber/45 bg-shelter-amber/20 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-shelter-amber">
                <span
                  className="h-1.5 w-1.5 shrink-0 rounded-full bg-shelter-amber"
                  aria-hidden="true"
                />
                <span>Cold-Night Active</span>
              </span>
            ) : (
              <span className="mt-1 inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-shelter-white/20 bg-shelter-white/10 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-shelter-sage">
                <span>Monitoring</span>
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Crisp White Telemetry Sections */}
      <div className="grid flex-1 grid-cols-2 gap-3 bg-shelter-white p-5 sm:grid-cols-3 sm:gap-4 sm:p-6 lg:grid-cols-5">
        {details.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.label}
              className="flex flex-col justify-between rounded-xl border border-shelter-sage bg-shelter-cream/65 p-3.5"
            >
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/65">
                <Icon
                  className="h-3.5 w-3.5 shrink-0 text-shelter-forest"
                  strokeWidth={1.8}
                  aria-hidden="true"
                />
                <span className="truncate">{item.label}</span>
              </div>
              <p className="mt-2 text-lg font-bold tabular-nums text-shelter-charcoal">
                {item.value}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
