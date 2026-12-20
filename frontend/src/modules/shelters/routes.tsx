import { Navigate, Route } from "react-router-dom";
import { ShelterLayout } from "./components/layout/ShelterLayout";
import { ShelterDashboardPage } from "./pages/ShelterDashboardPage";
import { ShelterRequirementsPage } from "./pages/ShelterRequirementsPage";
import { ColdNightMonitorPage } from "./pages/ColdNightMonitorPage";
import { PriorityFeedPage } from "./pages/PriorityFeedPage";
import { WeatherHistoryPage } from "./pages/WeatherHistoryPage";
import { ShelterProfilePage } from "./pages/ShelterProfilePage";

/**
 * Member 3 route registration.
 * Mounted inside shared AppRouter under `<MainLayout />`.
 */
export const shelterRoutes = [
  <Route key="shelters-layout" path="/shelters" element={<ShelterLayout />}>
    <Route index element={<ShelterDashboardPage />} />
    <Route path="requirements" element={<ShelterRequirementsPage />} />
    <Route path="cold-night" element={<ColdNightMonitorPage />} />
    <Route path="priority" element={<PriorityFeedPage />} />
    <Route path="priority-feed" element={<PriorityFeedPage />} />
    <Route path="weather-history" element={<WeatherHistoryPage />} />
    <Route path="profile" element={<ShelterProfilePage />} />
    <Route path="*" element={<Navigate to="/shelters" replace />} />
  </Route>,
];
