import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Snowflake, Trash2 } from "lucide-react";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  PageLoader,
  Select,
} from "../../../components";
import { inventoryApi } from "../../../api/inventoryApi";
import { shelterRequestsApi } from "../../../api/shelterRequestsApi";
import "../../inventory/inventory.css";

const URGENCY_BADGE = {
  critical: "danger",
  high: "warning",
  moderate: "info",
  low: "success",
};

const STATUS_BADGE = {
  open: "info",
  partially_fulfilled: "warning",
  fulfilled: "verified",
  closed: "neutral",
};

export function AdminRequestsPage() {
  const [items, setItems] = useState([]);
  const [shelterMap, setShelterMap] = useState({});
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [urgencyFilter, setUrgencyFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [closingId, setClosingId] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [reqRes, sheltersRes] = await Promise.all([
        shelterRequestsApi.listRequirements({
          category: categoryFilter || undefined,
          status: statusFilter || undefined,
          urgency_level: urgencyFilter || undefined,
          limit: 200,
        }),
        inventoryApi.listVerifiedShelters().catch(() => []),
      ]);
      setItems(reqRes?.data || []);

      const list = Array.isArray(sheltersRes) ? sheltersRes : sheltersRes?.items || [];
      const map = {};
      list.forEach((s) => {
        const sid = s.id || s.shelter_id;
        if (sid) {
          map[sid] = s.city ? `${s.organization_name} (${s.city})` : s.organization_name;
        }
      });
      setShelterMap(map);
    } catch (err) {
      setError(err.message || "Could not load shelter blanket/jacket requests.");
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, statusFilter, urgencyFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleClose = async (req) => {
    setError("");
    setNotice("");
    setClosingId(req.id);
    try {
      await shelterRequestsApi.closeRequirement(req.id);
      setNotice(`Closed ${req.category} request (${req.id}).`);
      await load();
    } catch (err) {
      setError(err.message || "Could not close requirement.");
    } finally {
      setClosingId("");
    }
  };

  if (loading) return <PageLoader label="Loading shelter requests..." />;

  const activeItems = items.filter((r) => r.status === "open" || r.status === "partially_fulfilled");
  const totalNeeded = items.reduce((sum, r) => sum + Number(r.quantity_needed || 0), 0);
  const totalRemaining = activeItems.reduce((sum, r) => sum + Number(r.quantity_remaining || 0), 0);
  const coldNightCount = activeItems.filter((r) => r.is_cold_night_triggered).length;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: "1rem",
          flexWrap: "wrap",
        }}
      >
        <div>
          <h1
            style={{
              fontFamily: "var(--font-display)",
              fontSize: "var(--text-2xl)",
              color: "var(--color-forest)",
              fontWeight: 700,
            }}
          >
            Shelter Requests
          </h1>
          <p className="text-sm text-muted" style={{ marginTop: "0.25rem" }}>
            Monitor every blanket and jacket request submitted by verified shelters, ranked with Cold-Night urgency.
          </p>
        </div>
        <Button variant="secondary" onClick={load}>
          <RefreshCw size={15} aria-hidden="true" />
          Refresh
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <div className="inv-stats-grid">
        <div className="inv-stat-card">
          <span className="inv-stat-label">Total Requests</span>
          <span className="inv-stat-value inv-stat-value--forest">{items.length}</span>
        </div>
        <div className="inv-stat-card">
          <span className="inv-stat-label">Active Requests</span>
          <span className="inv-stat-value">{activeItems.length}</span>
        </div>
        <div className="inv-stat-card">
          <span className="inv-stat-label">Total Needed</span>
          <span className="inv-stat-value inv-stat-value--forest">{totalNeeded}</span>
        </div>
        <div className="inv-stat-card">
          <span className="inv-stat-label">Remaining Open</span>
          <span className="inv-stat-value inv-stat-value--amber">{totalRemaining}</span>
        </div>
        <div className="inv-stat-card">
          <span className="inv-stat-label">Cold-Night Triggered</span>
          <span className="inv-stat-value inv-stat-value--danger">{coldNightCount}</span>
        </div>
      </div>

      <div className="inv-filter-bar">
        <div className="inv-filter-item">
          <Select
            label="Category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
          >
            <option value="">All items</option>
            <option value="blanket">Blankets</option>
            <option value="jacket">Jackets</option>
          </Select>
        </div>
        <div className="inv-filter-item">
          <Select
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="open">Open</option>
            <option value="partially_fulfilled">Partially Fulfilled</option>
            <option value="fulfilled">Fulfilled</option>
            <option value="closed">Closed</option>
          </Select>
        </div>
        <div className="inv-filter-item">
          <Select
            label="Urgency"
            value={urgencyFilter}
            onChange={(e) => setUrgencyFilter(e.target.value)}
          >
            <option value="">All urgency levels</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="moderate">Moderate</option>
            <option value="low">Low</option>
          </Select>
        </div>
      </div>

      {items.length === 0 ? (
        <Card>
          <EmptyState
            icon={Snowflake}
            title="No shelter requests found"
            description="When verified shelters request blankets or jackets, they will appear here automatically."
          />
        </Card>
      ) : (
        <Card>
          <CardBody className="inv-table-wrap" style={{ padding: 0 }}>
            <table className="inv-table">
              <thead>
                <tr>
                  <th>Shelter</th>
                  <th>Item</th>
                  <th>Needed / Fulfilled / Remaining</th>
                  <th>Urgency</th>
                  <th>Cold-Night</th>
                  <th>Status</th>
                  <th>Notes</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((req) => (
                  <tr key={req.id}>
                    <td>
                      <strong>{shelterMap[req.shelter_id] || req.shelter_id}</strong>
                      <div className="inv-mono">{req.id}</div>
                    </td>
                    <td style={{ textTransform: "capitalize" }}>
                      <strong>{req.category}</strong>
                      {req.preferred_condition && (
                        <div className="text-xs text-muted">{req.preferred_condition}</div>
                      )}
                    </td>
                    <td>
                      <strong>{req.quantity_needed}</strong> / {req.quantity_fulfilled} /{" "}
                      <strong>{req.quantity_remaining}</strong>
                    </td>
                    <td>
                      <Badge variant={URGENCY_BADGE[req.urgency_level] || "neutral"}>
                        {String(req.urgency_level).toUpperCase()} ({Math.round(req.urgency_score || 0)})
                      </Badge>
                    </td>
                    <td>
                      {req.is_cold_night_triggered ? (
                        <Badge variant="warning" dot={false}>Active</Badge>
                      ) : (
                        <span className="text-xs text-muted">No</span>
                      )}
                    </td>
                    <td>
                      <Badge variant={STATUS_BADGE[req.status] || "neutral"} dot={false}>
                        {String(req.status).replace("_", " ")}
                      </Badge>
                    </td>
                    <td className="text-xs text-muted" style={{ maxWidth: 200 }}>
                      {req.notes || "—"}
                    </td>
                    <td>
                      {req.status !== "closed" ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          loading={closingId === req.id}
                          onClick={() => handleClose(req)}
                        >
                          <Trash2 size={14} aria-hidden="true" />
                          Close
                        </Button>
                      ) : (
                        <span className="text-xs text-muted">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
      )}
    </div>
  );
}
