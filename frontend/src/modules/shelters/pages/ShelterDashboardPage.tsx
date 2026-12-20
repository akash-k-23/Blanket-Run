import { useMemo } from "react";
import { Link } from "react-router-dom";
import {
  Bell,
  CalendarDays,
  CheckCircle2,
  CloudOff,
  Layers,
  Package,
  Shirt,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  DEMO_DASHBOARD_STATS,
  DEMO_RECENT_ACTIVITY,
  DEMO_REQUIREMENT_PROGRESS,
  DEMO_URGENT_REQUIREMENTS,
  DEMO_WEATHER_SNAPSHOT,
  type DashboardStatItem,
} from "../data/dashboardDemoData";
import { isColdNightTemp } from "../data/weatherDemoData";
import {
  useShelterCurrentWeather,
  useShelterWeatherForecast,
} from "../hooks";
import { mapLiveWeatherToDashboardSnapshot } from "../services/weatherAdapters";
import {
  ColdNightAlertCard,
  DashboardCard,
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  RecentActivityCard,
  RequirementOverviewCard,
  StatCard,
  StatusBadge,
  UrgentRequirementsSection,
  WeatherProvenanceBanner,
  WeatherStatusSummaryCard,
  type BadgeTone,
} from "../components";
import { getInitials } from "../components/layout/UserProfileMenu";

const statIcons = {
  blankets: Layers,
  jackets: Shirt,
  pending: Package,
  delivered: CheckCircle2,
} as const;

function getStatBadge(id: DashboardStatItem["id"]) {
  switch (id) {
    case "blankets":
      return <StatusBadge tone="forest">Active</StatusBadge>;
    case "jackets":
      return <StatusBadge tone="amber-soft">Winter</StatusBadge>;
    case "pending":
      return <StatusBadge tone="neutral">Queued</StatusBadge>;
    case "delivered":
      return <StatusBadge tone="sage">Verified</StatusBadge>;
  }
}

export function ShelterDashboardPage() {
  const { user, isAuthenticated, token } = useAuth();
  // Live API mode only activates when genuine authentication state is present.
  // While Member 1's auth remains a scaffold, Demo Mode runs safely with zero requests.
  const isLiveMode = isAuthenticated && Boolean(token);

  const currentQuery = useShelterCurrentWeather({ enabled: isLiveMode });
  const forecastQuery = useShelterWeatherForecast({
    enabled: isLiveMode,
    days: 1,
  });

  const liveMetadata = currentQuery.data?.weather.metadata ?? null;
  const liveSnapshot = useMemo(() => {
    if (!currentQuery.data) return null;
    const todayRaw = forecastQuery.data?.forecast.days[0] ?? null;
    return mapLiveWeatherToDashboardSnapshot(currentQuery.data, todayRaw);
  }, [currentQuery.data, forecastQuery.data]);

  const displayedWeather = isLiveMode ? liveSnapshot : DEMO_WEATHER_SNAPSHOT;
  const isInitialCurrentLoading =
    isLiveMode && !currentQuery.data && currentQuery.isLoading;

  const isMock = isLiveMode && Boolean(liveMetadata?.is_mock);
  const isStale = isLiveMode && Boolean(liveMetadata?.is_stale);

  const dataSourceLabel = isLiveMode
    ? isMock
      ? "Mock Fallback"
      : isStale
        ? "Stale Data"
        : "Open-Meteo"
    : "Demo Data";

  const summarySourceLabel = isLiveMode ? dataSourceLabel : "Demo";

  const dataSourceTone: BadgeTone = isLiveMode
    ? isMock || isStale
      ? "amber"
      : "forest"
    : "neutral";

  const freshnessLabel = isLiveMode
    ? isMock
      ? "Mock Fallback"
      : isStale
        ? "Stale"
        : liveMetadata?.is_cached
          ? "Cached"
          : "Fresh"
    : undefined;

  const hasColdNightAlert = isLiveMode
    ? liveSnapshot !== null && isColdNightTemp(liveSnapshot.forecastLowC)
    : true;

  const formattedDate = new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date());

  const initials = getInitials(user?.full_name);

  return (
    <div className="space-y-6 sm:space-y-8">
      {/* 1. Dashboard Page Header */}
      <PageHeader
        eyebrow="Shelter Operations"
        title="Good morning, Shelter!"
        description="Together, let's keep more people warm this winter."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            {hasColdNightAlert ? (
              <Link
                to="/shelters/cold-night"
                className="inline-flex h-10 items-center gap-2 rounded-xl border border-shelter-amber/50 bg-shelter-amber/15 px-3 text-xs font-semibold text-shelter-charcoal transition-colors hover:bg-shelter-amber/25 focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-amber/40"
                aria-label={
                  isLiveMode ? "Cold-Night alert active" : "1 Cold-Night alert"
                }
              >
                <span className="relative flex h-4 w-4 items-center justify-center">
                  <Bell className="h-4 w-4 text-shelter-forest" strokeWidth={1.85} aria-hidden="true" />
                  <span
                    aria-hidden="true"
                    className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-shelter-amber ring-2 ring-shelter-cream"
                  />
                </span>
                <span>{isLiveMode ? "Cold-Night Alert" : "1 Alert"}</span>
              </Link>
            ) : (
              <Link
                to="/shelters/cold-night"
                className="inline-flex h-10 items-center gap-2 rounded-xl border border-shelter-sage bg-shelter-white px-3 text-xs font-semibold text-shelter-charcoal transition-colors hover:bg-shelter-sage/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/30"
                aria-label="Open Cold-Night Monitor"
              >
                <Bell className="h-4 w-4 text-shelter-forest" strokeWidth={1.85} aria-hidden="true" />
                <span>Weather Monitor</span>
              </Link>
            )}

            <div className="inline-flex h-10 items-center gap-2 rounded-xl border border-shelter-sage bg-shelter-white px-3.5 text-xs font-semibold text-shelter-charcoal shadow-shelter-sm">
              <CalendarDays
                className="h-4 w-4 shrink-0 text-shelter-forest"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <span>{formattedDate}</span>
            </div>

            <Link
              to="/shelters/profile"
              title="Open shelter profile"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-shelter-forest bg-shelter-forest text-xs font-bold text-shelter-white shadow-shelter-sm transition-colors hover:bg-shelter-forest-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/30"
              aria-label="View shelter profile"
            >
              {initials}
            </Link>
          </div>
        }
      />

      {/* 2. Statistics Cards */}
      <section aria-labelledby="shelter-stats-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="shelter-stats-heading"
            className="text-xs font-semibold uppercase tracking-[0.12em] text-shelter-charcoal/60"
          >
            Resource Snapshot
          </h2>
          <StatusBadge tone="neutral" size="sm">
            Demonstration Data
          </StatusBadge>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
          {DEMO_DASHBOARD_STATS.map((stat) => {
            const Icon = statIcons[stat.id];
            return (
              <StatCard
                key={stat.id}
                label={stat.title}
                value={stat.value.toLocaleString()}
                hint={stat.supportingText}
                accent={stat.accent}
                icon={<Icon className="h-[18px] w-[18px] sm:h-5 sm:w-5" strokeWidth={1.75} />}
                badge={getStatBadge(stat.id)}
              />
            );
          })}
        </div>
      </section>

      {/* Live weather provenance & error states */}
      {isLiveMode && liveMetadata && (
        <WeatherProvenanceBanner metadata={liveMetadata} />
      )}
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
          title="Unable to load today's forecast"
          message={forecastQuery.error.message}
          errorCode={forecastQuery.error.errorCode}
          isRetrying={forecastQuery.isLoading}
          onRetry={forecastQuery.retry}
        />
      )}

      {/* 3 & 4. Cold-Night Trigger Weather Card + Requirement Overview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-6">
          {isInitialCurrentLoading ? (
            <LoadingState
              label="Loading shelter weather..."
              description="Retrieving current conditions for your shelter."
            />
          ) : displayedWeather !== null ? (
            <ColdNightAlertCard
              weather={displayedWeather}
              dataSourceLabel={dataSourceLabel}
              dataSourceTone={dataSourceTone}
            />
          ) : (
            <DashboardCard
              padding="lg"
              className="flex h-full flex-col justify-center"
              title="Cold-Night Alert"
              description="Live weather telemetry is currently unavailable."
            >
              <EmptyState
                compact
                icon={<CloudOff className="h-5 w-5" strokeWidth={1.75} />}
                title="Weather data unavailable"
                description="Use the Retry button above to request current shelter weather conditions."
              />
            </DashboardCard>
          )}
        </div>
        <div className="lg:col-span-6">
          <RequirementOverviewCard items={DEMO_REQUIREMENT_PROGRESS} />
        </div>
      </div>

      {/* 5 & 6. Urgent Requirements + Weather Status Summary */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <UrgentRequirementsSection requirements={DEMO_URGENT_REQUIREMENTS} />
        </div>
        <div className="lg:col-span-4">
          {isInitialCurrentLoading ? (
            <LoadingState
              label="Loading weather status..."
              description="Checking telemetry freshness."
            />
          ) : displayedWeather !== null ? (
            <WeatherStatusSummaryCard
              weather={displayedWeather}
              dataSourceLabel={summarySourceLabel}
              dataSourceTone={dataSourceTone}
              freshnessLabel={freshnessLabel}
            />
          ) : (
            <DashboardCard
              padding="lg"
              className="flex h-full flex-col justify-center"
              title="Weather Status"
              description="Telemetry health unavailable."
            >
              <EmptyState
                compact
                icon={<CloudOff className="h-5 w-5" strokeWidth={1.75} />}
                title="Status unavailable"
                description="Retry the current weather request to restore status details."
              />
            </DashboardCard>
          )}
        </div>
      </div>

      {/* 7. Recent Activity (table on md+, stacked cards on mobile) */}
      <RecentActivityCard entries={DEMO_RECENT_ACTIVITY} />
    </div>
  );
}
