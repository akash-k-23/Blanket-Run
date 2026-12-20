/**
 * Demonstration data ONLY for Phase 4 – Cold-Night Weather Monitor.
 * No live Open-Meteo or backend API calls are made here.
 * Replace with Member 3 weather service hooks (`/api/v1/weather/*`) during integration.
 */

export type MonitorUrgencyLevel = "critical" | "high" | "medium" | "low";

export type ForecastIconType =
  | "cloud-snow"
  | "cloud"
  | "wind"
  | "cloud-fog"
  | "sun"
  | "cloud-sun";

export interface DemoCurrentWeather {
  locationLabel: string;
  temperatureC: number | null;
  feelsLikeC: number | null;
  forecastLowC: number | null;
  forecastHighC: number | null;
  windSpeedKph: number | null;
  humidityPct: number | null;
  condition: string;
  urgency: MonitorUrgencyLevel;
  temperatureRisk: string;
  forecastRisk: string;
  preparednessLabel: string;
}

export interface DemoForecastDay {
  id: string;
  day: string;
  dateLabel: string;
  condition: string;
  icon: ForecastIconType;
  maxTempC: number | null;
  minTempC: number | null;
  isColdHighlight: boolean;
}

export interface DemoWeatherAlert {
  id: string;
  title: string;
  description: string;
  timestamp: string;
  urgency: MonitorUrgencyLevel;
  isRead: boolean;
}

export interface DemoPreparednessItem {
  id: "blankets" | "jackets";
  label: string;
  required: number;
  fulfilled: number;
  availabilityLabel: string;
}

export const FRESHNESS_THRESHOLD_MINUTES = 60;
/** Shared Cold-Night critical threshold aligned with backend `COLD_NIGHT_CRITICAL_TEMP_C`. */
export const COLD_NIGHT_CRITICAL_THRESHOLD_C = 5;

export function isColdNightTemp(
  minTempC: number | null | undefined,
  thresholdC: number = COLD_NIGHT_CRITICAL_THRESHOLD_C
): boolean {
  return minTempC !== null && minTempC !== undefined && Number.isFinite(minTempC) && minTempC <= thresholdC;
}

export const INITIAL_CURRENT_WEATHER: DemoCurrentWeather = {
  locationLabel: "Northside Shelter Zone",
  temperatureC: 6,
  feelsLikeC: 3,
  forecastLowC: 4,
  forecastHighC: 12,
  windSpeedKph: 12,
  humidityPct: 68,
  condition: "Cold and Cloudy",
  urgency: "critical",
  temperatureRisk: "Elevated",
  forecastRisk: "Critical",
  preparednessLabel: "Moderate",
};

export const DEMO_SEVEN_DAY_FORECAST: DemoForecastDay[] = [
  {
    id: "d1",
    day: "Today",
    dateLabel: "Dec 20",
    condition: "Cold & Cloudy",
    icon: "cloud-snow",
    maxTempC: 12,
    minTempC: 4,
    isColdHighlight: true,
  },
  {
    id: "d2",
    day: "Mon",
    dateLabel: "Dec 21",
    condition: "Frosty Night",
    icon: "cloud-snow",
    maxTempC: 10,
    minTempC: 3,
    isColdHighlight: true,
  },
  {
    id: "d3",
    day: "Tue",
    dateLabel: "Dec 22",
    condition: "Breezy & Cold",
    icon: "wind",
    maxTempC: 11,
    minTempC: 5,
    isColdHighlight: true,
  },
  {
    id: "d4",
    day: "Wed",
    dateLabel: "Dec 23",
    condition: "Morning Fog",
    icon: "cloud-fog",
    maxTempC: 13,
    minTempC: 6,
    isColdHighlight: false,
  },
  {
    id: "d5",
    day: "Thu",
    dateLabel: "Dec 24",
    condition: "Partly Cloudy",
    icon: "cloud-sun",
    maxTempC: 14,
    minTempC: 7,
    isColdHighlight: false,
  },
  {
    id: "d6",
    day: "Fri",
    dateLabel: "Dec 25",
    condition: "Cold Wind",
    icon: "wind",
    maxTempC: 11,
    minTempC: 4,
    isColdHighlight: true,
  },
  {
    id: "d7",
    day: "Sat",
    dateLabel: "Dec 26",
    condition: "Crisp & Clear",
    icon: "sun",
    maxTempC: 15,
    minTempC: 8,
    isColdHighlight: false,
  },
];

export const INITIAL_WEATHER_ALERTS: DemoWeatherAlert[] = [
  {
    id: "alert-1",
    title: "Low temperature expected",
    description:
      "Overnight forecast low may dip to 4°C in the shelter zone. Consider staging extra blankets before evening intake.",
    timestamp: "Dec 20, 2026 · 08:30 AM",
    urgency: "critical",
    isRead: false,
  },
  {
    id: "alert-2",
    title: "Cold conditions continuing",
    description:
      "Cool daytime highs around 10–12°C and steady wind are projected to persist through Tuesday evening.",
    timestamp: "Dec 20, 2026 · 06:15 AM",
    urgency: "high",
    isRead: false,
  },
  {
    id: "alert-3",
    title: "Temperature dropping overnight",
    description:
      "Clear intervals after midnight may cause faster cooling across exposed entrances and outdoor queue areas.",
    timestamp: "Dec 19, 2026 · 09:45 PM",
    urgency: "medium",
    isRead: true,
  },
];

export const DEMO_PREPAREDNESS_ITEMS: DemoPreparednessItem[] = [
  {
    id: "blankets",
    label: "Blankets",
    required: 240,
    fulfilled: 150,
    availabilityLabel: "90 still needed",
  },
  {
    id: "jackets",
    label: "Jackets",
    required: 180,
    fulfilled: 100,
    availabilityLabel: "80 still needed",
  },
];
