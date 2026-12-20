import { apiClient } from "./client";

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

export const shelterRequestsApi = {
  // Requirements CRUD (Member 3 real FastAPI routes)
  listRequirements: (params) => apiClient.get(`/requirements${buildQuery(params)}`),
  getRequirement: (id) => apiClient.get(`/requirements/${id}`),
  createRequirement: (payload) => apiClient.post("/requirements", payload),
  updateRequirement: (id, payload) => apiClient.patch(`/requirements/${id}`, payload),
  closeRequirement: (id) => apiClient.delete(`/requirements/${id}`),

  // Priority feed (sorted by live weather-driven urgency)
  getPriorityFeed: (params) => apiClient.get(`/shelters/priority${buildQuery(params)}`),

  // Live Open-Meteo weather endpoints
  getMyCurrentWeather: () => apiClient.get("/weather/me/current"),
  getMyForecast: (days = 7) => apiClient.get(`/weather/me/forecast?days=${days}`),
  getMyWeatherHistory: (limit = 20) => apiClient.get(`/weather/me/history?limit=${limit}`),
};
