import { apiClient } from "./client";

/**
 * Member 1 — Identity & Verification API bindings.
 * Every path and payload matches backend/app/modules/identity/router.py & schemas.py.
 */
export const identityApi = {
  register(payload) {
    return apiClient.post("/auth/register", payload, {
      skipAuth: true,
      suppressUnauthorizedHandler: true,
    });
  },

  login(credentials) {
    return apiClient.post("/auth/login", credentials, {
      skipAuth: true,
      suppressUnauthorizedHandler: true,
    });
  },

  getMe(options = {}) {
    return apiClient.get("/auth/me", options);
  },

  getIdentityProfile(options = {}) {
    return apiClient.get("/identity/profile", options);
  },

  updateIdentityProfile(payload) {
    return apiClient.patch("/identity/profile", payload);
  },

  getMyDonorProfile(options = {}) {
    return apiClient.get("/donors/profile/me", options);
  },

  updateMyDonorProfile(payload) {
    return apiClient.patch("/donors/profile/me", payload);
  },

  getMyShelterProfile(options = {}) {
    return apiClient.get("/shelters/profile/me", options);
  },

  updateMyShelterProfile(payload) {
    return apiClient.patch("/shelters/profile/me", payload);
  },

  getPendingVerifications(options = {}) {
    return apiClient.get("/admin/verifications/pending", options);
  },

  decideShelterVerification(shelterId, payload) {
    return apiClient.patch(
      `/admin/verifications/${encodeURIComponent(shelterId)}`,
      payload
    );
  },

  decideDonorVerification(donorId, payload) {
    return apiClient.post(
      `/admin/donors/${encodeURIComponent(donorId)}/verify`,
      payload
    );
  },

  getHealth() {
    return apiClient.get("/health", {
      skipAuth: true,
      suppressUnauthorizedHandler: true,
    });
  },
};
