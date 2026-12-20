import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, MinusCircle, Package, Plus } from "lucide-react";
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
import { createIdempotencyKey, inventoryApi } from "../../../api/inventoryApi";
import { StockBalanceBar } from "../components/StockBalanceBar";
import { ReserveStockModal } from "../components/ReserveStockModal";
import "../inventory.css";

export function DonorInventoryPage() {
  const [lots, setLots] = useState([]);
  const [summary, setSummary] = useState(null);
  const [collectionPoints, setCollectionPoints] = useState([]);
  const [itemFilter, setItemFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Create lot modal
  const [createOpen, setCreateOpen] = useState(false);
  const [createKey, setCreateKey] = useState("");
  const [createForm, setCreateForm] = useState({
    collection_point_id: "",
    item_type: "BLANKET",
    condition: "CLEAN_USED",
    size_label: "ADULT_FREE",
    quantity: "20",
    description: "",
  });
  const [createError, setCreateError] = useState("");
  const [creating, setCreating] = useState(false);

  // Withdraw modal
  const [withdrawLot, setWithdrawLot] = useState(null);
  const [withdrawKey, setWithdrawKey] = useState("");
  const [withdrawQty, setWithdrawQty] = useState("1");
  const [withdrawReason, setWithdrawReason] = useState("");
  const [withdrawError, setWithdrawError] = useState("");
  const [withdrawing, setWithdrawing] = useState(false);

  // Reserve modal
  const [reserveLotId, setReserveLotId] = useState("");
  const [reserveItemType, setReserveItemType] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [lotRes, summaryRes, cpRes] = await Promise.all([
        inventoryApi.listLots({
          item_type: itemFilter || undefined,
          status: statusFilter || undefined,
          page_size: 100,
        }),
        inventoryApi.getSummary(),
        inventoryApi.listCollectionPoints({ is_active: true, page_size: 100 }),
      ]);
      setLots(lotRes?.items || []);
      setSummary(summaryRes || null);
      const activeCps = cpRes?.items || [];
      setCollectionPoints(activeCps);
      if (activeCps.length > 0) {
        setCreateForm((prev) =>
          prev.collection_point_id
            ? prev
            : { ...prev, collection_point_id: activeCps[0].id }
        );
      }
    } catch (err) {
      setError(err.message || "Failed to load inventory.");
    } finally {
      setLoading(false);
    }
  }, [itemFilter, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCreateLot = () => {
    setCreateError("");
    setCreateKey(createIdempotencyKey());
    setCreateOpen(true);
  };

  const handleCreateLot = async (event) => {
    event.preventDefault();
    setCreateError("");
    const qty = Number.parseInt(createForm.quantity, 10);
    if (!createForm.collection_point_id) {
      setCreateError("Please add an active collection point first.");
      return;
    }
    if (!Number.isInteger(qty) || qty < 1) {
      setCreateError("Quantity must be a positive integer.");
      return;
    }
    setCreating(true);
    try {
      const created = await inventoryApi.createLot(
        {
          collection_point_id: createForm.collection_point_id,
          item_type: createForm.item_type,
          condition: createForm.condition,
          size_label: createForm.size_label.trim() || null,
          quantity: qty,
          description: createForm.description.trim() || null,
        },
        createKey
      );
      setNotice(`Registered lot ${created.id} (${created.total_registered_qty} ${created.item_type.toLowerCase()}s).`);
      setCreateOpen(false);
      await loadData();
    } catch (err) {
      setCreateError(err.message || "Failed to register inventory lot.");
    } finally {
      setCreating(false);
    }
  };

  const openWithdraw = (lot) => {
    setWithdrawLot(lot);
    setWithdrawKey(createIdempotencyKey());
    setWithdrawQty("1");
    setWithdrawReason("");
    setWithdrawError("");
  };

  const handleWithdraw = async (event) => {
    event.preventDefault();
    if (!withdrawLot) return;
    setWithdrawError("");
    const qty = Number.parseInt(withdrawQty, 10);
    if (!Number.isInteger(qty) || qty < 1 || qty > withdrawLot.available_qty) {
      setWithdrawError(`Enter a whole number between 1 and ${withdrawLot.available_qty}.`);
      return;
    }
    if (withdrawReason.trim().length < 5) {
      setWithdrawError("Reason must be at least 5 characters.");
      return;
    }
    setWithdrawing(true);
    try {
      await inventoryApi.withdrawStock(
        withdrawLot.id,
        { quantity: qty, reason: withdrawReason.trim() },
        withdrawKey
      );
      setNotice(`Withdrew ${qty} unit(s) from ${withdrawLot.id}.`);
      setWithdrawLot(null);
      await loadData();
    } catch (err) {
      setWithdrawError(err.message || "Failed to withdraw stock.");
    } finally {
      setWithdrawing(false);
    }
  };

  if (loading) {
    return <PageLoader label="Loading inventory lots..." />;
  }

  return (
    <div className="inv-page">
      <div className="inv-header">
        <div>
          <h1 className="inv-title">Inventory Lots</h1>
          <p className="inv-subtitle">
            Register blankets and jackets, track all 7 custody states, and prevent double-promising.
          </p>
        </div>
        <Button variant="primary" onClick={openCreateLot}>
          <Plus size={16} aria-hidden="true" />
          Register lot
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {summary && (
        <div className="inv-stats-grid">
          <div className="inv-stat-card">
            <span className="inv-stat-label">Registered</span>
            <span className="inv-stat-value inv-stat-value--forest">{summary.total_registered_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Available</span>
            <span className="inv-stat-value inv-stat-value--forest">{summary.available_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Reserved</span>
            <span className="inv-stat-value inv-stat-value--amber">{summary.reserved_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">In Transit</span>
            <span className="inv-stat-value">{summary.in_transit_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Delivered</span>
            <span className="inv-stat-value inv-stat-value--forest">{summary.delivered_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Unaccounted</span>
            <span className="inv-stat-value inv-stat-value--danger">{summary.unaccounted_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Withdrawn / Lost</span>
            <span className="inv-stat-value">
              {summary.withdrawn_qty} / {summary.lost_qty}
            </span>
          </div>
        </div>
      )}

      <div className="inv-filter-bar">
        <div className="inv-filter-item">
          <Select
            label="Item type"
            value={itemFilter}
            onChange={(e) => setItemFilter(e.target.value)}
          >
            <option value="">All items</option>
            <option value="BLANKET">Blankets</option>
            <option value="JACKET">Jackets</option>
          </Select>
        </div>
        <div className="inv-filter-item">
          <Select
            label="Lot status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="OPEN">Open</option>
            <option value="CLOSED">Closed</option>
          </Select>
        </div>
      </div>

      {lots.length === 0 ? (
        <Card>
          <EmptyState
            icon={Package}
            title="No inventory lots found"
            description="Register your first blanket or jacket lot from an active collection point."
            action={
              <Button variant="primary" size="sm" onClick={openCreateLot}>
                <Plus size={15} aria-hidden="true" />
                Register lot
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="inv-grid">
          {lots.map((lot) => (
            <Card key={lot.id}>
              <CardBody style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                <div className="inv-card-top">
                  <div>
                    <h2 className="card-title">
                      {lot.item_type} · {lot.condition.replace("_", " ")}
                    </h2>
                    <div className="inv-mono">{lot.id}</div>
                  </div>
                  <Badge variant={lot.status === "OPEN" ? "info" : "neutral"}>
                    {lot.status}
                  </Badge>
                </div>

                {lot.description && (
                  <p className="text-sm text-muted">{lot.description}</p>
                )}

                <div className="inv-meta-list">
                  <div className="inv-meta-item">
                    Point: <strong>{lot.collection_point_name || lot.collection_point_id}</strong>
                  </div>
                  <div className="inv-meta-item">
                    Size: <strong>{lot.size_label || "Standard"}</strong>
                  </div>
                </div>

                <StockBalanceBar lot={lot} />

                <div className="inv-actions">
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={lot.available_qty === 0}
                    onClick={() => {
                      setReserveLotId(lot.id);
                      setReserveItemType(lot.item_type);
                    }}
                  >
                    <ArrowUpRight size={14} aria-hidden="true" />
                    Reserve stock
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={lot.available_qty === 0}
                    onClick={() => openWithdraw(lot)}
                  >
                    <MinusCircle size={14} aria-hidden="true" />
                    Withdraw
                  </Button>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      {/* Register Lot Modal */}
      <Modal
        open={createOpen}
        onClose={creating ? undefined : () => setCreateOpen(false)}
        title="Register inventory lot"
        description="Total registered quantity is immutable once created and initializes in Available."
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreateOpen(false)} disabled={creating}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleCreateLot} loading={creating}>
              Register lot
            </Button>
          </>
        }
      >
        <form onSubmit={handleCreateLot} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
          {createError && <Alert variant="danger">{createError}</Alert>}
          {collectionPoints.length === 0 && (
            <Alert variant="warning">
              You have no active collection points. Add one on the Collection Points page first.
            </Alert>
          )}
          <Select
            label="Collection point"
            value={createForm.collection_point_id}
            onChange={(e) => setCreateForm({ ...createForm, collection_point_id: e.target.value })}
          >
            {collectionPoints.map((cp) => (
              <option key={cp.id} value={cp.id}>
                {cp.name} ({cp.city})
              </option>
            ))}
          </Select>
          <div className="inv-form-grid">
            <Select
              label="Item type"
              value={createForm.item_type}
              onChange={(e) => setCreateForm({ ...createForm, item_type: e.target.value })}
            >
              <option value="BLANKET">Blanket</option>
              <option value="JACKET">Jacket</option>
            </Select>
            <Select
              label="Condition"
              value={createForm.condition}
              onChange={(e) => setCreateForm({ ...createForm, condition: e.target.value })}
            >
              <option value="NEW">New</option>
              <option value="CLEAN_USED">Clean Used</option>
            </Select>
          </div>
          <div className="inv-form-grid">
            <Input
              label="Quantity"
              type="number"
              min="1"
              step="1"
              value={createForm.quantity}
              onChange={(e) => setCreateForm({ ...createForm, quantity: e.target.value })}
              required
            />
            <Input
              label="Size label (optional)"
              placeholder="e.g., ADULT_FREE, M, L"
              value={createForm.size_label}
              onChange={(e) => setCreateForm({ ...createForm, size_label: e.target.value })}
            />
          </div>
          <Textarea
            label="Description (optional)"
            placeholder="Bundle details, fabric notes..."
            rows={2}
            value={createForm.description}
            onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })}
          />
        </form>
      </Modal>

      {/* Withdraw Modal */}
      <Modal
        open={Boolean(withdrawLot)}
        onClose={withdrawing ? undefined : () => setWithdrawLot(null)}
        title="Withdraw available stock"
        description={
          withdrawLot
            ? `Only unreserved Available stock (${withdrawLot.available_qty}) can be withdrawn.`
            : ""
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setWithdrawLot(null)} disabled={withdrawing}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleWithdraw} loading={withdrawing}>
              Confirm withdrawal
            </Button>
          </>
        }
      >
        <form onSubmit={handleWithdraw} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
          {withdrawError && <Alert variant="danger">{withdrawError}</Alert>}
          <Input
            label={`Quantity to withdraw (max ${withdrawLot?.available_qty || 0})`}
            type="number"
            min="1"
            max={withdrawLot?.available_qty || 1}
            step="1"
            value={withdrawQty}
            onChange={(e) => setWithdrawQty(e.target.value)}
            required
          />
          <Textarea
            label="Reason (min 5 chars)"
            placeholder="e.g., Damaged during storage inspection"
            rows={2}
            value={withdrawReason}
            onChange={(e) => setWithdrawReason(e.target.value)}
            required
          />
        </form>
      </Modal>

      {/* Reusable Reserve Stock Modal */}
      <ReserveStockModal
        open={Boolean(reserveLotId)}
        defaultLotId={reserveLotId}
        itemType={reserveItemType}
        onClose={() => {
          setReserveLotId("");
          setReserveItemType("");
        }}
        onReserved={async (res) => {
          setNotice(
            `Reserved ${res.reserved_qty} ${res.item_type.toLowerCase()}(s) for shelter ${res.shelter_id}.`
          );
          await loadData();
        }}
      />
    </div>
  );
}
