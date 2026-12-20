/**
 * Demonstration data ONLY for Phase 6 – Weather History.
 * Contains 30 consecutive days of internally consistent illustrative values
 * ending Dec 20, 2026. Not real or live weather data.
 */

import { isFiniteNumber } from "../components/ui/chartHelpers";
import {
  COLD_NIGHT_CRITICAL_THRESHOLD_C,
  isColdNightTemp,
} from "./weatherDemoData";

export type WeatherConditionLabel =
  | "Cold"
  | "Cool"
  | "Moderate"
  | "Warm"
  | "Unavailable";
export type ColdWeatherStatus = "Cold Alert" | "Normal" | "Unavailable";

export interface HistoricalWeatherRecord {
  id: string;
  date: string; // YYYY-MM-DD
  shortDateLabel: string; // e.g., "Dec 20"
  fullDateLabel: string; // e.g., "Dec 20, 2026"
  minTempC: number | null;
  maxTempC: number | null;
  avgTempC: number | null;
  condition: string;
  windKph: number | null;
  humidityPct: number | null;
  status: ColdWeatherStatus;
  summaryNote: string;
}

interface RawWeatherSeed {
  date: string;
  minTempC: number;
  maxTempC: number;
  windKph: number;
  humidityPct: number;
}

const RAW_30_DAY_SEEDS: RawWeatherSeed[] = [
  { date: "2026-11-21", minTempC: 12, maxTempC: 21, windKph: 8, humidityPct: 54 },
  { date: "2026-11-22", minTempC: 13, maxTempC: 22, windKph: 7, humidityPct: 52 },
  { date: "2026-11-23", minTempC: 11, maxTempC: 20, windKph: 9, humidityPct: 58 },
  { date: "2026-11-24", minTempC: 10, maxTempC: 19, windKph: 10, humidityPct: 60 },
  { date: "2026-11-25", minTempC: 9, maxTempC: 18, windKph: 11, humidityPct: 62 },
  { date: "2026-11-26", minTempC: 8, maxTempC: 17, windKph: 13, humidityPct: 64 },
  { date: "2026-11-27", minTempC: 7, maxTempC: 16, windKph: 12, humidityPct: 66 },
  { date: "2026-11-28", minTempC: 6, maxTempC: 15, windKph: 14, humidityPct: 67 },
  { date: "2026-11-29", minTempC: 5, maxTempC: 13, windKph: 15, humidityPct: 70 },
  { date: "2026-11-30", minTempC: 4, maxTempC: 12, windKph: 16, humidityPct: 72 },
  { date: "2026-12-01", minTempC: 5, maxTempC: 14, windKph: 13, humidityPct: 69 },
  { date: "2026-12-02", minTempC: 6, maxTempC: 15, windKph: 11, humidityPct: 65 },
  { date: "2026-12-03", minTempC: 8, maxTempC: 17, windKph: 9, humidityPct: 61 },
  { date: "2026-12-04", minTempC: 9, maxTempC: 18, windKph: 8, humidityPct: 57 },
  { date: "2026-12-05", minTempC: 10, maxTempC: 19, windKph: 8, humidityPct: 55 },
  { date: "2026-12-06", minTempC: 11, maxTempC: 20, windKph: 7, humidityPct: 53 },
  { date: "2026-12-07", minTempC: 9, maxTempC: 17, windKph: 10, humidityPct: 59 },
  { date: "2026-12-08", minTempC: 7, maxTempC: 15, windKph: 12, humidityPct: 64 },
  { date: "2026-12-09", minTempC: 6, maxTempC: 14, windKph: 13, humidityPct: 66 },
  { date: "2026-12-10", minTempC: 5, maxTempC: 12, windKph: 15, humidityPct: 71 },
  { date: "2026-12-11", minTempC: 3, maxTempC: 11, windKph: 17, humidityPct: 74 },
  { date: "2026-12-12", minTempC: 2, maxTempC: 10, windKph: 16, humidityPct: 75 },
  { date: "2026-12-13", minTempC: 4, maxTempC: 12, windKph: 14, humidityPct: 70 },
  { date: "2026-12-14", minTempC: 5, maxTempC: 13, windKph: 12, humidityPct: 68 },
  { date: "2026-12-15", minTempC: 7, maxTempC: 15, windKph: 10, humidityPct: 63 },
  { date: "2026-12-16", minTempC: 8, maxTempC: 16, windKph: 9, humidityPct: 60 },
  { date: "2026-12-17", minTempC: 6, maxTempC: 14, windKph: 11, humidityPct: 64 },
  { date: "2026-12-18", minTempC: 5, maxTempC: 13, windKph: 13, humidityPct: 67 },
  { date: "2026-12-19", minTempC: 3, maxTempC: 11, windKph: 14, humidityPct: 71 },
  { date: "2026-12-20", minTempC: 4, maxTempC: 12, windKph: 12, humidityPct: 68 },
];

function deriveCondition(avgTempC: number | null): WeatherConditionLabel {
  if (avgTempC === null || !Number.isFinite(avgTempC)) return "Unavailable";
  if (avgTempC < 9) return "Cold";
  if (avgTempC < 13) return "Cool";
  if (avgTempC < 16.5) return "Moderate";
  return "Warm";
}

function buildSummaryNote(
  minTempC: number | null,
  maxTempC: number | null,
  condition: WeatherConditionLabel,
  status: ColdWeatherStatus
): string {
  if (status === "Unavailable" || minTempC === null) {
    return "Minimum temperature measurement is unavailable for this record; Cold-Night status cannot be determined.";
  }
  const highLabel = maxTempC !== null ? `${maxTempC}°C` : "—";
  if (status === "Cold Alert") {
    return `Overnight low dipped to ${minTempC}°C (high ${highLabel}), crossing the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night threshold. Illustrative sample record flagged for elevated winter supply readiness.`;
  }
  return `${condition} demonstration conditions ranging from ${minTempC}°C to ${highLabel} with overnight temperatures staying above the ${COLD_NIGHT_CRITICAL_THRESHOLD_C}°C Cold-Night threshold.`;
}

function formatDateLabel(
  isoDate: string,
  includeYear: boolean
): string {
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    ...(includeYear ? { year: "numeric" } : {}),
  }).format(parsed);
}

/**
 * Sorted chronologically (oldest -> newest) for chart rendering.
 * Table views can reverse a copy to display newest entries first.
 */
export const DEMO_WEATHER_HISTORY: HistoricalWeatherRecord[] =
  RAW_30_DAY_SEEDS.map((seed) => {
    const avgTempC = Math.round(((seed.minTempC + seed.maxTempC) / 2) * 10) / 10;
    const condition = deriveCondition(avgTempC);
    const status: ColdWeatherStatus = isColdNightTemp(seed.minTempC)
      ? "Cold Alert"
      : "Normal";

    return {
      id: `WH-${seed.date.replace(/-/g, "")}`,
      date: seed.date,
      shortDateLabel: formatDateLabel(seed.date, false),
      fullDateLabel: formatDateLabel(seed.date, true),
      minTempC: seed.minTempC,
      maxTempC: seed.maxTempC,
      avgTempC,
      condition,
      windKph: seed.windKph,
      humidityPct: seed.humidityPct,
      status,
      summaryNote: buildSummaryNote(
        seed.minTempC,
        seed.maxTempC,
        condition,
        status
      ),
    };
  });

export const HISTORY_LAST_UPDATED_LABEL = "Dec 20, 2026 · 08:30 AM (Demo)";
export const HISTORY_MIN_DATE = DEMO_WEATHER_HISTORY[0].date;
export const HISTORY_MAX_DATE =
  DEMO_WEATHER_HISTORY[DEMO_WEATHER_HISTORY.length - 1].date;

export interface WeatherHistoryStats {
  averageTempC: number | null;
  lowestTempC: number | null;
  highestTempC: number | null;
  coldDaysCount: number;
  avgMinTempC: number | null;
  coldestDay: HistoricalWeatherRecord | null;
  warmestDay: HistoricalWeatherRecord | null;
}

export function calculateHistoryStats(
  records: HistoricalWeatherRecord[]
): WeatherHistoryStats {
  if (records.length === 0) {
    return {
      averageTempC: null,
      lowestTempC: null,
      highestTempC: null,
      coldDaysCount: 0,
      avgMinTempC: null,
      coldestDay: null,
      warmestDay: null,
    };
  }

  let sumAvg = 0;
  let countAvg = 0;
  let sumMin = 0;
  let countMin = 0;
  let coldestDay: HistoricalWeatherRecord | null = null;
  let warmestDay: HistoricalWeatherRecord | null = null;
  let coldDaysCount = 0;

  for (const r of records) {
    if (isFiniteNumber(r.avgTempC)) {
      sumAvg += r.avgTempC;
      countAvg += 1;
    }
    if (isFiniteNumber(r.minTempC)) {
      sumMin += r.minTempC;
      countMin += 1;
      if (coldestDay === null || (coldestDay.minTempC !== null && r.minTempC < coldestDay.minTempC)) {
        coldestDay = r;
      }
      if (isColdNightTemp(r.minTempC)) {
        coldDaysCount += 1;
      }
    }
    if (isFiniteNumber(r.maxTempC)) {
      if (warmestDay === null || (warmestDay.maxTempC !== null && r.maxTempC > warmestDay.maxTempC)) {
        warmestDay = r;
      }
    }
  }

  return {
    averageTempC:
      countAvg > 0 ? Math.round((sumAvg / countAvg) * 10) / 10 : null,
    lowestTempC: coldestDay ? coldestDay.minTempC : null,
    highestTempC: warmestDay ? warmestDay.maxTempC : null,
    coldDaysCount,
    avgMinTempC:
      countMin > 0 ? Math.round((sumMin / countMin) * 10) / 10 : null,
    coldestDay,
    warmestDay,
  };
}
