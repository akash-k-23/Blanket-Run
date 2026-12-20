import { isFiniteNumber } from "../components/ui/chartHelpers";
import type { DemoWeatherSnapshot } from "../data/dashboardDemoData";
import {
  COLD_NIGHT_CRITICAL_THRESHOLD_C,
  isColdNightTemp,
  type DemoCurrentWeather,
  type DemoForecastDay,
  type ForecastIconType,
  type MonitorUrgencyLevel,
} from "../data/weatherDemoData";
import type {
  ColdWeatherStatus,
  HistoricalWeatherRecord,
} from "../data/weatherHistoryDemoData";
import type {
  ManagedRequirement,
  ManagedRequirementStatus,
  RequirementItemLabel,
  RequirementUrgency,
} from "../data/requirementsDemoData";
import type {
  CurrentWeatherResponse,
  DailyWeatherItem,
  RequirementItemCategory,
  RequirementResponse,
  RequirementStatus,
  ShelterCurrentWeatherPayload,
  StoredWeatherRecord,
  UrgencyLevel,
  WeatherFreshness,
  WeatherMetadata,
} from "../types";

/**
 * Pure presentation adapters converting backend snake_case API payloads and enums
 * into frontend UI conventions without silently mutating domain values.
 */

export const URGENCY_LABELS: Record<UrgencyLevel, string> = {
  low: "Low",
  moderate: "Medium",
  high: "High",
  critical: "Critical",
};

export const CATEGORY_LABELS: Record<RequirementItemCategory, string> = {
  blanket: "Blankets",
  jacket: "Jackets",
};

export const REQUIREMENT_STATUS_LABELS: Record<RequirementStatus, string> = {
  open: "Open",
  partially_fulfilled: "Partially Fulfilled",
  fulfilled: "Fulfilled",
  closed: "Closed",
};

export function formatUrgencyLabel(level: UrgencyLevel): string {
  return URGENCY_LABELS[level];
}

export function formatCategoryLabel(category: RequirementItemCategory): string {
  return CATEGORY_LABELS[category];
}

export function formatRequirementStatusLabel(status: RequirementStatus): string {
  return REQUIREMENT_STATUS_LABELS[status];
}

/** Threshold constants aligned with backend `COLD_NIGHT_HIGH_TEMP_C` and `COLD_NIGHT_MODERATE_TEMP_C`. */
export const COLD_NIGHT_HIGH_THRESHOLD_C = 10;
export const COLD_NIGHT_MODERATE_THRESHOLD_C = 15;

export interface MonitorCardWeather extends Omit<DemoCurrentWeather, "urgency"> {
  urgency: MonitorUrgencyLevel | null;
}

export function formatMeasurement(
  value: number | null | undefined,
  unit: string,
  decimals?: number
): string {
  if (!isFiniteNumber(value)) {
    return "—";
  }
  const formatted =
    decimals !== undefined ? value.toFixed(decimals) : String(value);
  return `${formatted}${unit}`;
}

export function deriveWeatherFreshness(
  metadata: Pick<WeatherMetadata, "is_stale" | "is_mock"> | null | undefined
): WeatherFreshness {
  if (!metadata) return "offline";
  if (metadata.is_stale || metadata.is_mock) return "stale";
  return "fresh";
}

export function formatUtcTimestamp(isoTimestamp: string | null | undefined): string {
  if (!isoTimestamp) return "Unavailable";
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) return isoTimestamp;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

/**
 * Parse a calendar `YYYY-MM-DD` date safely without UTC-to-local day shift.
 */
export function formatCalendarDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(parsed);
}

/**
 * Format a calendar `YYYY-MM-DD` date as short label (e.g., "Dec 20").
 */
export function formatShortCalendarDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
  }).format(parsed);
}

/**
 * Return a UTC calendar date string (`YYYY-MM-DD`) offset by `offsetDays` from today.
 */
export function getUtcIsoDate(offsetDays = 0): string {
  const now = new Date();
  const utc = Date.UTC(
    now.getUTCFullYear(),
    now.getUTCMonth(),
    now.getUTCDate() + offsetDays
  );
  return new Date(utc).toISOString().slice(0, 10);
}

/**
 * Adapt a backend `DailyWeatherItem` from `/api/v1/weather/me/history` into the
 * null-safe `HistoricalWeatherRecord` model consumed by Weather History components.
 */
export function mapDailyWeatherToHistoricalRecord(
  item: DailyWeatherItem,
  options?: { isMock?: boolean }
): HistoricalWeatherRecord {
  const minTempC = item.min_temp_c;
  const maxTempC = item.max_temp_c;
  const status: ColdWeatherStatus = !isFiniteNumber(minTempC)
    ? "Unavailable"
    : isColdNightTemp(minTempC)
      ? "Cold Alert"
      : "Normal";

  const condition = item.condition ?? "Unavailable";
  const provenanceNote = options?.isMock
    ? "Returned via mock fallback (not live weather data)."
    : "Retrieved from configured historical weather archive.";

  const summaryNote =
    status === "Unavailable"
      ? `Minimum temperature is unavailable for this date; Cold-Night status cannot be determined. ${provenanceNote}`
      : status === "Cold Alert"
        ? `Overnight minimum reached ${formatMeasurement(minTempC, "°C")} (high ${formatMeasurement(maxTempC, "°C")}), at or below the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night threshold. ${provenanceNote}`
        : `Conditions ranged from ${formatMeasurement(minTempC, "°C")} to ${formatMeasurement(maxTempC, "°C")}, staying above the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night threshold. ${provenanceNote}`;

  return {
    id: `WH-${item.date.replace(/-/g, "")}`,
    date: item.date,
    shortDateLabel: formatShortCalendarDate(item.date),
    fullDateLabel: formatCalendarDate(item.date),
    minTempC,
    maxTempC,
    avgTempC: item.avg_temp_c,
    condition,
    windKph: item.wind_speed_max_kph,
    humidityPct: item.humidity_mean_pct,
    status,
    summaryNote,
  };
}

export interface NormalizedCurrentWeatherView {
  temperatureC: number | null;
  feelsLikeC: number | null;
  humidityPct: number | null;
  windSpeedKph: number | null;
  weatherCode: number | null;
  condition: string;
  observedAt: string | null;
  retrievedAt: string;
  source: WeatherMetadata["source"];
  freshness: WeatherFreshness;
  isMock: boolean;
  isCached: boolean;
  isStale: boolean;
  fallbackReason: string | null;
}

export function mapCurrentWeatherToView(
  response: CurrentWeatherResponse
): NormalizedCurrentWeatherView {
  const { current, metadata } = response;
  return {
    temperatureC: current.temperature_c,
    feelsLikeC: current.apparent_temperature_c,
    humidityPct: current.humidity_pct,
    windSpeedKph: current.wind_speed_kph,
    weatherCode: current.weather_code,
    condition: current.condition ?? "Condition unavailable",
    observedAt: current.observed_at,
    retrievedAt: metadata.retrieved_at,
    source: metadata.source,
    freshness: deriveWeatherFreshness(metadata),
    isMock: metadata.is_mock,
    isCached: metadata.is_cached,
    isStale: metadata.is_stale,
    fallbackReason: metadata.fallback_reason,
  };
}

export interface NormalizedDailyWeatherView {
  date: string;
  dateLabel: string;
  minTempC: number | null;
  maxTempC: number | null;
  avgTempC: number | null;
  windSpeedMaxKph: number | null;
  humidityMeanPct: number | null;
  weatherCode: number | null;
  condition: string;
}

export function mapDailyWeatherToView(
  item: DailyWeatherItem
): NormalizedDailyWeatherView {
  return {
    date: item.date,
    dateLabel: formatCalendarDate(item.date),
    minTempC: item.min_temp_c,
    maxTempC: item.max_temp_c,
    avgTempC: item.avg_temp_c,
    windSpeedMaxKph: item.wind_speed_max_kph,
    humidityMeanPct: item.humidity_mean_pct,
    weatherCode: item.weather_code,
    condition: item.condition ?? "Condition unavailable",
  };
}

export interface NormalizedStoredWeatherView {
  id: string;
  shelterId: string;
  city: string;
  temperatureC: number | null;
  feelsLikeC: number | null;
  minForecastTempC: number | null;
  humidityPct: number | null;
  windKph: number | null;
  source: StoredWeatherRecord["source"];
  fetchedAt: string;
  fetchedAtLabel: string;
  isStale: boolean;
  fetchError: string | null;
}

export function mapStoredRecordToView(
  record: StoredWeatherRecord
): NormalizedStoredWeatherView {
  return {
    id: record.id ?? `${record.shelter_id}-${record.fetched_at}`,
    shelterId: record.shelter_id,
    city: record.city,
    temperatureC: record.temperature_c,
    feelsLikeC: record.feels_like_c,
    minForecastTempC: record.min_forecast_temp_c,
    humidityPct: record.humidity_pct,
    windKph: record.wind_kph,
    source: record.source,
    fetchedAt: record.fetched_at,
    fetchedAtLabel: formatUtcTimestamp(record.fetched_at),
    isStale: record.is_stale,
    fetchError: record.fetch_error,
  };
}

/**
 * Map documented Open-Meteo WMO integer weather codes to existing UI icon identifiers.
 */
export function mapWmoCodeToIconType(code: number | null): ForecastIconType {
  if (code === null) return "cloud";
  if (code === 0 || code === 1) return "sun";
  if (code === 2) return "cloud-sun";
  if (code === 45 || code === 48) return "cloud-fog";
  if (code >= 71 && code <= 86) return "cloud-snow";
  if (code >= 95) return "wind";
  return "cloud";
}

function formatWeekdayLabel(isoDate: string, index: number): string {
  if (index === 0) return "Today";
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat("en-US", { weekday: "short" }).format(parsed);
}

/**
 * Adapt a backend forecast `DailyWeatherItem` into `DemoForecastDay` without inventing missing fields.
 */
export function mapDailyWeatherToForecastDay(
  item: DailyWeatherItem,
  index: number
): DemoForecastDay {
  return {
    id: `fc-${item.date}`,
    day: formatWeekdayLabel(item.date, index),
    dateLabel: formatShortCalendarDate(item.date),
    condition: item.condition ?? "Unavailable",
    icon: mapWmoCodeToIconType(item.weather_code),
    maxTempC: item.max_temp_c,
    minTempC: item.min_temp_c,
    isColdHighlight: isColdNightTemp(item.min_temp_c),
  };
}

/**
 * Derive a qualitative monitor urgency label ONLY when forecast minimum temp is available.
 * Returns `null` for missing or non-finite measurements (never classifies missing data as low risk).
 */
export function deriveMonitorUrgency(
  minForecastTempC: number | null
): MonitorUrgencyLevel | null {
  if (!isFiniteNumber(minForecastTempC)) {
    return null;
  }
  if (minForecastTempC <= COLD_NIGHT_CRITICAL_THRESHOLD_C) return "critical";
  if (minForecastTempC <= COLD_NIGHT_HIGH_THRESHOLD_C) return "high";
  if (minForecastTempC <= COLD_NIGHT_MODERATE_THRESHOLD_C) return "medium";
  return "low";
}

function formatShelterLocationLabel(
  context: ShelterCurrentWeatherPayload["context"]
): string {
  const locationParts = [context.shelter_name, context.location.city].filter(
    (part): part is string => Boolean(part && part.trim())
  );
  return locationParts.length > 0
    ? locationParts.join(" · ")
    : context.shelter_id;
}

/**
 * Combine live current weather payload with optional today's forecast entry.
 * Forecast low/high remain `null` when forecast data is absent (never fabricated from current temp).
 */
export function mapLiveWeatherToMonitorCard(
  payload: ShelterCurrentWeatherPayload,
  todayForecast?: DailyWeatherItem | null
): MonitorCardWeather {
  const { context, weather } = payload;
  const forecastLowC = todayForecast?.min_temp_c ?? null;
  const forecastHighC = todayForecast?.max_temp_c ?? null;
  const urgency = deriveMonitorUrgency(forecastLowC);

  return {
    locationLabel: formatShelterLocationLabel(context),
    temperatureC: weather.current.temperature_c,
    feelsLikeC: weather.current.apparent_temperature_c,
    forecastLowC,
    forecastHighC,
    windSpeedKph: weather.current.wind_speed_kph,
    humidityPct: weather.current.humidity_pct,
    condition: weather.current.condition ?? "Condition unavailable",
    urgency,
    temperatureRisk: !isFiniteNumber(weather.current.temperature_c)
      ? "Unavailable"
      : isColdNightTemp(weather.current.temperature_c)
        ? "Elevated"
        : "Baseline",
    forecastRisk:
      urgency === null
        ? "Unavailable"
        : urgency === "critical"
          ? "Critical"
          : urgency === "high"
            ? "Elevated"
            : "Baseline",
    preparednessLabel: "See Requirements",
  };
}

/**
 * Combine live current weather payload with optional today's forecast entry for the Dashboard.
 * Forecast low/high remain `null` when absent, and urgency is `null` when forecast low is missing.
 */
export function mapLiveWeatherToDashboardSnapshot(
  payload: ShelterCurrentWeatherPayload,
  todayForecast?: DailyWeatherItem | null
): DemoWeatherSnapshot {
  const { context, weather } = payload;
  const forecastLowC = todayForecast?.min_temp_c ?? null;
  const forecastHighC = todayForecast?.max_temp_c ?? null;
  const monitorUrgency = deriveMonitorUrgency(forecastLowC);
  const urgency: UrgencyLevel | null =
    monitorUrgency === null
      ? null
      : monitorUrgency === "medium"
        ? "moderate"
        : monitorUrgency;

  const freshness = deriveWeatherFreshness(weather.metadata);
  const monitoringStatus = weather.metadata.is_mock
    ? "Mock Fallback"
    : weather.metadata.is_stale
      ? "Retaining Last Known"
      : "Active Monitoring";

  const advisoryMessage =
    monitorUrgency === null
      ? "Forecast minimum temperature is unavailable. Cold-Night trigger status cannot be determined until forecast data loads."
      : isColdNightTemp(forecastLowC)
        ? `Cold temperatures (at or below ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C) may increase the urgency of your shelter requirements. Prepare additional winter resources.`
        : `Forecast minimum temperature is above the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night threshold. Continue routine shelter monitoring.`;

  return {
    locationLabel: formatShelterLocationLabel(context),
    currentTempC: weather.current.temperature_c,
    forecastLowC,
    forecastHighC,
    condition: weather.current.condition ?? "Condition unavailable",
    windSpeedKph: weather.current.wind_speed_kph,
    humidityPct: weather.current.humidity_pct,
    urgency,
    lastUpdated: formatUtcTimestamp(weather.metadata.retrieved_at),
    monitoringStatus,
    freshness,
    advisoryMessage,
  };
}

export function mapUiItemLabelToCategory(
  label: RequirementItemLabel
): RequirementItemCategory {
  return label === "Blankets" ? "blanket" : "jacket";
}

function mapBackendUrgencyToUi(level: UrgencyLevel): RequirementUrgency {
  return level === "moderate" ? "medium" : level;
}

function mapBackendStatusToUi(status: RequirementStatus): ManagedRequirementStatus {
  // Backend soft-closed requirements map to the existing UI terminal status badge.
  return status === "closed" ? "expired" : status;
}

/**
 * Adapt a backend `RequirementResponse` into the UI `ManagedRequirement` model.
 * Preserves server IDs, quantities, urgency, and timestamps without inventing deadlines.
 */
export function mapRequirementResponseToManaged(
  record: RequirementResponse
): ManagedRequirement {
  const itemType: RequirementItemLabel =
    record.category === "blanket" ? "Blankets" : "Jackets";
  const createdDate = record.created_at.slice(0, 10);
  const updatedDate = record.updated_at.slice(0, 10);
  const statusLabel =
    record.status === "closed"
      ? "Closed (soft-closed)"
      : REQUIREMENT_STATUS_LABELS[record.status];

  return {
    id: record.id,
    itemType,
    requiredQty: record.quantity_needed,
    fulfilledQty: record.quantity_fulfilled,
    neededBy: updatedDate,
    createdAt: createdDate,
    urgency: mapBackendUrgencyToUi(record.urgency_level),
    status: mapBackendStatusToUi(record.status),
    notes: record.notes ?? "",
    timeline: [
      {
        id: `${record.id}-updated`,
        timestamp: formatUtcTimestamp(record.updated_at),
        title: statusLabel,
        detail: `Urgency score ${record.urgency_score.toFixed(1)} (${URGENCY_LABELS[record.urgency_level]})${
          record.is_weather_stale ? " · Weather data stale" : ""
        }${record.is_cold_night_triggered ? " · Cold-Night triggered" : ""}.`,
      },
      {
        id: `${record.id}-created`,
        timestamp: formatUtcTimestamp(record.created_at),
        title: "Requirement recorded",
        detail: `Requested ${record.quantity_needed} ${itemType.toLowerCase()} (fulfilled: ${record.quantity_fulfilled}).`,
      },
    ],
  };
}
