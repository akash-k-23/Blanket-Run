import { useCallback, useEffect, useState } from "react";
import { MapPin, Pencil, Plus, Power, PowerOff } from "lucide-react";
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
} from "../../../components";
import { inventoryApi } from "../../../api/inventoryApi";
import "../inventory.css";

const EMPTY_FORM = {
  name: "",
  address_text: "",
  city: "",
  state: "",
  postal_code: "",
  operating_hours: "",
  contact_phone: "",
};

export function CollectionPointsPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadPoints = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await inventoryApi.listCollectionPoints({ page_size: 100 });
      setItems(res?.items || []);
    } catch (err) {
      setError(err.message || "Failed to load collection points.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPoints();
  }, [loadPoints]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setModalOpen(true);
  };

  const openEdit = (cp) => {
    setEditing(cp);
    setForm({
      name: cp.name || "",
      address_text: cp.address_text || "",
      city: cp.city || "",
      state: cp.state || "",
      postal_code: cp.postal_code || "",
      operating_hours: cp.operating_hours || "",
      contact_phone: cp.contact_phone || "",
    });
    setFormError("");
    setModalOpen(true);
  };

  const handleSave = async (event) => {
    event.preventDefault();
    setFormError("");
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        operating_hours: form.operating_hours.trim() || null,
      };
      if (editing) {
        await inventoryApi.updateCollectionPoint(editing.id, payload);
        setNotice(`Updated "${form.name}".`);
      } else {
        await inventoryApi.createCollectionPoint(payload);
        setNotice(`Added collection point "${form.name}".`);
      }
      setModalOpen(false);
      await loadPoints();
    } catch (err) {
      setFormError(err.message || "Could not save collection point.");
    } finally {
      setSubmitting(false);
    }
  };

  const toggleActive = async (cp) => {
    setError("");
    setNotice("");
    try {
      await inventoryApi.updateCollectionPoint(cp.id, { is_active: !cp.is_active });
      setNotice(
        !cp.is_active
          ? `Reactivated "${cp.name}".`
          : `Deactivated "${cp.name}".`
      );
      await loadPoints();
    } catch (err) {
      setError(err.message || "Failed to update collection point status.");
    }
  };

  if (loading) {
    return <PageLoader label="Loading collection points..." />;
  }

  return (
    <div className="inv-page">
      <div className="inv-header">
        <div>
          <h1 className="inv-title">Collection Points</h1>
          <p className="inv-subtitle">
            Manage physical storage points where blankets and jackets are staged before dispatch.
          </p>
        </div>
        <Button variant="primary" onClick={openCreate}>
          <Plus size={16} aria-hidden="true" />
          Add collection point
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {items.length === 0 ? (
        <Card>
          <EmptyState
            icon={MapPin}
            title="No collection points yet"
            description="Create your first physical storage address before registering blanket or jacket lots."
            action={
              <Button variant="primary" size="sm" onClick={openCreate}>
                <Plus size={15} aria-hidden="true" />
                Add collection point
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="inv-grid">
          {items.map((cp) => (
            <Card key={cp.id}>
              <CardBody style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
                <div className="inv-card-top">
                  <div>
                    <h2 className="card-title">{cp.name}</h2>
                    <div className="inv-mono">{cp.id}</div>
                  </div>
                  <Badge variant={cp.is_active ? "verified" : "neutral"}>
                    {cp.is_active ? "Active" : "Inactive"}
                  </Badge>
                </div>

                <div className="text-sm" style={{ color: "var(--color-text-muted)" }}>
                  <div>{cp.address_text}</div>
                  <div>
                    {cp.city}, {cp.state} {cp.postal_code}
                  </div>
                </div>

                <div className="inv-meta-list">
                  <div className="inv-meta-item">
                    Hours: <strong>{cp.operating_hours || "Not specified"}</strong>
                  </div>
                  <div className="inv-meta-item">
                    Phone: <strong>{cp.contact_phone}</strong>
                  </div>
                </div>

                <div className="inv-actions">
                  <Button variant="secondary" size="sm" onClick={() => openEdit(cp)}>
                    <Pencil size={14} aria-hidden="true" />
                    Edit
                  </Button>
                  <Button
                    variant={cp.is_active ? "ghost" : "primary"}
                    size="sm"
                    onClick={() => toggleActive(cp)}
                  >
                    {cp.is_active ? (
                      <>
                        <PowerOff size={14} aria-hidden="true" />
                        Deactivate
                      </>
                    ) : (
                      <>
                        <Power size={14} aria-hidden="true" />
                        Reactivate
                      </>
                    )}
                  </Button>
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={submitting ? undefined : () => setModalOpen(false)}
        title={editing ? "Edit collection point" : "Add collection point"}
        description="Plain-text storage address used for inventory tracking."
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)} disabled={submitting}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleSave} loading={submitting}>
              {editing ? "Save changes" : "Create point"}
            </Button>
          </>
        }
      >
        <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
          {formError && <Alert variant="danger">{formError}</Alert>}
          <Input
            label="Location name"
            placeholder="e.g., Hostel Block B Storage"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            required
          />
          <Input
            label="Street address"
            placeholder="Campus Gate 2, Ring Road"
            value={form.address_text}
            onChange={(e) => setForm({ ...form, address_text: e.target.value })}
            required
          />
          <div className="inv-form-grid">
            <Input
              label="City"
              value={form.city}
              onChange={(e) => setForm({ ...form, city: e.target.value })}
              required
            />
            <Input
              label="State"
              value={form.state}
              onChange={(e) => setForm({ ...form, state: e.target.value })}
              required
            />
          </div>
          <div className="inv-form-grid">
            <Input
              label="Postal code"
              value={form.postal_code}
              onChange={(e) => setForm({ ...form, postal_code: e.target.value })}
              required
            />
            <Input
              label="Contact phone"
              value={form.contact_phone}
              onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
              required
            />
          </div>
          <Input
            label="Operating hours (optional)"
            placeholder="e.g., 10:00–19:00"
            value={form.operating_hours}
            onChange={(e) => setForm({ ...form, operating_hours: e.target.value })}
          />
        </form>
      </Modal>
    </div>
  );
}
