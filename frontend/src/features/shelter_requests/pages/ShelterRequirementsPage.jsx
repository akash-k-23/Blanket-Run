import { useCallback, useEffect, useState } from "react";
import { Plus, Snowflake, Trash2 } from "lucide-react";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  Input,
  Modal,
  PageLoader,
  Select,
  Textarea,
} from "../../../components";
import { shelterRequestsApi } from "../../../api/shelterRequestsApi";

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

export function ShelterRequirementsPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");
  const [form, setForm] = useState({
    category: "blanket",
    quantity_needed: "20",
    preferred_condition: "",
    notes: "",
  });

  const [closingId, setClosingId] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await shelterRequestsApi.listRequirements();
      setItems(res?.data || []);
    } catch (err) {
      setError(err.message || "Could not load your shelter requirements.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (event) => {
    event.preventDefault();
    setCreateError("");
    const qty = Number.parseInt(form.quantity_needed, 10);
    if (!Number.isInteger(qty) || qty < 1) {
      setCreateError("Quantity needed must be a positive whole number.");
      return;
    }
    setCreating(true);
    try {
      await shelterRequestsApi.createRequirement({
        category: form.category,
        quantity_needed: qty,
        preferred_condition: form.preferred_condition.trim() || undefined,
        notes: form.notes.trim() || undefined,
      });
      setNotice(`Posted request for ${qty} ${form.category}(s). Urgency calculated from live weather.`);
      setCreateOpen(false);
      setForm({ category: "blanket", quantity_needed: "20", preferred_condition: "", notes: "" });
      await load();
    } catch (err) {
      setCreateError(err.message || "Failed to create requirement.");
    } finally {
      setCreating(false);
    }
  };

  const handleClose = async (req) => {
    setError("");
    setNotice("");
    setClosingId(req.id);
    try {
      await shelterRequestsApi.closeRequirement(req.id);
      setNotice(`Closed ${req.category} requirement (${req.id}).`);
      await load();
    } catch (err) {
      setError(err.message || "Could not close requirement.");
    } finally {
      setClosingId("");
    }
  };

  if (loading) return <PageLoader label="Loading shelter requirements..." />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <h1 style={{ fontFamily: "var(--font-display)", fontSize: "var(--text-2xl)", color: "var(--color-forest)", fontWeight: 700 }}>
            Request Blankets & Jackets
          </h1>
          <p className="text-sm text-muted" style={{ marginTop: "0.25rem" }}>
            Verified shelters post winter supply needs here. Live weather automatically computes Cold-Night urgency.
          </p>
        </div>
        <Button variant="primary" onClick={() => { setCreateError(""); setCreateOpen(true); }}>
          <Plus size={16} aria-hidden="true" />
          New requirement
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {items.length === 0 ? (
        <Card>
          <EmptyState
            icon={Snowflake}
            title="No requirements posted yet"
            description="Submit a blanket or jacket request so verified donors can see your shelter on the Priority Needs Board."
            action={
              <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
                <Plus size={15} aria-hidden="true" />
                Request blankets
              </Button>
            }
          />
        </Card>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))", gap: "1rem" }}>
          {items.map((req) => (
            <Card key={req.id}>
              <CardBody style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", alignItems: "flex-start" }}>
                  <div>
                    <h2 className="card-title" style={{ textTransform: "capitalize" }}>
                      {req.category} Request
                    </h2>
                    <div className="text-xs text-muted" style={{ fontFamily: "monospace" }}>
                      {req.id}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", justifyContent: "flex-end" }}>
                    <Badge variant={URGENCY_BADGE[req.urgency_level] || "neutral"}>
                      {String(req.urgency_level).toUpperCase()} ({Math.round(req.urgency_score)})
                    </Badge>
                    <Badge variant={STATUS_BADGE[req.status] || "neutral"} dot={false}>
                      {String(req.status).replace("_", " ")}
                    </Badge>
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "0.5rem", fontSize: "var(--text-sm)" }}>
                  <div>
                    <div className="text-xs text-muted">Needed</div>
                    <strong>{req.quantity_needed}</strong>
                  </div>
                  <div>
                    <div className="text-xs text-muted">Fulfilled</div>
                    <strong>{req.quantity_fulfilled}</strong>
                  </div>
                  <div>
                    <div className="text-xs text-muted">Remaining</div>
                    <strong>{req.quantity_remaining}</strong>
                  </div>
                </div>

                {req.is_cold_night_triggered && (
                  <Alert variant="warning">
                    Cold-Night Trigger active based on your shelter&apos;s weather forecast.
                  </Alert>
                )}
                {req.is_weather_stale && (
                  <Alert variant="info">
                    Weather reading is stale; last known urgency is preserved.
                  </Alert>
                )}
                {req.notes && <p className="text-sm text-muted">{req.notes}</p>}

                {req.status !== "closed" && (
                  <div style={{ display: "flex", justifyContent: "flex-end" }}>
                    <Button
                      variant="ghost"
                      size="sm"
                      loading={closingId === req.id}
                      onClick={() => handleClose(req)}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                      Close request
                    </Button>
                  </div>
                )}
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={creating ? undefined : () => setCreateOpen(false)}
        title="Post blanket or jacket requirement"
        description="Only admin-verified shelters can publish requests. Closing later is blocked if an active donor reservation exists."
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreateOpen(false)} disabled={creating}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleCreate} loading={creating}>
              Submit request
            </Button>
          </>
        }
      >
        <form onSubmit={handleCreate} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
          {createError && <Alert variant="danger">{createError}</Alert>}
          <Select
            label="Item category"
            value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}
          >
            <option value="blanket">Blanket</option>
            <option value="jacket">Jacket</option>
          </Select>
          <Input
            label="Quantity needed"
            type="number"
            min="1"
            step="1"
            value={form.quantity_needed}
            onChange={(e) => setForm({ ...form, quantity_needed: e.target.value })}
            required
          />
          <Input
            label="Preferred condition (optional)"
            placeholder="e.g., new, clean used, heavy wool"
            value={form.preferred_condition}
            onChange={(e) => setForm({ ...form, preferred_condition: e.target.value })}
          />
          <Textarea
            label="Notes for donors (optional)"
            placeholder="e.g., Needed for night hall before temperature drops"
            rows={2}
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
        </form>
      </Modal>
    </div>
  );
}
