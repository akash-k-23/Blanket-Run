import { useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, Clock, RefreshCw, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  COLD_NIGHT_CRITICAL_THRESHOLD_C,
  DEMO_PREPAREDNESS_ITEMS,
  DEMO_SEVEN_DAY_FORECAST,
  FRESHNESS_THRESHOLD_MINUTES,
  INITIAL_CURRENT_WEATHER,
  INITIAL_WEATHER_ALERTS,
  isColdNightTemp,
  type DemoWeatherAlert,
} from "../data/weatherDemoData";
import {
  useShelterCurrentWeather,
  useShelterWeatherForecast,
} from "../hooks";
import {
  formatUtcTimestamp,
  mapDailyWeatherToForecastDay,
  mapLiveWeatherToMonitorCard,
} from "../services/weatherAdapters";
import {
  ErrorBanner,
  LoadingState,
  PageHeader,
  PrimaryButton,
  StatusBadge,
  WeatherProvenanceBanner,
  type BadgeTone,
} from "../components";
import { WeatherOverviewCard } from "../components/weather/WeatherOverviewCard";
import { ColdNightRiskCard } from "../components/weather/ColdNightRiskCard";
import { SevenDayForecast } from "../components/weather/SevenDayForecast";
import { TemperatureTrendChart } from "../components/weather/TemperatureTrendChart";
import { WeatherAlertsList } from "../components/weather/WeatherAlertsList";
import { WeatherDataHealthCard } from "../components/weather/WeatherDataHealthCard";
import { ResourcePreparednessCard } from "../components/weather/ResourcePreparednessCard";

function formatTimestamp(date: Date): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function ColdNightMonitorPage() {
  const { isAuthenticated, token } = useAuth();
  // Live API mode only activates when genuine authentication state is present.
  // While Member 1's auth remains a scaffold, Demo Mode runs safely with zero requests.
  const isLiveMode = isAuthenticated && Boolean(token);

  const currentQuery = useShelterCurrentWeather({ enabled: isLiveMode });
  const forecastQuery = useShelterWeatherForecast({
    enabled: isLiveMode,
    days: 7,
  });

  const [lastUpdatedDate, setLastUpdatedDate] = useState<Date>(() => new Date());
  const [isDemoStale, setIsDemoStale] = useState(false);
  const [isDemoRefreshing, setIsDemoRefreshing] = useState(false);
  const [alerts, setAlerts] = useState<DemoWeatherAlert[]>(
    INITIAL_WEATHER_ALERTS
  );
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const refreshTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (refreshTimerRef.current !== null) {
        window.clearTimeout(refreshTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (!toastMessage) return;
    const timer = window.setTimeout(() => setToastMessage(null), 3500);
    return () => window.clearTimeout(timer);
  }, [toastMessage]);

  const liveMetadata = currentQuery.data?.weather.metadata ?? null;
  const forecastMetadata = forecastQuery.data?.forecast.metadata ?? null;
  const showSeparateForecastBanner =
    isLiveMode &&
    forecastMetadata !== null &&
    (forecastMetadata.is_mock || forecastMetadata.is_stale) &&
    (!liveMetadata ||
      forecastMetadata.is_mock !== liveMetadata.is_mock ||
      forecastMetadata.is_stale !== liveMetadata.is_stale);

  const liveForecastDays = useMemo(() => {
    const days = forecastQuery.data?.forecast.days ?? [];
    return days.map((item, idx) => mapDailyWeatherToForecastDay(item, idx));
  }, [forecastQuery.data]);

  const liveCurrentCard = useMemo(() => {
    if (!currentQuery.data) return null;
    const todayRaw = forecastQuery.data?.forecast.days[0] ?? null;
    return mapLiveWeatherToMonitorCard(currentQuery.data, todayRaw);
  }, [currentQuery.data, forecastQuery.data]);

  const displayedCurrent = isLiveMode
    ? liveCurrentCard
    : INITIAL_CURRENT_WEATHER;
  const displayedForecast = isLiveMode ? liveForecastDays : DEMO_SEVEN_DAY_FORECAST;

  const isStale = isLiveMode
    ? Boolean(liveMetadata?.is_stale)
    : isDemoStale;
  const isMock = isLiveMode ? Boolean(liveMetadata?.is_mock) : false;
  const thresholdMinutes =
    liveMetadata?.stale_threshold_minutes ?? FRESHNESS_THRESHOLD_MINUTES;

  const lastUpdatedLabel = isLiveMode
    ? liveMetadata
      ? formatUtcTimestamp(liveMetadata.retrieved_at)
      : "Awaiting sync"
    : formatTimestamp(lastUpdatedDate);

  const nextScheduledLabel = isLiveMode
    ? liveMetadata
      ? formatUtcTimestamp(
          new Date(
            new Date(liveMetadata.retrieved_at).getTime() +
              thresholdMinutes * 60_000
          ).toISOString()
        )
      : "Scheduled upon sync"
    : formatTimestamp(
        new Date(lastUpdatedDate.getTime() + FRESHNESS_THRESHOLD_MINUTES * 60_000)
      );

  const isRefreshing = isLiveMode
    ? currentQuery.isLoading || forecastQuery.isLoading
    : isDemoRefreshing;

  const isInitialLiveLoading =
    isLiveMode &&
    !currentQuery.data &&
    !forecastQuery.data &&
    (currentQuery.isLoading || forecastQuery.isLoading);

  const handleRefreshWeather = () => {
    if (isLiveMode) {
      currentQuery.retry();
      forecastQuery.retry();
      return;
    }

    if (isDemoRefreshing) return;
    setIsDemoRefreshing(true);

    refreshTimerRef.current = window.setTimeout(() => {
      setLastUpdatedDate(new Date());
      setIsDemoStale(false);
      setIsDemoRefreshing(false);
      setToastMessage(
        "Demonstration weather timestamp refreshed (no live API call)."
      );
      refreshTimerRef.current = null;
    }, 550);
  };

  const handleToggleAlertRead = (id: string) => {
    setAlerts((prev) =>
      prev.map((alert) =>
        alert.id === id ? { ...alert, isRead: !alert.isRead } : alert
      )
    );
  };

  const handleMarkAllRead = () => {
    setAlerts((prev) => prev.map((alert) => ({ ...alert, isRead: true })));
    setToastMessage("All weather alerts marked as read.");
  };

  const handleToggleStaleDemo = () => {
    setIsDemoStale((prev) => {
      const next = !prev;
      if (next) {
        setLastUpdatedDate(
          new Date(Date.now() - (FRESHNESS_THRESHOLD_MINUTES + 35) * 60_000)
        );
        setToastMessage("Simulated stale weather state (>60 min old).");
      } else {
        setLastUpdatedDate(new Date());
        setToastMessage("Restored fresh demonstration weather state.");
      }
      return next;
    });
  };

  const overviewSourceLabel = isLiveMode
    ? !liveMetadata
      ? currentQuery.isLoading
        ? "Syncing"
        : "Unavailable"
      : isMock
        ? "Mock Fallback"
        : isStale
          ? liveMetadata.is_cached
            ? "Stale · Cached"
            : "Stale Data"
          : liveMetadata.is_cached
            ? "Open-Meteo · Cached"
            : "Open-Meteo"
    : "Demo Data";

  const forecastSourceLabel: string | undefined = isLiveMode
    ? !forecastMetadata
      ? forecastQuery.isLoading
        ? "Syncing"
        : "Unavailable"
      : forecastMetadata.is_mock
        ? "Mock Fallback"
        : forecastMetadata.is_stale
          ? forecastMetadata.is_cached
            ? "Stale · Cached"
            : "Stale Data"
          : forecastMetadata.is_cached
            ? "Open-Meteo · Cached"
            : "Open-Meteo"
    : undefined;

  const forecastSourceTone: BadgeTone | undefined = isLiveMode
    ? !forecastMetadata
      ? "neutral"
      : forecastMetadata.is_mock || forecastMetadata.is_stale
        ? "amber"
        : "forest"
    : undefined;

  const forecastChartDescription: string | undefined = isLiveMode
    ? forecastMetadata?.is_mock
      ? `Daily minimum and maximum fallback temperatures (°C) with the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night guide (not live weather).`
      : `Daily minimum and maximum forecast temperatures (°C) with the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night guide.`
    : undefined;

  const riskCardProps = isLiveMode
    ? {
        dataSourceLabel: forecastSourceLabel ?? "Unavailable",
        dataSourceTone: forecastSourceTone ?? ("neutral" as BadgeTone),
        description: forecastMetadata?.is_mock
          ? "Qualitative winter urgency summary based on mock fallback forecast values (not live conditions)."
          : !forecastMetadata
            ? "Forecast minimum temperature is unavailable; Cold-Night urgency cannot be determined yet."
            : "Qualitative winter urgency summary derived from forecast minimum temperature.",
        footerNote: forecastMetadata?.is_mock
          ? "Fallback indicator — external weather provider could not be reached."
          : "Qualitative indicator derived from API forecast data — not an official weather advisory.",
      }
    : {};

  const isColdNightActive =
    displayedCurrent !== null &&
    isColdNightTemp(displayedCurrent.forecastLowC);

  const headerBadge = isLiveMode ? (
    !liveMetadata ? (
      <StatusBadge tone="neutral" size="md">
        {currentQuery.isLoading ? "Syncing" : "Unavailable"}
      </StatusBadge>
    ) : isMock ? (
      <StatusBadge tone="amber" size="md" dot>
        Mock Fallback
      </StatusBadge>
    ) : isStale ? (
      <StatusBadge tone="amber" size="md" dot>
        {liveMetadata.is_cached ? "Stale · Cached" : "Stale Data"}
      </StatusBadge>
    ) : (
      <StatusBadge tone="forest" size="md" dot>
        Authenticated API
      </StatusBadge>
    )
  ) : (
    <StatusBadge tone="neutral" size="md">
      Demo Data
    </StatusBadge>
  );

  return (
    <div className="space-y-6 sm:space-y-8">
      {/* 1. Page Header */}
      <PageHeader
        eyebrow="External Telemetry"
        title="Cold-Night Monitor"
        description="Monitor weather conditions and understand winter urgency around your shelter."
        badge={headerBadge}
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex h-10 items-center gap-2 rounded-xl border border-shelter-sage bg-shelter-white px-3.5 text-xs font-medium text-shelter-charcoal/75 shadow-shelter-sm">
              <Clock
                className="h-4 w-4 shrink-0 text-shelter-forest"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <span>{lastUpdatedLabel}</span>
            </div>

            <PrimaryButton
              isLoading={isRefreshing}
              onClick={handleRefreshWeather}
              leftIcon={<RefreshCw className="h-4 w-4" strokeWidth={1.85} />}
            >
              Refresh Weather
            </PrimaryButton>
          </div>
        }
      />

      {/* Live provenance banners */}
      {isLiveMode && liveMetadata && (
        <WeatherProvenanceBanner metadata={liveMetadata} />
      )}
      {showSeparateForecastBanner && forecastMetadata && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/60">
            Forecast Data Notice
          </p>
          <WeatherProvenanceBanner metadata={forecastMetadata} />
        </div>
      )}

      {/* Live API error banners */}
      {isLiveMode && currentQuery.isError && currentQuery.error && (
        <ErrorBanner
          title="Unable to load current shelter weather"
          message={currentQuery.error.message}
          errorCode={currentQuery.error.errorCode}
          isRetrying={currentQuery.isLoading}
          onRetry={currentQuery.retry}
        />
      )}
      {isLiveMode && forecastQuery.isError && forecastQuery.error && (
        <ErrorBanner
          title="Unable to load 7-day forecast"
          message={forecastQuery.error.message}
          errorCode={forecastQuery.error.errorCode}
          isRetrying={forecastQuery.isLoading}
          onRetry={forecastQuery.retry}
        />
      )}

      {/* 2 & 3. Main Weather Overview + Cold-Night Risk Assessment */}
      {isInitialLiveLoading ? (
        <LoadingState
          label="Loading shelter weather monitor..."
          description="Retrieving current conditions and 7-day forecast for your shelter."
        />
      ) : displayedCurrent !== null ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <WeatherOverviewCard
              // WeatherOverviewCard does not read or display `urgency`; satisfy untouched prop type.
              weather={{
                ...displayedCurrent,
                urgency: displayedCurrent.urgency ?? "low",
              }}
              lastUpdated={lastUpdatedLabel}
              dataSourceLabel={overviewSourceLabel}
              isColdNightActive={isColdNightActive}
            />
          </div>
          <div className="lg:col-span-5">
            <ColdNightRiskCard
              weather={displayedCurrent}
              isStale={isStale}
              {...riskCardProps}
            />
          </div>
        </div>
      ) : null}

      {/* 4. Seven-Day Temperature Forecast */}
      {!isInitialLiveLoading &&
        (!isLiveMode || !forecastQuery.isError || forecastQuery.data !== null) && (
          <SevenDayForecast
            days={displayedForecast}
            dataSourceLabel={forecastSourceLabel}
            dataSourceTone={forecastSourceTone}
          />
        )}

      {/* 5. Temperature Trend Chart */}
      {!isInitialLiveLoading &&
        (!isLiveMode || !forecastQuery.isError || forecastQuery.data !== null) && (
          <TemperatureTrendChart
            days={displayedForecast}
            dataSourceLabel={forecastSourceLabel}
            dataSourceTone={forecastSourceTone}
            description={forecastChartDescription}
          />
        )}

      {/* 6 & 7. Weather Alerts (Demo Only) + Weather Data Health */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <WeatherAlertsList
            alerts={alerts}
            onToggleRead={handleToggleAlertRead}
            onMarkAllRead={handleMarkAllRead}
          />
        </div>
        <div className="lg:col-span-5">
          <WeatherDataHealthCard
            lastUpdated={lastUpdatedLabel}
            nextScheduledUpdate={nextScheduledLabel}
            isStale={isStale}
            isRefreshing={isRefreshing}
            onRefresh={handleRefreshWeather}
            onToggleStaleDemo={handleToggleStaleDemo}
            isLiveMode={isLiveMode}
            isMock={isMock}
            thresholdMinutes={thresholdMinutes}
          />
        </div>
      </div>

      {/* 8. Winter Resource Preparedness (Demo Only) */}
      <ResourcePreparednessCard items={DEMO_PREPAREDNESS_ITEMS} />

      {/* Toast Feedback */}
      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-20 right-4 z-[70] flex max-w-sm items-center gap-3 rounded-xl border border-shelter-forest bg-shelter-forest px-4 py-3 text-sm font-medium text-shelter-white shadow-shelter-dropdown md:bottom-6 md:right-6"
        >
          <CheckCircle2
            className="h-4 w-4 shrink-0 text-shelter-amber"
            strokeWidth={2}
            aria-hidden="true"
          />
          <span className="flex-1">{toastMessage}</span>
          <button
            type="button"
            onClick={() => setToastMessage(null)}
            aria-label="Dismiss notification"
            className="rounded-lg p-1 text-shelter-sage/80 transition-colors hover:bg-shelter-white/10 hover:text-shelter-white"
          >
            <X className="h-3.5 w-3.5" strokeWidth={2} />
          </button>
        </div>
      )}
    </div>
  );
}
