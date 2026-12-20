import { Clock, Database } from "lucide-react";
import type { WeatherMetadata } from "../../types";
import { formatUtcTimestamp } from "../../services/weatherAdapters";
import { StaleWeatherBanner } from "./StaleWeatherBanner";
import { StatusBadge } from "./StatusBadge";
import { cn } from "./cn";

export interface WeatherProvenanceBannerProps {
  metadata: WeatherMetadata | null | undefined;
  className?: string;
}

function formatCacheAge(seconds: number | null): string | null {
  if (seconds === null || !Number.isFinite(seconds) || seconds < 0) return null;
  if (seconds < 60) return `${Math.round(seconds)}s ago`;
  return `${Math.round(seconds / 60)}m ago`;
}

/**
 * Honest weather provenance indicator.
 * - `is_mock`: warns clearly that fallback/mock data is shown (never labelled live)
 * - `is_stale`: displays `StaleWeatherBanner` with retrieval timestamp
 * - `is_cached`: indicates cached response and age
 * - missing metadata: shows honest offline/unavailable badge
 */
export function WeatherProvenanceBanner({
  metadata,
  className,
}: WeatherProvenanceBannerProps) {
  if (!metadata) {
    return (
      <div className={cn("flex flex-wrap items-center gap-2", className)}>
        <StatusBadge tone="neutral" dot>
          Metadata Unavailable
        </StatusBadge>
      </div>
    );
  }

  const retrievedLabel = `Retrieved: ${formatUtcTimestamp(metadata.retrieved_at)}`;
  const cacheAgeLabel = formatCacheAge(metadata.cache_age_seconds);

  if (metadata.is_mock) {
    return (
      <StaleWeatherBanner
        className={className}
        title="Mock Fallback Weather Data"
        message={
          metadata.fallback_reason
            ? `Real weather data could not be retrieved (${metadata.fallback_reason}). Showing clearly labelled fallback data — not live conditions.`
            : "Real weather data could not be retrieved. Showing clearly labelled fallback data — not live conditions."
        }
        lastUpdatedLabel={retrievedLabel}
        action={
          <StatusBadge tone="amber" dot>
            Mock Fallback
          </StatusBadge>
        }
      />
    );
  }

  if (metadata.is_stale) {
    const staleMessage =
      metadata.is_cached && cacheAgeLabel
        ? `Showing last known cached reading (${cacheAgeLabel}) because the freshness threshold was exceeded.`
        : "Showing last known weather reading because the freshness threshold was exceeded.";
    return (
      <StaleWeatherBanner
        className={className}
        title="Stale Weather Data"
        message={staleMessage}
        lastUpdatedLabel={retrievedLabel}
        action={
          <StatusBadge tone="amber" dot>
            {metadata.is_cached ? "Stale · Cached" : "Stale"}
          </StatusBadge>
        }
      />
    );
  }

  return (
    <div
      className={cn(
        "flex flex-wrap items-center gap-2 rounded-xl border border-shelter-sage bg-shelter-white px-3.5 py-2 text-xs",
        className
      )}
    >
      <StatusBadge tone="forest" dot>
        Open-Meteo
      </StatusBadge>

      {metadata.is_cached && (
        <StatusBadge
          tone="sage"
          icon={<Database className="h-3 w-3" strokeWidth={1.85} />}
        >
          {cacheAgeLabel ? `Cached (${cacheAgeLabel})` : "Cached"}
        </StatusBadge>
      )}

      <span className="inline-flex items-center gap-1.5 font-medium text-shelter-charcoal/70">
        <Clock
          className="h-3.5 w-3.5 text-shelter-forest"
          strokeWidth={1.75}
          aria-hidden="true"
        />
        <span>{retrievedLabel}</span>
      </span>
    </div>
  );
}
