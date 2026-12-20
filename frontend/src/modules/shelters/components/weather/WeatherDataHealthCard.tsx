import { Activity, CalendarClock, Clock, RefreshCw, ShieldCheck } from "lucide-react";
import { FRESHNESS_THRESHOLD_MINUTES } from "../../data/weatherDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { PrimaryButton } from "../ui/PrimaryButton";
import { SecondaryButton } from "../ui/SecondaryButton";
import { StaleWeatherBanner } from "../ui/StaleWeatherBanner";
import { StatusBadge } from "../ui/StatusBadge";

export interface WeatherDataHealthCardProps {
  lastUpdated: string;
  nextScheduledUpdate: string;
  isStale: boolean;
  isRefreshing: boolean;
  onRefresh: () => void;
  onToggleStaleDemo: () => void;
  isLiveMode?: boolean;
  isMock?: boolean;
  thresholdMinutes?: number;
}

/**
 * Displays weather data freshness metadata, optional stale warning banner,
 * and demo controls to test refresh & stale-fallback UI states honestly.
 */
export function WeatherDataHealthCard({
  lastUpdated,
  nextScheduledUpdate,
  isStale,
  isRefreshing,
  onRefresh,
  onToggleStaleDemo,
  isLiveMode = false,
  isMock = false,
  thresholdMinutes = FRESHNESS_THRESHOLD_MINUTES,
}: WeatherDataHealthCardProps) {
  const statusLabel = isMock
    ? "Mock Fallback"
    : isStale
      ? "Stale Data"
      : isLiveMode
        ? "Fresh (Open-Meteo)"
        : "Fresh (Demo)";

  return (
    <DashboardCard
      padding="lg"
      className="flex h-full flex-col justify-between"
      title="Weather Data Health"
      description={
        isLiveMode
          ? `Freshness threshold configured at ${thresholdMinutes} minutes.`
          : `Freshness threshold configured at ${thresholdMinutes} minutes (demo simulation).`
      }
      action={
        <StatusBadge tone={isStale || isMock ? "amber" : "forest"} dot>
          {statusLabel}
        </StatusBadge>
      }
      footer={
        <div className="flex w-full flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
          {!isLiveMode ? (
            <SecondaryButton
              size="sm"
              tone="sage"
              onClick={onToggleStaleDemo}
              className="w-full sm:w-auto"
            >
              {isStale ? "Restore Fresh Demo" : "Simulate Stale Data"}
            </SecondaryButton>
          ) : (
            <span className="text-[11px] font-medium text-shelter-charcoal/60">
              {isMock
                ? "Using mock fallback data"
                : "Connected to weather API"}
            </span>
          )}

          <PrimaryButton
            size="sm"
            isLoading={isRefreshing}
            onClick={onRefresh}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={2} />}
            className="w-full sm:w-auto"
          >
            Refresh Weather
          </PrimaryButton>
        </div>
      }
    >
      <div className="space-y-4">
        {(isStale || isMock) && (
          <StaleWeatherBanner
            title={
              isMock
                ? "Mock Fallback Weather Warning"
                : "Stale Weather Data Warning"
            }
            message={
              isMock
                ? "External weather provider could not be reached. Displaying fallback data — not live conditions."
                : `The reading is older than ${thresholdMinutes} minutes. Last known urgency is preserved safely until fresh data arrives.`
            }
            lastUpdatedLabel={`Last recorded: ${lastUpdated}`}
          />
        )}

        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream/60 px-4 py-3">
            <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/75">
              <Clock className="h-4 w-4 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              Last Successful Update
            </span>
            <span className="text-right text-xs font-semibold text-shelter-charcoal">
              {lastUpdated}
            </span>
          </div>

          <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream/60 px-4 py-3">
            <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/75">
              <ShieldCheck className="h-4 w-4 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              Data Freshness
            </span>
            <StatusBadge tone={isStale ? "amber" : "solid-forest"} dot>
              {isStale ? "Older than threshold" : "Within threshold"}
            </StatusBadge>
          </div>

          <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream/60 px-4 py-3">
            <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/75">
              <Activity className="h-4 w-4 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              Monitoring Status
            </span>
            <span className="text-xs font-semibold text-shelter-forest">
              {isMock
                ? "Mock Fallback Active"
                : isStale
                  ? "Retaining Last Known"
                  : isLiveMode
                    ? "Active (API Mode)"
                    : "Active (Demo Mode)"}
            </span>
          </div>

          <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream/60 px-4 py-3">
            <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/75">
              <CalendarClock className="h-4 w-4 shrink-0 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              Next Scheduled Update
            </span>
            <span className="text-right text-xs font-semibold text-shelter-charcoal">
              {nextScheduledUpdate}
            </span>
          </div>
        </div>
      </div>
    </DashboardCard>
  );
}
