/**
 * Shared HTTP API Client for Blanket Run – Warm Chain.
 * Owned jointly across modules (led by Member 1 per architecture/10_TEAM_TASK_ALLOCATION.md).
 *
 * Features:
 * - Configurable base URL via VITE_API_BASE_URL (defaults to "/api/v1" Vite dev proxy)
 * - Automatic Bearer JWT header attachment from sessionStorage
 * - Optional Idempotency-Key header support for M2/M4 mutations
 * - Normalized ApiError matching FastAPI's { error: { code, message, details, correlation_id } }
 * - Global unauthorized handler hook so expired/invalid tokens trigger clean sign-out
 */

const TOKEN_STORAGE_KEY = "blanket_run_access_token";
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/+$/, "");

let unauthorizedHandler = null;

export class ApiError extends Error {
  constructor({ status, code, message, details = {}, correlationId = null }) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.correlationId = correlationId;
  }

  get isUnauthorized() {
    return this.status === 401;
  }

  get isDatabaseNotConfigured() {
    return this.status === 503 && this.code === "DATABASE_NOT_CONFIGURED";
  }

  get isNetworkError() {
    return this.code === "NETWORK_ERROR";
  }
}

export function getStoredToken() {
  try {
    return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // sessionStorage unavailable (e.g., restricted browsing context)
  }
}

export function clearStoredToken() {
  setStoredToken(null);
}

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = typeof handler === "function" ? handler : null;
}

function extractValidationSummary(details) {
  const errors = details?.errors;
  if (!Array.isArray(errors) || errors.length === 0) {
    return null;
  }
  const first = errors[0];
  const loc = Array.isArray(first.loc)
    ? first.loc.filter((part) => part !== "body").join(".")
    : "";
  const msg = first.msg || "Invalid value";
  return loc ? `${loc}: ${msg}` : msg;
}

function normalizeErrorResponse(status, payload, responseCorrelationId) {
  const envelope = payload?.error;
  if (envelope && typeof envelope === "object") {
    const details = envelope.details || {};
    const validationSummary =
      envelope.code === "VALIDATION_ERROR" ? extractValidationSummary(details) : null;
    return new ApiError({
      status,
      code: envelope.code || "API_ERROR",
      message: validationSummary || envelope.message || "The request could not be completed.",
      details,
      correlationId: envelope.correlation_id || responseCorrelationId || null,
    });
  }

  const fallbackMessage =
    typeof payload?.detail === "string"
      ? payload.detail
      : `Request failed with status ${status}.`;

  return new ApiError({
    status,
    code: status === 401 ? "UNAUTHORIZED" : "API_ERROR",
    message: fallbackMessage,
    details: {},
    correlationId: responseCorrelationId || null,
  });
}

export async function apiRequest(path, options = {}) {
  const {
    method = "GET",
    body,
    token,
    headers = {},
    idempotencyKey,
    skipAuth = false,
    suppressUnauthorizedHandler = false,
    signal,
  } = options;

  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const requestHeaders = { ...headers };

  if (body !== undefined) {
    requestHeaders["Content-Type"] = "application/json";
  }

  if (idempotencyKey) {
    requestHeaders["Idempotency-Key"] = idempotencyKey;
  }

  if (!skipAuth) {
    const authToken = token !== undefined ? token : getStoredToken();
    if (authToken) {
      requestHeaders.Authorization = `Bearer ${authToken}`;
    }
  }

  let response;
  try {
    response = await fetch(url, {
      method,
      headers: requestHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw err;
    }
    throw new ApiError({
      status: 0,
      code: "NETWORK_ERROR",
      message:
        "Cannot reach the Blanket Run API server. Make sure FastAPI is running on localhost:8000.",
      details: { cause: err?.message || "network failure" },
    });
  }

  const contentType = response.headers.get("content-type") || "";
  const correlationId = response.headers.get("X-Correlation-ID");
  let payload = null;

  if (contentType.includes("application/json")) {
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  } else if (response.status !== 204) {
    const text = await response.text();
    payload = text ? { detail: text } : null;
  }

  if (!response.ok) {
    const apiError = normalizeErrorResponse(response.status, payload, correlationId);
    if (
      apiError.status === 401 &&
      !suppressUnauthorizedHandler &&
      !skipAuth &&
      unauthorizedHandler
    ) {
      unauthorizedHandler(apiError);
    }
    throw apiError;
  }

  return payload;
}

export const apiClient = {
  baseUrl: API_BASE_URL,
  get: (path, options) => apiRequest(path, { ...options, method: "GET" }),
  post: (path, body, options) => apiRequest(path, { ...options, method: "POST", body }),
  patch: (path, body, options) => apiRequest(path, { ...options, method: "PATCH", body }),
  delete: (path, options) => apiRequest(path, { ...options, method: "DELETE" }),
};
