import axios from "axios";
import { apiClient } from "@/services/apiClient";
import type {
  ApiErrorResponse,
  ApiResponse,
  PriorityFeedQuery,
  PriorityFeedResponse,
  RequirementCreateRequest,
  RequirementListQuery,
  RequirementResponse,
  RequirementUpdateRequest,
  ShelterCurrentWeatherPayload,
  ShelterForecastPayload,
  ShelterHistoricalWeatherPayload,
  ShelterStoredHistoryPayload,
} from "../types";

/**
 * Typed error raised by Member 3 shelter service wrappers.
 * Preserves HTTP status code & backend error_code while sanitizing messages.
 */
export class ShelterApiError extends Error {
  readonly statusCode: number | null;
  readonly errorCode: string;
  readonly isNetworkError: boolean;

  constructor(
    message: string,
    options?: {
      statusCode?: number | null;
      errorCode?: string;
      isNetworkError?: boolean;
    }
  ) {
    super(message);
    this.name = "ShelterApiError";
    this.statusCode = options?.statusCode ?? null;
    this.errorCode = options?.errorCode ?? "SHELTER_API_ERROR";
    this.isNetworkError = options?.isNetworkError ?? false;
  }
}

const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

const STATUS_FALLBACK_MESSAGES: Record<number, string> = {
  401: "Authentication required. Please sign in to access shelter weather.",
  403: "You are not authorized to access this shelter's weather data.",
  404: "Shelter profile or weather record was not found.",
  422: "The requested weather parameters are invalid.",
  503: "Weather service is temporarily unavailable. Please try again shortly.",
};

function isObjectRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isApiErrorBody(value: unknown): value is ApiErrorResponse {
  return (
    isObjectRecord(value) &&
    typeof value.error_code === "string" &&
    typeof value.message === "string"
  );
}

function unwrapApiResponse<T>(raw: unknown): T {
  if (!isObjectRecord(raw)) {
    throw new ShelterApiError("Received an unexpected response format from server.", {
      errorCode: "MALFORMED_RESPONSE",
    });
  }

  const envelope = raw as Partial<ApiResponse<T>>;
  if (envelope.success !== true || envelope.data === undefined || envelope.data === null) {
    const safeMessage =
      typeof envelope.message === "string" && envelope.message.trim().length > 0
        ? envelope.message
        : "Server returned an incomplete weather response.";
    throw new ShelterApiError(safeMessage, {
      errorCode: "MALFORMED_RESPONSE",
    });
  }

  return envelope.data;
}

export function normalizeShelterApiError(error: unknown): ShelterApiError {
  if (error instanceof ShelterApiError) {
    return error;
  }

  if (axios.isAxiosError(error)) {
    if (!error.response) {
      return new ShelterApiError(
        "Unable to reach the server. Check your connection and try again.",
        {
          statusCode: null,
          errorCode: error.code === "ECONNABORTED" ? "REQUEST_TIMEOUT" : "NETWORK_ERROR",
          isNetworkError: true,
        }
      );
    }

    const status = error.response.status;
    const body: unknown = error.response.data;

    if (isApiErrorBody(body)) {
      const sanitizedMessage =
        status >= 500
          ? STATUS_FALLBACK_MESSAGES[status] ?? "A server error occurred while fetching weather."
          : body.message;
      return new ShelterApiError(sanitizedMessage, {
        statusCode: status,
        errorCode: body.error_code,
      });
    }

    return new ShelterApiError(
      STATUS_FALLBACK_MESSAGES[status] ?? "Failed to retrieve shelter weather data.",
      {
        statusCode: status,
        errorCode: `HTTP_${status}`,
      }
    );
  }

  return new ShelterApiError("An unexpected error occurred while loading weather data.", {
    errorCode: "UNKNOWN_ERROR",
  });
}

function assertValidShelterId(shelterId: string): string {
  const trimmed = shelterId.trim();
  if (!trimmed) {
    throw new ShelterApiError("A valid shelter ID is required.", {
      statusCode: 422,
      errorCode: "INVALID_SHELTER_ID",
    });
  }
  return encodeURIComponent(trimmed);
}

function assertValidIsoDate(value: string, label: string): string {
  const trimmed = value.trim();
  if (!ISO_DATE_PATTERN.test(trimmed)) {
    throw new ShelterApiError(`${label} must use YYYY-MM-DD format.`, {
      statusCode: 422,
      errorCode: "INVALID_DATE",
    });
  }
  return trimmed;
}

function assertValidDateRange(startDate: string, endDate: string): void {
  if (startDate > endDate) {
    throw new ShelterApiError("Start date cannot be later than end date.", {
      statusCode: 422,
      errorCode: "INVALID_DATE_RANGE",
    });
  }
}

export interface RequestOptions {
  signal?: AbortSignal;
}

/**
 * GET /api/v1/weather/me/current
 * Derives shelter identity server-side from Bearer JWT; sends no coordinates.
 */
export async function getMyCurrentWeather(
  options?: RequestOptions
): Promise<ShelterCurrentWeatherPayload> {
  try {
    const response = await apiClient.get<ApiResponse<ShelterCurrentWeatherPayload>>(
      "/weather/me/current",
      { signal: options?.signal }
    );
    return unwrapApiResponse<ShelterCurrentWeatherPayload>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/weather/me/forecast?days=7
 * Derives shelter identity server-side from Bearer JWT; sends no coordinates.
 */
export async function getMyWeatherForecast(
  days = 7,
  options?: RequestOptions
): Promise<ShelterForecastPayload> {
  if (!Number.isInteger(days) || days < 1 || days > 16) {
    throw new ShelterApiError("Forecast days must be an integer between 1 and 16.", {
      statusCode: 422,
      errorCode: "INVALID_FORECAST_DAYS",
    });
  }

  try {
    const response = await apiClient.get<ApiResponse<ShelterForecastPayload>>(
      "/weather/me/forecast",
      {
        params: { days },
        signal: options?.signal,
      }
    );
    return unwrapApiResponse<ShelterForecastPayload>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/weather/me/history?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
 * Derives shelter identity server-side from Bearer JWT; sends no coordinates.
 */
export async function getMyWeatherHistory(
  startDate: string,
  endDate: string,
  options?: RequestOptions
): Promise<ShelterHistoricalWeatherPayload> {
  const validStart = assertValidIsoDate(startDate, "Start date");
  const validEnd = assertValidIsoDate(endDate, "End date");
  assertValidDateRange(validStart, validEnd);

  try {
    const response = await apiClient.get<ApiResponse<ShelterHistoricalWeatherPayload>>(
      "/weather/me/history",
      {
        params: {
          start_date: validStart,
          end_date: validEnd,
        },
        signal: options?.signal,
      }
    );
    return unwrapApiResponse<ShelterHistoricalWeatherPayload>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/weather/{shelter_id}/latest
 * Owner or admin authorization is enforced by the backend.
 */
export async function getShelterLatestWeather(
  shelterId: string,
  options?: RequestOptions
): Promise<ShelterCurrentWeatherPayload> {
  const encodedId = assertValidShelterId(shelterId);

  try {
    const response = await apiClient.get<ApiResponse<ShelterCurrentWeatherPayload>>(
      `/weather/${encodedId}/latest`,
      { signal: options?.signal }
    );
    return unwrapApiResponse<ShelterCurrentWeatherPayload>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/weather/{shelter_id}/history?limit=24&start_date=&end_date=
 * Owner or admin authorization is enforced by the backend.
 */
export async function getShelterWeatherHistory(
  shelterId: string,
  limit = 24,
  startDate?: string,
  endDate?: string,
  options?: RequestOptions
): Promise<ShelterStoredHistoryPayload> {
  const encodedId = assertValidShelterId(shelterId);
  if (!Number.isInteger(limit) || limit < 1 || limit > 365) {
    throw new ShelterApiError("History limit must be an integer between 1 and 365.", {
      statusCode: 422,
      errorCode: "INVALID_LIMIT",
    });
  }

  const params: Record<string, string | number> = { limit };
  const validStart = startDate !== undefined ? assertValidIsoDate(startDate, "Start date") : undefined;
  const validEnd = endDate !== undefined ? assertValidIsoDate(endDate, "End date") : undefined;

  if (validStart !== undefined && validEnd !== undefined) {
    assertValidDateRange(validStart, validEnd);
  }
  if (validStart !== undefined) params.start_date = validStart;
  if (validEnd !== undefined) params.end_date = validEnd;

  try {
    const response = await apiClient.get<ApiResponse<ShelterStoredHistoryPayload>>(
      `/weather/${encodedId}/history`,
      {
        params,
        signal: options?.signal,
      }
    );
    return unwrapApiResponse<ShelterStoredHistoryPayload>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

function assertValidRequirementId(requirementId: string): string {
  const trimmed = requirementId.trim();
  if (!trimmed) {
    throw new ShelterApiError("A valid requirement ID is required.", {
      statusCode: 422,
      errorCode: "INVALID_REQUIREMENT_ID",
    });
  }
  return encodeURIComponent(trimmed);
}

/**
 * POST /api/v1/requirements
 * Derives shelter ownership server-side from Bearer JWT; never accepts client shelter_id.
 */
export async function createRequirement(
  payload: RequirementCreateRequest,
  options?: RequestOptions
): Promise<RequirementResponse> {
  if (!Number.isInteger(payload.quantity_needed) || payload.quantity_needed < 1) {
    throw new ShelterApiError("Required quantity must be a whole number of at least 1.", {
      statusCode: 422,
      errorCode: "INVALID_QUANTITY",
    });
  }

  try {
    const response = await apiClient.post<ApiResponse<RequirementResponse>>(
      "/requirements",
      payload,
      { signal: options?.signal }
    );
    return unwrapApiResponse<RequirementResponse>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/requirements
 */
export async function listRequirements(
  query?: RequirementListQuery,
  options?: RequestOptions
): Promise<RequirementResponse[]> {
  const params: Record<string, string | number> = {};
  if (query?.shelter_id?.trim()) params.shelter_id = query.shelter_id.trim();
  if (query?.category) params.category = query.category;
  if (query?.status) params.status = query.status;
  if (query?.urgency_level) params.urgency_level = query.urgency_level;
  if (query?.limit !== undefined) {
    if (!Number.isInteger(query.limit) || query.limit < 1 || query.limit > 500) {
      throw new ShelterApiError("Requirement limit must be an integer between 1 and 500.", {
        statusCode: 422,
        errorCode: "INVALID_LIMIT",
      });
    }
    params.limit = query.limit;
  }

  try {
    const response = await apiClient.get<ApiResponse<RequirementResponse[]>>(
      "/requirements",
      { params, signal: options?.signal }
    );
    return unwrapApiResponse<RequirementResponse[]>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/requirements/{requirement_id}
 */
export async function getRequirement(
  requirementId: string,
  options?: RequestOptions
): Promise<RequirementResponse> {
  const encodedId = assertValidRequirementId(requirementId);

  try {
    const response = await apiClient.get<ApiResponse<RequirementResponse>>(
      `/requirements/${encodedId}`,
      { signal: options?.signal }
    );
    return unwrapApiResponse<RequirementResponse>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * PATCH /api/v1/requirements/{requirement_id}
 */
export async function updateRequirement(
  requirementId: string,
  payload: RequirementUpdateRequest,
  options?: RequestOptions
): Promise<RequirementResponse> {
  const encodedId = assertValidRequirementId(requirementId);
  if (
    payload.quantity_needed !== undefined &&
    (!Number.isInteger(payload.quantity_needed) || payload.quantity_needed < 1)
  ) {
    throw new ShelterApiError("Required quantity must be a whole number of at least 1.", {
      statusCode: 422,
      errorCode: "INVALID_QUANTITY",
    });
  }
  if (
    payload.quantity_fulfilled !== undefined &&
    (!Number.isInteger(payload.quantity_fulfilled) || payload.quantity_fulfilled < 0)
  ) {
    throw new ShelterApiError("Fulfilled quantity cannot be negative.", {
      statusCode: 422,
      errorCode: "INVALID_QUANTITY",
    });
  }
  if (
    payload.quantity_needed !== undefined &&
    payload.quantity_fulfilled !== undefined &&
    payload.quantity_fulfilled > payload.quantity_needed
  ) {
    throw new ShelterApiError("Fulfilled quantity cannot exceed required quantity.", {
      statusCode: 422,
      errorCode: "INVALID_QUANTITY",
    });
  }

  try {
    const response = await apiClient.patch<ApiResponse<RequirementResponse>>(
      `/requirements/${encodedId}`,
      payload,
      { signal: options?.signal }
    );
    return unwrapApiResponse<RequirementResponse>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * DELETE /api/v1/requirements/{requirement_id}
 * Soft-closes the requirement after server-side active-reservation verification.
 */
export async function closeRequirement(
  requirementId: string,
  options?: RequestOptions
): Promise<RequirementResponse> {
  const encodedId = assertValidRequirementId(requirementId);

  try {
    const response = await apiClient.delete<ApiResponse<RequirementResponse>>(
      `/requirements/${encodedId}`,
      { signal: options?.signal }
    );
    return unwrapApiResponse<RequirementResponse>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}

/**
 * GET /api/v1/shelters/priority
 * Returns verified shelters ranked by deterministic Member 3 urgency score.
 */
export async function getPriorityFeed(
  query?: PriorityFeedQuery,
  options?: RequestOptions
): Promise<PriorityFeedResponse> {
  const params: Record<string, string | number | boolean> = {};
  if (query?.city?.trim()) params.city = query.city.trim();
  if (query?.cold_night_only !== undefined) {
    params.cold_night_only = query.cold_night_only;
  }
  if (query?.limit !== undefined) {
    if (!Number.isInteger(query.limit) || query.limit < 1 || query.limit > 200) {
      throw new ShelterApiError("Priority feed limit must be an integer between 1 and 200.", {
        statusCode: 422,
        errorCode: "INVALID_LIMIT",
      });
    }
    params.limit = query.limit;
  }

  try {
    const response = await apiClient.get<ApiResponse<PriorityFeedResponse>>(
      "/shelters/priority",
      { params, signal: options?.signal }
    );
    return unwrapApiResponse<PriorityFeedResponse>(response.data);
  } catch (error) {
    throw normalizeShelterApiError(error);
  }
}
