import { useEffect, useState } from "react";
import { Alert, Button, Input, Modal, Select, Textarea } from "../../../components";
import { createIdempotencyKey, inventoryApi } from "../../../api/inventoryApi";

/**
 * Reusable Reserve Stock modal (exported for Member 3's Donor Needs Board).
 */
export function ReserveStockModal({
  open,
  onClose,
  onReserved,
  defaultLotId = "",
  shelterId: preselectedShelterId = "",
  shelterName = "",
  shelterRequestId = "",
  itemType: requiredItemType = "",
  suggestedQty = "",
}) {
  const [lots, setLots] = useState([]);
  const [shelters, setShelters] = useState([]);
  const [lotId, setLotId] = useState(defaultLotId);
  const [shelterId, setShelterId] = useState(preselectedShelterId);
  const [quantity, setQuantity] = useState(suggestedQty ? String(suggestedQty) : "1");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [idempotencyKey, setIdempotencyKey] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setNotes("");
    setIdempotencyKey(createIdempotencyKey());
    setLotId(defaultLotId || "");
    setShelterId(preselectedShelterId || "");
    setQuantity(suggestedQty ? String(suggestedQty) : "1");

    let active = true;
    setLoading(true);
    Promise.all([
      inventoryApi.listLots({ status: "OPEN", item_type: requiredItemType || undefined, page_size: 100 }),
      preselectedShelterId ? Promise.resolve([]) : inventoryApi.listVerifiedShelters(),
    ])
      .then(([lotRes, shelterRes]) => {
        if (!active) return;
        const availableLots = (lotRes?.items || []).filter((l) => l.available_qty > 0);
        setLots(availableLots);
        if (!defaultLotId && availableLots.length > 0) {
          setLotId(availableLots[0].id);
        }
        const shelterList = Array.isArray(shelterRes)
          ? shelterRes
          : shelterRes?.items || [];
        setShelters(shelterList);
        if (!preselectedShelterId && shelterList.length > 0) {
          setShelterId(shelterList[0].id || shelterList[0].shelter_id || "");
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || "Could not load available lots or verified shelters.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [open, defaultLotId, preselectedShelterId, requiredItemType, suggestedQty]);

  const selectedLot = lots.find((l) => l.id === lotId);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    const qty = Number.parseInt(quantity, 10);
    if (!lotId) {
      setError("Please select an open inventory lot.");
      return;
    }
    if (!shelterId) {
      setError("Please select a verified shelter.");
      return;
    }
    if (!Number.isInteger(qty) || qty < 1) {
      setError("Quantity must be a positive whole number.");
      return;
    }
    if (selectedLot && qty > selectedLot.available_qty) {
      setError(`Only ${selectedLot.available_qty} units are available in this lot.`);
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        lot_id: lotId,
        shelter_id: shelterId,
        quantity: qty,
        notes: notes.trim() || undefined,
        shelter_request_id: shelterRequestId || undefined,
      };
      const result = await inventoryApi.createReservation(payload, idempotencyKey);
      onReserved?.(result);
      onClose?.();
    } catch (err) {
      setError(err.message || "Failed to reserve stock.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={submitting ? undefined : onClose}
      title="Reserve stock for verified shelter"
      description={
        shelterName
          ? `Allocating ${requiredItemType || "items"} for ${shelterName}. Atomic check prevents double-promising.`
          : "Reserve available inventory atomically. Only verified shelters can receive donations."
      }
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={handleSubmit}
            loading={submitting}
            disabled={loading || lots.length === 0}
          >
            Confirm reservation
          </Button>
        </>
      }
    >
      <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
        {error && <Alert variant="danger">{error}</Alert>}
        {!loading && lots.length === 0 && (
          <Alert variant="warning">
            No open inventory lots with available {requiredItemType || "stock"} found. Register a
            lot first on the Inventory page.
          </Alert>
        )}

        <Select
          label="Source inventory lot"
          value={lotId}
          onChange={(e) => setLotId(e.target.value)}
          disabled={loading || lots.length === 0}
        >
          {lots.map((l) => (
            <option key={l.id} value={l.id}>
              {l.item_type} ({l.condition}) — {l.available_qty} available · {l.collection_point_name || l.collection_point_id}
            </option>
          ))}
        </Select>

        {preselectedShelterId ? (
          <Input
            label="Verified shelter"
            value={shelterName || preselectedShelterId}
            disabled
          />
        ) : (
          <Select
            label="Verified shelter"
            value={shelterId}
            onChange={(e) => setShelterId(e.target.value)}
            disabled={loading || shelters.length === 0}
          >
            {shelters.length === 0 && <option value="">No verified shelters found</option>}
            {shelters.map((s) => {
              const sid = s.id || s.shelter_id;
              return (
                <option key={sid} value={sid}>
                  {s.organization_name} ({s.city})
                </option>
              );
            })}
          </Select>
        )}

        <Input
          label={`Quantity to reserve${selectedLot ? ` (max ${selectedLot.available_qty})` : ""}`}
          type="number"
          min="1"
          max={selectedLot?.available_qty || undefined}
          step="1"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          required
        />

        <Textarea
          label="Packing / handover notes (optional)"
          placeholder="e.g., Packed in 2 sealed sacks"
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </form>
    </Modal>
  );
}
