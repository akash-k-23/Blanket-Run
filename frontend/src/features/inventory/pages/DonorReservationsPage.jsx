import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardList, Plus, Send, XCircle } from "lucide-react";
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
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { createIdempotencyKey, inventoryApi } from "../../../api/inventoryApi";
import { ReserveStockModal } from "../components/ReserveStockModal";
import "../inventory.css";

const STATUS_BADGE = {
  ACTIVE: "warning",
  DISPATCHED: "info",
  CANCELLED: "neutral",
};

export function DonorReservationsPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [reserveOpen, setReserveOpen] = useState(false);

  const [dispatchTarget, setDispatchTarget] = useState(null);
  const [dispatchKey, setDispatchKey] = useState("");
  const [dispatchQty, setDispatchQty] = useState("1");
  const [dispatching, setDispatching] = useState(false);
  const [dispatchError, setDispatchError] = useState("");

  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelKey, setCancelKey] = useState("");
  const [cancelReason, setCancelReason] = useState("Donor rescheduled allocation");
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState("");

  const loadReservations = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await inventoryApi.listReservations({
        status: statusFilter || undefined,
        page_size: 100,
      });
      setItems(res?.items || []);
    } catch (err) {
      setError(err.message || "Failed to load reservations.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadReservations();
  }, [loadReservations]);

  const openDispatch = (res) => {
    setDispatchTarget(res);
    setDispatchKey(createIdempotencyKey());
    setDispatchQty(String(res.reserved_qty));
    setDispatchError("");
  };

  const handleDispatch = async () => {
    if (!dispatchTarget) return;
    setDispatchError("");
    const qty = Number.parseInt(dispatchQty, 10);
    if (!Number.isInteger(qty) || qty < 1 || qty > dispatchTarget.reserved_qty) {
      setDispatchError(`Enter a whole number between 1 and ${dispatchTarget.reserved_qty}.`);
      return;
    }
    setDispatching(true);
    try {
      const handover = await custodyLedgerApi.dispatchReservation(
        { reservation_id: dispatchTarget.id, dispatched_qty: qty },
        dispatchKey
      );
      setDispatchTarget(null);
      navigate(`/handovers/${handover.handover_id || handover.id}`);
    } catch (err) {
      setDispatchError(err.message || "Failed to dispatch reservation.");
    } finally {
      setDispatching(false);
    }
  };

  const openCancel = (res) => {
    setCancelTarget(res);
    setCancelKey(createIdempotencyKey());
    setCancelReason("Donor rescheduled allocation");
    setCancelError("");
  };

  const handleCancel = async () => {
    if (!cancelTarget) return;
    setCancelError("");
    setCancelling(true);
    try {
      await inventoryApi.cancelReservation(
        cancelTarget.id,
        { reason: cancelReason.trim() || "Cancelled by donor" },
        cancelKey
      );
      setNotice(
        `Cancelled reservation ${cancelTarget.id}. Returned ${cancelTarget.reserved_qty} unit(s) to Available.`
      );
      setCancelTarget(null);
      await loadReservations();
    } catch (err) {
      setCancelError(err.message || "Failed to cancel reservation.");
    } finally {
      setCancelling(false);
    }
  };

  if (loading) {
    return <PageLoader label="Loading reservations..." />;
  }

  return (
    <div className="inv-page">
      <div className="inv-header">
        <div>
          <h1 className="inv-title">Reservations</h1>
          <p className="inv-subtitle">
            Stock atomically locked for verified shelters. Undispatched reservations can be cancelled safely.
          </p>
        </div>
        <Button variant="primary" onClick={() => setReserveOpen(true)}>
          <Plus size={16} aria-hidden="true" />
          New reservation
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <div className="inv-filter-bar">
        <div className="inv-filter-item">
          <Select
            label="Reservation status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="DISPATCHED">Dispatched</option>
            <option value="CANCELLED">Cancelled</option>
          </Select>
        </div>
      </div>

      {items.length === 0 ? (
        <Card>
          <EmptyState
            icon={ClipboardList}
            title="No reservations yet"
            description="Reserve available blankets or jackets for any admin-verified shelter."
            action={
              <Button variant="primary" size="sm" onClick={() => setReserveOpen(true)}>
                <Plus size={15} aria-hidden="true" />
                New reservation
              </Button>
            }
          />
        </Card>
      ) : (
        <Card>
          <CardBody className="inv-table-wrap" style={{ padding: 0 }}>
            <table className="inv-table">
              <thead>
                <tr>
                  <th>Reservation</th>
                  <th>Item</th>
                  <th>Lot</th>
                  <th>Shelter</th>
                  <th>Reserved</th>
                  <th>Released</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((res) => (
                  <tr key={res.id}>
                    <td>
                      <div className="inv-mono">{res.id}</div>
                      {res.notes && <div className="text-xs text-muted">{res.notes}</div>}
                    </td>
                    <td>{res.item_type}</td>
                    <td className="inv-mono">{res.lot_id}</td>
                    <td className="inv-mono">{res.shelter_id}</td>
                    <td><strong>{res.reserved_qty}</strong></td>
                    <td>{res.released_qty}</td>
                    <td>
                      <Badge variant={STATUS_BADGE[res.status] || "neutral"}>
                        {res.status}
                      </Badge>
                    </td>
                    <td>
                      {res.status === "ACTIVE" ? (
                        <div className="inv-actions">
                          <Button variant="primary" size="sm" onClick={() => openDispatch(res)}>
                            <Send size={13} aria-hidden="true" />
                            Dispatch
                          </Button>
                          <Button variant="ghost" size="sm" onClick={() => openCancel(res)}>
                            <XCircle size={14} aria-hidden="true" />
                            Cancel
                          </Button>
                        </div>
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

      <ReserveStockModal
        open={reserveOpen}
        onClose={() => setReserveOpen(false)}
        onReserved={async (res) => {
          setNotice(
            `Reserved ${res.reserved_qty} ${res.item_type.toLowerCase()}(s) atomically.`
          );
          await loadReservations();
        }}
      />

      <Modal
        open={Boolean(dispatchTarget)}
        onClose={dispatching ? undefined : () => setDispatchTarget(null)}
        title="Dispatch reservation"
        description={
          dispatchTarget
            ? `Reserved: ${dispatchTarget.reserved_qty} unit(s). Undispatched units automatically return to Available.`
            : ""
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setDispatchTarget(null)} disabled={dispatching}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleDispatch} loading={dispatching}>
              Dispatch & open handover
            </Button>
          </>
        }
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
          {dispatchError && <Alert variant="danger">{dispatchError}</Alert>}
          <Input
            label={`Actual quantity dispatched (max ${dispatchTarget?.reserved_qty || 1})`}
            type="number"
            min="1"
            max={dispatchTarget?.reserved_qty || 1}
            step="1"
            value={dispatchQty}
            onChange={(e) => setDispatchQty(e.target.value)}
            required
          />
        </div>
      </Modal>

      <Modal
        open={Boolean(cancelTarget)}
        onClose={cancelling ? undefined : () => setCancelTarget(null)}
        title="Cancel reservation"
        description={
          cancelTarget
            ? `Returns ${cancelTarget.reserved_qty} unit(s) back to Available on lot ${cancelTarget.lot_id}.`
            : ""
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setCancelTarget(null)} disabled={cancelling}>
              Keep active
            </Button>
            <Button variant="danger" onClick={handleCancel} loading={cancelling}>
              Confirm cancellation
            </Button>
          </>
        }
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
          {cancelError && <Alert variant="danger">{cancelError}</Alert>}
          <Textarea
            label="Cancellation reason"
            rows={2}
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
          />
        </div>
      </Modal>
    </div>
  );
}
