import { apiClient } from "./client";

export function createIdempotencyKey() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `idemp-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  });
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export const inventoryApi = {
  // Collection points
  listCollectionPoints: (params) =>
    apiClient.get(`/collection-points${buildQuery(params)}`),
  createCollectionPoint: (payload) => apiClient.post("/collection-points", payload),
  updateCollectionPoint: (cpId, payload) =>
    apiClient.patch(`/collection-points/${cpId}`, payload),

  // Inventory lots
  listLots: (params) => apiClient.get(`/inventory/lots${buildQuery(params)}`),
  getLot: (lotId) => apiClient.get(`/inventory/lots/${lotId}`),
  createLot: (payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post("/inventory/lots", payload, { idempotencyKey }),
  withdrawStock: (lotId, payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post(`/inventory/lots/${lotId}/withdraw`, payload, { idempotencyKey }),
  getSummary: () => apiClient.get("/inventory/summary"),

  // Reservations
  listReservations: (params) => apiClient.get(`/reservations${buildQuery(params)}`),
  getReservation: (resId) => apiClient.get(`/reservations/${resId}`),
  createReservation: (payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post("/reservations", payload, { idempotencyKey }),
  cancelReservation: (resId, payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post(`/reservations/${resId}/cancel`, payload, { idempotencyKey }),

  // Verified shelters lookup (Member 1 endpoint reused by ReserveStockModal)
  listVerifiedShelters: () => apiClient.get("/shelters"),
};
