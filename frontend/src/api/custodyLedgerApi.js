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

export const custodyLedgerApi = {
  // Handovers & Dispatch
  dispatchReservation: (payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post("/handovers/dispatch", payload, { idempotencyKey }),
  listHandovers: (params) => apiClient.get(`/handovers${buildQuery(params)}`),
  getHandover: (handoverId) => apiClient.get(`/handovers/${handoverId}`),

  // OTP & Shelter Count
  generateOtp: (handoverId, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post(`/handovers/${handoverId}/otp`, {}, { idempotencyKey }),
  submitShelterCount: (handoverId, payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post(`/handovers/${handoverId}/shelter-count`, payload, { idempotencyKey }),
  unlockOtp: (handoverId, payload = {}) =>
    apiClient.post(`/admin/handovers/${handoverId}/unlock-otp`, payload),

  // Donor Acknowledgement
  acknowledgeHandover: (handoverId, payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post(`/handovers/${handoverId}/acknowledge`, payload, { idempotencyKey }),

  // Honest Ledger (read-only)
  listLedger: (params) => apiClient.get(`/ledger${buildQuery(params)}`),
  getLedgerEntry: (entryNumber) => apiClient.get(`/ledger/${entryNumber}`),
  verifyChain: () => apiClient.get("/ledger/verify-chain"),

  // Reconciliation
  getLatestReconciliation: () => apiClient.get("/admin/reconciliation/latest"),
  runReconciliation: () => apiClient.post("/admin/reconciliation/run", {}),

  // Investigations
  listInvestigations: (params) => apiClient.get(`/investigations${buildQuery(params)}`),
  getInvestigation: (invId) => apiClient.get(`/investigations/${invId}`),
  claimInvestigation: (invId) => apiClient.post(`/investigations/${invId}/claim`, {}),
  resolveInvestigation: (invId, payload, idempotencyKey = createIdempotencyKey()) =>
    apiClient.post(`/investigations/${invId}/resolve`, payload, { idempotencyKey }),

  // SLA Overdue & Admin Overview
  getSlaOverdue: () => apiClient.get("/admin/sla-overdue"),
  getAdminOverview: () => apiClient.get("/admin/dashboard/overview"),
};
