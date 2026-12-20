import { useEffect, useMemo, useState } from "react";
import { Clock, History } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  calculateHistoryStats,
  DEMO_WEATHER_HISTORY,
  HISTORY_LAST_UPDATED_LABEL,
  HISTORY_MAX_DATE,
  HISTORY_MIN_DATE,
  type HistoricalWeatherRecord,
} from "../data/weatherHistoryDemoData";
import { useShelterWeatherHistory } from "../hooks";
import {
  formatUtcTimestamp,
  getUtcIsoDate,
  mapDailyWeatherToHistoricalRecord,
} from "../services/weatherAdapters";
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  SecondaryButton,
  SkeletonStatCard,
  StatusBadge,
  WeatherProvenanceBanner,
  type BadgeTone,
} from "../components";
import { WeatherHistorySummaryCards } from "../components/weather-history/WeatherHistorySummaryCards";
import {
  WeatherHistoryFilters,
  type DateRangePreset,
} from "../components/weather-history/WeatherHistoryFilters";
import { WeatherHistoryChart } from "../components/weather-history/WeatherHistoryChart";
import { WeatherHistoryTable } from "../components/weather-history/WeatherHistoryTable";
import { WeatherHistoryRecordCard } from "../components/weather-history/WeatherHistoryRecordCard";
import { WeatherHistoryDetailsDrawer } from "../components/weather-history/WeatherHistoryDetailsDrawer";
import { WeatherHistoryInsights } from "../components/weather-history/WeatherHistoryInsights";

export function WeatherHistoryPage() {
  const { isAuthenticated, token } = useAuth();
  // Live API mode only activates when genuine authentication state is present.
  // While Member 1's auth remains a scaffold, Demo Mode runs safely with zero requests.
  const isLiveMode = isAuthenticated && Boolean(token);

  const todayUtc = useMemo(() => getUtcIsoDate(0), []);
  const defaultLiveStart = useMemo(() => getUtcIsoDate(-29), []);

  const [preset, setPreset] = useState<DateRangePreset>("30d");
  const [startDate, setStartDate] = useState(() =>
    isLiveMode ? defaultLiveStart : HISTORY_MIN_DATE
  );
  const [endDate, setEndDate] = useState(() =>
    isLiveMode ? todayUtc : HISTORY_MAX_DATE
  );
  const [selectedRecord, setSelectedRecord] =
    useState<HistoricalWeatherRecord | null>(null);

  useEffect(() => {
    setStartDate(isLiveMode ? defaultLiveStart : HISTORY_MIN_DATE);
    setEndDate(isLiveMode ? todayUtc : HISTORY_MAX_DATE);
  }, [isLiveMode, defaultLiveStart, todayUtc]);

  const customRangeError = useMemo(() => {
    if (preset !== "custom") return null;
    if (startDate && endDate && startDate > endDate) {
      return "Start date cannot be later than end date. Please adjust your custom range.";
    }
    return null;
  }, [preset, startDate, endDate]);

  // Compute validated API query bounds for live mode presets.
  const liveDateRange = useMemo(() => {
    if (preset === "7d") {
      return { start: getUtcIsoDate(-6), end: todayUtc };
    }
    if (preset === "14d") {
      return { start: getUtcIsoDate(-13), end: todayUtc };
    }
    if (preset === "30d") {
      return { start: defaultLiveStart, end: todayUtc };
    }
    return { start: startDate, end: endDate };
  }, [preset, startDate, endDate, todayUtc, defaultLiveStart]);

  const liveHistoryQuery = useShelterWeatherHistory({
    enabled:
      isLiveMode &&
      !customRangeError &&
      Boolean(liveDateRange.start) &&
      Boolean(liveDateRange.end),
    startDate: liveDateRange.start,
    endDate: liveDateRange.end,
  });

  const liveMetadata = liveHistoryQuery.data?.history.metadata ?? null;

  const displayedRecords = useMemo<HistoricalWeatherRecord[]>(() => {
    if (isLiveMode) {
      if (customRangeError) return [];
      const items = liveHistoryQuery.data?.history.days ?? [];
      const isMock = Boolean(liveMetadata?.is_mock);
      return items.map((item) =>
        mapDailyWeatherToHistoricalRecord(item, { isMock })
      );
    }

    if (preset === "7d") return DEMO_WEATHER_HISTORY.slice(-7);
    if (preset === "14d") return DEMO_WEATHER_HISTORY.slice(-14);
    if (preset === "30d") return DEMO_WEATHER_HISTORY;
    if (customRangeError) return [];
    return DEMO_WEATHER_HISTORY.filter((r) => {
      if (startDate && r.date < startDate) return false;
      if (endDate && r.date > endDate) return false;
      return true;
    });
  }, [
    isLiveMode,
    customRangeError,
    liveHistoryQuery.data,
    liveMetadata,
    preset,
    startDate,
    endDate,
  ]);

  // Display newest entries first in table/cards while chart remains chronological.
  const newestFirstRecords = useMemo(
    () => [...displayedRecords].reverse(),
    [displayedRecords]
  );

  const stats = useMemo(
    () => calculateHistoryStats(displayedRecords),
    [displayedRecords]
  );

  const handlePresetChange = (nextPreset: DateRangePreset) => {
    setPreset(nextPreset);
    if (nextPreset === "custom" && (!startDate || !endDate)) {
      setStartDate(isLiveMode ? defaultLiveStart : HISTORY_MIN_DATE);
      setEndDate(isLiveMode ? todayUtc : HISTORY_MAX_DATE);
    }
  };

  const handleResetRange = () => {
    setPreset("30d");
    setStartDate(isLiveMode ? defaultLiveStart : HISTORY_MIN_DATE);
    setEndDate(isLiveMode ? todayUtc : HISTORY_MAX_DATE);
  };

  const headerBadge = isLiveMode ? (
    !liveMetadata ? (
      <StatusBadge tone="neutral" size="md">
        {liveHistoryQuery.isLoading ? "Syncing" : "Unavailable"}
      </StatusBadge>
    ) : liveMetadata.is_mock ? (
      <StatusBadge tone="amber" size="md" dot>
        Mock Fallback
      </StatusBadge>
    ) : liveMetadata.is_stale ? (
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

  const liveSourceTone: BadgeTone = !liveMetadata
    ? "neutral"
    : liveMetadata.is_mock || liveMetadata.is_stale
      ? "amber"
      : "forest";

  const summaryBadgeLabel = isLiveMode
    ? !liveMetadata
      ? liveHistoryQuery.isLoading
        ? "Syncing"
        : "Unavailable"
      : liveMetadata.is_mock
        ? "Mock Fallback"
        : liveMetadata.is_stale
          ? "Stale Archive"
          : "API Calculations"
    : undefined;

  const chartBadgeLabel = isLiveMode
    ? !liveMetadata
      ? liveHistoryQuery.isLoading
        ? "Syncing"
        : "Unavailable"
      : liveMetadata.is_mock
        ? "Mock Fallback"
        : liveMetadata.is_stale
          ? liveMetadata.is_cached
            ? "Stale · Cached"
            : "Stale Archive"
          : liveMetadata.is_cached
            ? "Open-Meteo · Cached"
            : "Open-Meteo Archive"
    : undefined;

  const chartDescription = isLiveMode
    ? liveMetadata?.is_mock
      ? "Inspect daily minimum, maximum, and average fallback temperatures (°C). Hover or click any day for exact values."
      : "Inspect daily minimum, maximum, and average archived temperatures (°C). Hover or click any day for exact values."
    : undefined;

  const insightsBadgeLabel = isLiveMode
    ? !liveMetadata
      ? liveHistoryQuery.isLoading
        ? "Syncing"
        : "Unavailable"
      : liveMetadata.is_mock
        ? "Mock Fallback"
        : "Calculated (API)"
    : undefined;

  const insightsDescription = isLiveMode
    ? liveMetadata?.is_mock
      ? "Calculated from the mock fallback records above (not live weather data)."
      : "Calculated directly from the filtered historical weather records above."
    : undefined;

  const recordsBadgeTone: BadgeTone = isLiveMode
    ? !liveMetadata
      ? "neutral"
      : liveMetadata.is_mock || liveMetadata.is_stale
        ? "amber"
        : "forest"
    : "neutral";

  const recordsBadgeLabel = isLiveMode
    ? !liveMetadata
      ? liveHistoryQuery.isLoading
        ? "Syncing"
        : "Unavailable"
      : liveMetadata.is_mock
        ? "Mock Fallback"
        : liveMetadata.is_stale
          ? "Stale Archive"
          : "API Archive"
    : "Illustrative Data";

  const headerTimestamp = isLiveMode
    ? liveMetadata
      ? formatUtcTimestamp(liveMetadata.retrieved_at)
      : "Awaiting sync"
    : HISTORY_LAST_UPDATED_LABEL;

  const isInitialLiveLoading =
    isLiveMode && liveHistoryQuery.isLoading && !liveHistoryQuery.data;

  const rangeLabel = isLiveMode
    ? `Range: ${liveDateRange.start} to ${liveDateRange.end}`
    : `Demo Window: ${HISTORY_MIN_DATE} to ${HISTORY_MAX_DATE}`;

  return (
    <div className="space-y-6 sm:space-y-8">
      {/* 1. Page Header */}
      <PageHeader
        eyebrow="Historical Records"
        title="Weather History"
        description={
          isLiveMode
            ? "Review historical weather conditions and temperature trends for your shelter's registered location."
            : "Review historical weather conditions and temperature trends to support shelter preparedness. All values shown below are illustrative demonstration data, not live or real-world weather records."
        }
        badge={headerBadge}
        actions={
          <div className="inline-flex h-10 items-center gap-2 rounded-xl border border-shelter-sage bg-shelter-white px-3.5 text-xs font-medium text-shelter-charcoal/75 shadow-shelter-sm">
            <Clock
              className="h-4 w-4 shrink-0 text-shelter-forest"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span>Last Updated: {headerTimestamp}</span>
          </div>
        }
      />

      {/* Live provenance or honest demo banner */}
      {isLiveMode && liveMetadata && (
        <WeatherProvenanceBanner metadata={liveMetadata} />
      )}

      {/* 2. Date Range Filter (always visible & interactive) */}
      <WeatherHistoryFilters
        preset={preset}
        onPresetChange={handlePresetChange}
        startDate={startDate}
        endDate={endDate}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        validationError={customRangeError}
        onReset={handleResetRange}
        minDate={isLiveMode ? undefined : HISTORY_MIN_DATE}
        maxDate={isLiveMode ? todayUtc : HISTORY_MAX_DATE}
        rangeLabel={rangeLabel}
      />

      {/* Live API error state */}
      {isLiveMode && liveHistoryQuery.isError && liveHistoryQuery.error && (
        <ErrorBanner
          title="Unable to load historical weather"
          message={liveHistoryQuery.error.message}
          errorCode={liveHistoryQuery.error.errorCode}
          isRetrying={liveHistoryQuery.isLoading}
          onRetry={liveHistoryQuery.retry}
        />
      )}

      {/* 3. Summary Cards */}
      {isInitialLiveLoading ? (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
          <SkeletonStatCard />
          <SkeletonStatCard />
          <SkeletonStatCard />
          <SkeletonStatCard />
        </div>
      ) : (
        <WeatherHistorySummaryCards
          stats={stats}
          recordCount={displayedRecords.length}
          dataSourceLabel={summaryBadgeLabel}
          dataSourceTone={isLiveMode ? liveSourceTone : undefined}
        />
      )}

      {/* 4. Historical Temperature Chart */}
      {isInitialLiveLoading ? (
        <LoadingState
          label="Loading historical temperature chart..."
          description="Fetching archived daily weather measurements for your shelter."
        />
      ) : (
        <WeatherHistoryChart
          records={displayedRecords}
          dataSourceLabel={chartBadgeLabel}
          dataSourceTone={isLiveMode ? liveSourceTone : undefined}
          description={chartDescription}
        />
      )}

      {/* 5. Cold Weather Insights */}
      {!isInitialLiveLoading && (
        <WeatherHistoryInsights
          stats={stats}
          recordCount={displayedRecords.length}
          dataSourceLabel={insightsBadgeLabel}
          dataSourceTone={isLiveMode ? liveSourceTone : undefined}
          description={insightsDescription}
        />
      )}

      {/* 6. Historical Records Table (Desktop) / Stacked Cards (Tablet & Mobile) */}
      <section aria-labelledby="weather-history-records-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="weather-history-records-heading"
            className="text-xs font-semibold uppercase tracking-[0.12em] text-shelter-charcoal/60"
          >
            Historical Records ({newestFirstRecords.length})
          </h2>
          <StatusBadge tone={recordsBadgeTone} size="sm">
            {recordsBadgeLabel}
          </StatusBadge>
        </div>

        {isInitialLiveLoading ? (
          <LoadingState
            compact
            label="Loading historical weather records..."
          />
        ) : newestFirstRecords.length === 0 ? (
          <EmptyState
            icon={<History className="h-5 w-5" strokeWidth={1.75} />}
            title="No weather records found"
            description={
              customRangeError
                ? customRangeError
                : isLiveMode
                  ? "No historical records were returned for the selected date range."
                  : "Try selecting a different date range between Nov 21, 2026 and Dec 20, 2026."
            }
            action={
              <SecondaryButton onClick={handleResetRange}>
                Reset Date Range
              </SecondaryButton>
            }
          />
        ) : (
          <>
            <WeatherHistoryTable
              records={newestFirstRecords}
              onViewDetails={setSelectedRecord}
            />

            <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2 lg:hidden">
              {newestFirstRecords.map((record) => (
                <WeatherHistoryRecordCard
                  key={record.id}
                  record={record}
                  onViewDetails={setSelectedRecord}
                />
              ))}
            </div>
          </>
        )}
      </section>

      {/* 7. Weather Details Drawer */}
      <WeatherHistoryDetailsDrawer
        record={selectedRecord}
        onClose={() => setSelectedRecord(null)}
      />
    </div>
  );
}
