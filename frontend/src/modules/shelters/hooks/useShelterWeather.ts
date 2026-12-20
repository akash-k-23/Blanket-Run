import {
  getMyCurrentWeather,
  getMyWeatherForecast,
  getMyWeatherHistory,
  getShelterLatestWeather,
  getShelterWeatherHistory,
} from "../services/shelterService";
import type {
  ShelterCurrentWeatherPayload,
  ShelterForecastPayload,
  ShelterHistoricalWeatherPayload,
  ShelterStoredHistoryPayload,
} from "../types";
import {
  useAsyncWeatherQuery,
  type UseAsyncWeatherQueryResult,
} from "./useAsyncWeatherQuery";

export interface UseShelterCurrentWeatherOptions {
  /** Defaults to `false` so unauthenticated pages never trigger requests automatically. */
  enabled?: boolean;
  /** Optional shelter ID (owner or admin); when omitted, uses `/weather/me/current`. */
  shelterId?: string;
}

/**
 * Fetches current weather for the authenticated user's shelter (`/weather/me/current`)
 * or an authorized target shelter (`/weather/{shelter_id}/latest`).
 */
export function useShelterCurrentWeather(
  options: UseShelterCurrentWeatherOptions = {}
): UseAsyncWeatherQueryResult<ShelterCurrentWeatherPayload> {
  const { enabled = false, shelterId } = options;
  const trimmedId = shelterId?.trim();
  const canRun = enabled && (shelterId === undefined || Boolean(trimmedId));
  const depsKey = trimmedId ? `shelter:${trimmedId}` : "me:current";

  return useAsyncWeatherQuery(
    canRun,
    (signal) =>
      trimmedId
        ? getShelterLatestWeather(trimmedId, { signal })
        : getMyCurrentWeather({ signal }),
    depsKey
  );
}

export interface UseShelterWeatherForecastOptions {
  /** Defaults to `false` so unauthenticated pages never trigger requests automatically. */
  enabled?: boolean;
  /** Forecast horizon in days (1–16, default 7). */
  days?: number;
}

/**
 * Fetches multi-day forecast for the authenticated user's shelter (`/weather/me/forecast`).
 */
export function useShelterWeatherForecast(
  options: UseShelterWeatherForecastOptions = {}
): UseAsyncWeatherQueryResult<ShelterForecastPayload> {
  const { enabled = false, days = 7 } = options;
  return useAsyncWeatherQuery(
    enabled,
    (signal) => getMyWeatherForecast(days, { signal }),
    `me:forecast:${days}`
  );
}

export interface UseShelterWeatherHistoryOptions {
  /** Defaults to `false` so unauthenticated pages never trigger requests automatically. */
  enabled?: boolean;
  /** Inclusive start date in `YYYY-MM-DD` format. */
  startDate: string;
  /** Inclusive end date in `YYYY-MM-DD` format. */
  endDate: string;
}

/**
 * Fetches historical daily weather for the authenticated user's shelter (`/weather/me/history`).
 */
export function useShelterWeatherHistory(
  options: UseShelterWeatherHistoryOptions
): UseAsyncWeatherQueryResult<ShelterHistoricalWeatherPayload> {
  const { enabled = false, startDate, endDate } = options;
  const canRun = enabled && Boolean(startDate.trim()) && Boolean(endDate.trim());

  return useAsyncWeatherQuery(
    canRun,
    (signal) => getMyWeatherHistory(startDate, endDate, { signal }),
    `me:history:${startDate}:${endDate}`
  );
}

export interface UseShelterStoredWeatherHistoryOptions {
  /** Defaults to `false` so unauthenticated pages never trigger requests automatically. */
  enabled?: boolean;
  /** Target shelter ID (owner or admin authorization enforced server-side). */
  shelterId: string;
  /** Maximum records to fetch (1–365, default 24). */
  limit?: number;
  startDate?: string;
  endDate?: string;
}

/**
 * Fetches persisted `weather_records` snapshots (`/weather/{shelter_id}/history`).
 */
export function useShelterStoredWeatherHistory(
  options: UseShelterStoredWeatherHistoryOptions
): UseAsyncWeatherQueryResult<ShelterStoredHistoryPayload> {
  const { enabled = false, shelterId, limit = 24, startDate, endDate } = options;
  const trimmedId = shelterId.trim();
  const canRun = enabled && Boolean(trimmedId);

  return useAsyncWeatherQuery(
    canRun,
    (signal) =>
      getShelterWeatherHistory(trimmedId, limit, startDate, endDate, { signal }),
    `shelter:history:${trimmedId}:${limit}:${startDate ?? ""}:${endDate ?? ""}`
  );
}
