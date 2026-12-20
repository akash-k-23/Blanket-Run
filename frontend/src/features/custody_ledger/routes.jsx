import { Route } from "react-router-dom";
import { ProtectedRoute } from "../identity/ProtectedRoute";
import { AdminInvestigationDetailPage } from "./pages/AdminInvestigationDetailPage";
import { AdminInvestigationsPage } from "./pages/AdminInvestigationsPage";
import { AdminLedgerPage } from "./pages/AdminLedgerPage";
import { AdminSlaOverduePage } from "./pages/AdminSlaOverduePage";
import { HandoverDetailPage } from "./pages/HandoverDetailPage";
import { ShelterIncomingPage } from "./pages/ShelterIncomingPage";

/**
 * Drop-in route fragment for mounting Member 4 screens inside `frontend/src/App.jsx`
 * during final team integration.
 */
export const custodyLedgerRoutes = [
  <Route
    key="handover-detail"
    path="/handovers/:id"
    element={
      <ProtectedRoute allowedRoles={["DONOR", "SHELTER", "ADMIN"]}>
        <HandoverDetailPage />
      </ProtectedRoute>
    }
  />,
  <Route
    key="shelter-incoming"
    path="/shelter/incoming"
    element={
      <ProtectedRoute allowedRoles={["SHELTER"]}>
        <ShelterIncomingPage />
      </ProtectedRoute>
    }
  />,
  <Route
    key="admin-investigations"
    path="/admin/investigations"
    element={
      <ProtectedRoute allowedRoles={["ADMIN"]}>
        <AdminInvestigationsPage />
      </ProtectedRoute>
    }
  />,
  <Route
    key="admin-investigation-detail"
    path="/admin/investigations/:id"
    element={
      <ProtectedRoute allowedRoles={["ADMIN"]}>
        <AdminInvestigationDetailPage />
      </ProtectedRoute>
    }
  />,
  <Route
    key="admin-ledger"
    path="/admin/ledger"
    element={
      <ProtectedRoute allowedRoles={["ADMIN"]}>
        <AdminLedgerPage />
      </ProtectedRoute>
    }
  />,
  <Route
    key="admin-sla-overdue"
    path="/admin/sla-overdue"
    element={
      <ProtectedRoute allowedRoles={["ADMIN"]}>
        <AdminSlaOverduePage />
      </ProtectedRoute>
    }
  />,
];
