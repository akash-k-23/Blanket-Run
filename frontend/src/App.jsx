import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { Compass } from "lucide-react";
import { AppShell, Card, EmptyState, PageLoader } from "./components";
import { getHomePathForRole } from "./utils/format";
import { AuthProvider, useAuth } from "./features/identity/AuthContext";
import { ProtectedRoute } from "./features/identity/ProtectedRoute";
import { AdminVerificationsPage } from "./features/identity/pages/AdminVerificationsPage";
import { DonorProfilePage } from "./features/identity/pages/DonorProfilePage";
import { LoginPage } from "./features/identity/pages/LoginPage";
import { RegisterPage } from "./features/identity/pages/RegisterPage";
import { ShelterProfilePage } from "./features/identity/pages/ShelterProfilePage";
import { AdminInventoryPage } from "./features/inventory/pages/AdminInventoryPage";
import { CollectionPointsPage } from "./features/inventory/pages/CollectionPointsPage";
import { DonorInventoryPage } from "./features/inventory/pages/DonorInventoryPage";
import { DonorReservationsPage } from "./features/inventory/pages/DonorReservationsPage";
import { custodyLedgerRoutes } from "./features/custody_ledger";
import { AdminRequestsPage } from "./features/shelter_requests/pages/AdminRequestsPage";
import { DonorNeedsBoardPage } from "./features/shelter_requests/pages/DonorNeedsBoardPage";
import { ShelterRequirementsPage } from "./features/shelter_requests/pages/ShelterRequirementsPage";
import { ShelterWeatherPage } from "./features/shelter_requests/pages/ShelterWeatherPage";

function HomeRedirect() {
  const { isAuthenticated, user, initializing } = useAuth();
  if (initializing) {
    return <PageLoader label="Loading Blanket Run..." />;
  }
  if (isAuthenticated && user) {
    return <Navigate to={getHomePathForRole(user.role)} replace />;
  }
  return <Navigate to="/login" replace />;
}

function NotFoundPage() {
  return (
    <div style={{ maxWidth: 520, margin: "2rem auto" }}>
      <Card>
        <EmptyState
          icon={Compass}
          title="Page not found"
          description="The page you requested does not exist or has been moved."
          action={
            <Link to="/" className="btn btn-primary btn-sm">
              Return home
            </Link>
          }
        />
      </Card>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<HomeRedirect />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/admin/login" element={<LoginPage adminMode />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              path="/donor/profile"
              element={
                <ProtectedRoute allowedRoles={["DONOR"]}>
                  <DonorProfilePage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/donor/collection-points"
              element={
                <ProtectedRoute allowedRoles={["DONOR"]}>
                  <CollectionPointsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/donor/inventory"
              element={
                <ProtectedRoute allowedRoles={["DONOR"]}>
                  <DonorInventoryPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/donor/reservations"
              element={
                <ProtectedRoute allowedRoles={["DONOR"]}>
                  <DonorReservationsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/shelter/profile"
              element={
                <ProtectedRoute allowedRoles={["SHELTER"]}>
                  <ShelterProfilePage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/admin/verifications"
              element={
                <ProtectedRoute allowedRoles={["ADMIN"]}>
                  <AdminVerificationsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/admin/inventory"
              element={
                <ProtectedRoute allowedRoles={["ADMIN"]}>
                  <AdminInventoryPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/admin/requests"
              element={
                <ProtectedRoute allowedRoles={["ADMIN"]}>
                  <AdminRequestsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/donor/needs-board"
              element={
                <ProtectedRoute allowedRoles={["DONOR", "ADMIN"]}>
                  <DonorNeedsBoardPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/shelter/requirements"
              element={
                <ProtectedRoute allowedRoles={["SHELTER"]}>
                  <ShelterRequirementsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/shelter/weather"
              element={
                <ProtectedRoute allowedRoles={["SHELTER"]}>
                  <ShelterWeatherPage />
                </ProtectedRoute>
              }
            />

            {custodyLedgerRoutes}

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </AppShell>
      </AuthProvider>
    </BrowserRouter>
  );
}
