/**
 * Member 3 – Shelter Requirements & Cold-Night Trigger
 * TypeScript contracts matching backend `/api/v1/requirements` and `/api/v1/weather` schemas.
 */
export type UrgencyLevel = "low" | "moderate" | "high" | "critical";
export type RequirementItemCategory = "blanket" | "jacket";
export type RequirementStatus =
  | "open"
  | "partially_fulfilled"
  | "fulfilled"
  | "closed";
export type WeatherFreshness = "fresh" | "stale" | "offline";
export type ShelterVerificationStatus =
  | "pending"
  | "under_review"
  | "verified"
  | "rejected";

export interface ShelterRequirement {
  id: string;
  shelter_id: string;
  category: RequirementItemCategory;
  quantity_needed: number;
  quantity_fulfilled: number;
  status?: RequirementStatus;
  urgency_level: UrgencyLevel;
  urgency_score: number;
  is_cold_night_triggered: boolean;
  is_weather_stale: boolean;
  weather_updated_at?: string;
}

export interface WeatherRecord {
  id: string;
  shelter_id: string;
  city: string;
  temperature_c: number;
  feels_like_c: number;
  min_forecast_temp_c: number;
  humidity_pct: number;
  wind_kph: number;
  fetched_at: string;
  is_stale: boolean;
  source: string;
}

export interface ColdNightThresholdTier {
  level: UrgencyLevel;
  label: string;
  rule: string;
  description: string;
}

// ============================================================================
// Phase 8D.1 — Backend-aligned API envelopes & weather contracts (snake_case)
// Strictly mirror `backend/app/shared/schemas.py` and
// `backend/app/modules/shelters/schemas.py`.
// ============================================================================

export interface ApiResponse<T> {
  success: boolean;
  message: string;
  data: T | null;
  request_id?: string | null;
  timestamp: string;
}

export interface ApiErrorResponse {
  success: false;
  error_code: string;
  message: string;
  details?: Record<string, unknown> | null;
  request_id?: string | null;
  timestamp: string;
}

export type WeatherSource = "open_meteo" | "mock_fallback";
export type WeatherDataType = "current" | "forecast" | "historical";

export interface WeatherUnits {
  temperature: "celsius";
  wind_speed: "km/h";
  humidity: "percent";
}

export interface Coordinates {
  latitude: number;
  longitude: number;
}

export interface WeatherMetadata {
  source: WeatherSource;
  data_type: WeatherDataType;
  retrieved_at: string;
  is_mock: boolean;
  is_cached: boolean;
  is_stale: boolean;
  cache_age_seconds: number | null;
  stale_threshold_minutes: number;
  fallback_reason: string | null;
}

export interface CurrentWeatherData {
  temperature_c: number | null;
  apparent_temperature_c: number | null;
  humidity_pct: number | null;
  wind_speed_kph: number | null;
  weather_code: number | null;
  condition: string | null;
  observed_at: string | null;
}

export interface DailyWeatherItem {
  date: string;
  min_temp_c: number | null;
  max_temp_c: number | null;
  avg_temp_c: number | null;
  wind_speed_max_kph: number | null;
  humidity_mean_pct: number | null;
  weather_code: number | null;
  condition: string | null;
}

export interface CurrentWeatherResponse {
  coordinates: Coordinates;
  current: CurrentWeatherData;
  units: WeatherUnits;
  metadata: WeatherMetadata;
}

export interface ForecastResponse {
  coordinates: Coordinates;
  forecast_days: number;
  days: DailyWeatherItem[];
  units: WeatherUnits;
  metadata: WeatherMetadata;
}

export interface HistoricalWeatherResponse {
  coordinates: Coordinates;
  start_date: string;
  end_date: string;
  days: DailyWeatherItem[];
  units: WeatherUnits;
  metadata: WeatherMetadata;
}

export interface ShelterLocationInfo {
  coordinates: Coordinates;
  address: string | null;
  city: string | null;
  state: string | null;
  postal_code: string | null;
  country: string | null;
  location_updated_at: string | null;
}

export interface ShelterWeatherContext {
  shelter_id: string;
  shelter_name: string | null;
  is_verified: boolean;
  location: ShelterLocationInfo;
}

export interface StoredWeatherRecord {
  id: string | null;
  shelter_id: string;
  city: string;
  temperature_c: number | null;
  feels_like_c: number | null;
  min_forecast_temp_c: number | null;
  humidity_pct: number | null;
  wind_kph: number | null;
  source: WeatherSource;
  fetched_at: string;
  is_stale: boolean;
  fetch_error: string | null;
}

export interface ShelterCurrentWeatherPayload {
  context: ShelterWeatherContext;
  weather: CurrentWeatherResponse;
}

export interface ShelterForecastPayload {
  context: ShelterWeatherContext;
  forecast: ForecastResponse;
}

export interface ShelterHistoricalWeatherPayload {
  context: ShelterWeatherContext;
  history: HistoricalWeatherResponse;
}

export interface ShelterStoredHistoryPayload {
  context: ShelterWeatherContext;
  records: StoredWeatherRecord[];
}

export type AsyncState<T, E = string> =
  | { status: "idle"; data: null; error: null }
  | { status: "loading"; data: T | null; error: null }
  | { status: "success"; data: T; error: null }
  | { status: "error"; data: T | null; error: E };

// ============================================================================
// Phase 8E.5 — Backend-aligned Requirement & Priority Feed contracts (snake_case)
// Strictly mirror `backend/app/modules/shelters/schemas.py`.
// ============================================================================

export interface RequirementCreateRequest {
  category: RequirementItemCategory;
  quantity_needed: number;
  preferred_condition?: string | null;
  notes?: string | null;
}

export interface RequirementUpdateRequest {
  quantity_needed?: number;
  quantity_fulfilled?: number;
  status?: RequirementStatus;
  preferred_condition?: string | null;
  notes?: string | null;
}

export interface RequirementResponse {
  id: string;
  shelter_id: string;
  category: RequirementItemCategory;
  quantity_needed: number;
  quantity_fulfilled: number;
  quantity_remaining: number;
  status: RequirementStatus;
  urgency_level: UrgencyLevel;
  urgency_score: number;
  is_cold_night_triggered: boolean;
  is_weather_stale: boolean;
  preferred_condition: string | null;
  notes: string | null;
  weather_updated_at: string | null;
  latest_weather_record_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface RequirementListQuery {
  shelter_id?: string;
  category?: RequirementItemCategory;
  status?: RequirementStatus;
  urgency_level?: UrgencyLevel;
  limit?: number;
}

export interface PriorityShelterItem {
  shelter_id: string;
  urgency_score: number;
  urgency_level: UrgencyLevel;
  is_cold_night_triggered: boolean;
  is_weather_stale: boolean;
  active_requirements_count: number;
  total_quantity_needed: number;
  total_quantity_fulfilled: number;
  total_quantity_remaining: number;
  latest_weather_record_id: string | null;
  weather_updated_at: string | null;
  min_forecast_temp_c: number | null;
  city: string | null;
}

export interface PriorityFeedResponse {
  items: PriorityShelterItem[];
  total: number;
  cold_night_only: boolean;
  city_filter: string | null;
  generated_at: string;
}

export interface PriorityFeedQuery {
  city?: string;
  cold_night_only?: boolean;
  limit?: number;
}
