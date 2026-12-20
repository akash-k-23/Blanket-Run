import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { PackageCheck } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Input,
  Modal,
  PageLoader,
  Textarea,
} from "../../../components";
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { HandoverStatusBadge } from "../components/HandoverStatusBadge";
import "../custodyLedger.css";

export function ShelterIncomingPage() {
  const [handovers, setHandovers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const [selected, setSelected] = useState(null);
  const [otpCode, setOtpCode] = useState("");
  const [receivedQty, setReceivedQty] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const loadIncoming = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await custodyLedgerApi.listHandovers({ page_size: 50 });
      setHandovers(data.items || []);
    } catch (err) {
      setError(getFriendlyApiError(err, "Unable to load incoming handovers."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadIncoming();
  }, [loadIncoming]);

  const openCountModal = (item) => {
    setSelected(item);
    setOtpCode("");
    setReceivedQty("");
    setNote("");
    setFormError("");
  };

  const handleSubmitCount = async (e) => {
    e.preventDefault();
    if (!/^\d{6}$/.test(otpCode.trim())) {
      setFormError("OTP must be exactly 6 numeric digits.");
      return;
    }
    const parsedQty = Number.parseInt(receivedQty, 10);
    if (Number.isNaN(parsedQty) || parsedQty < 0) {
      setFormError("Received quantity must be a non-negative integer (0 or more).");
      return;
    }

    setSubmitting(true);
    setFormError("");
    setSuccessMsg("");
    try {
      const res = await custodyLedgerApi.submitShelterCount(selected.handover_id, {
        otp_code: otpCode.trim(),
        received_qty: parsedQty,
        note: note.trim() || undefined,
      });
      setSuccessMsg(res.message);
      setSelected(null);
      await loadIncoming();
    } catch (err) {
      setFormError(getFriendlyApiError(err, "Could not verify OTP and record count."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <PageLoader label="Loading incoming deliveries..." />;

  const incoming = handovers.filter((h) => h.status === "IN_TRANSIT");
  const history = handovers.filter((h) => h.status !== "IN_TRANSIT");

  return (
    <div className="cl-page">
      <div className="cl-page-header">
        <div>
          <h1 className="cl-page-title">Incoming Handovers</h1>
          <p className="cl-page-subtitle">
            Submit your blind physical count with the donor&rsquo;s 6-digit OTP. Zero inventory
            moves until the donor independently acknowledges.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadIncoming}>
          Refresh
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      <Card>
        <CardHeader
          title={`Awaiting Physical Count (${incoming.length})`}
          description="Count received items before entering the OTP. Over-receipt automatically opens an investigation."
        />
        <CardBody>
          {incoming.length === 0 ? (
            <EmptyState
              icon={PackageCheck}
              title="No deliveries in transit"
              description="When a donor dispatches stock to your shelter, it will appear here for OTP verification."
            />
          ) : (
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Handover</th>
                    <th>Item</th>
                    <th>Dispatched At</th>
                    <th>SLA Due</th>
                    <th>OTP</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {incoming.map((item) => (
                    <tr key={item.handover_id}>
                      <td className="cl-mono">
                        <Link to={`/handovers/${item.handover_id}`}>
                          {item.handover_id}
                        </Link>
                      </td>
                      <td>{item.item_type}</td>
                      <td>{formatDateTime(item.dispatched_at)}</td>
                      <td>{formatDateTime(item.sla_shelter_due_at)}</td>
                      <td>
                        {item.active_otp ? (
                          <HandoverStatusBadge status={item.active_otp.status} />
                        ) : (
                          "Pending"
                        )}
                      </td>
                      <td>
                        <Button
                          size="sm"
                          disabled={item.active_otp?.status === "LOCKED"}
                          onClick={() => openCountModal(item)}
                        >
                          Submit Count + OTP
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      {history.length > 0 && (
        <Card>
          <CardHeader title="Recent Handover History" />
          <CardBody>
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Handover</th>
                    <th>Item</th>
                    <th>Received Qty</th>
                    <th>Status</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((item) => (
                    <tr key={item.handover_id}>
                      <td className="cl-mono">{item.handover_id}</td>
                      <td>{item.item_type}</td>
                      <td>{item.shelter_received_qty ?? "—"}</td>
                      <td>
                        <HandoverStatusBadge status={item.status} />
                      </td>
                      <td>
                        <Link
                          to={`/handovers/${item.handover_id}`}
                          className="btn btn-secondary btn-sm"
                        >
                          View Timeline
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardBody>
        </Card>
      )}

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="Submit Blind Physical Count"
        description={
          selected
            ? `Handover ${selected.handover_id} — Enter the exact quantity physically counted and the 6-digit OTP from the donor.`
            : ""
        }
        footer={
          <div className="cl-actions-row">
            <Button variant="secondary" onClick={() => setSelected(null)}>
              Cancel
            </Button>
            <Button type="submit" form="shelter-count-form" loading={submitting}>
              Verify OTP &amp; Record Count
            </Button>
          </div>
        }
      >
        <form id="shelter-count-form" onSubmit={handleSubmitCount} className="cl-page">
          {formError && <Alert variant="danger">{formError}</Alert>}
          <Alert variant="info">
            Submitting this form records your count only — <strong>no inventory moves</strong>{" "}
            until the donor independently acknowledges.
          </Alert>
          <Input
            label="6-Digit Handover OTP"
            placeholder="e.g. 482910"
            maxLength={6}
            inputMode="numeric"
            value={otpCode}
            onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            required
          />
          <Input
            label="Physically Counted Quantity"
            type="number"
            min={0}
            step={1}
            placeholder="0"
            value={receivedQty}
            onChange={(e) => setReceivedQty(e.target.value)}
            hint="Enter 0 if nothing arrived."
            required
          />
          <Textarea
            label="Condition / Discrepancy Note (optional)"
            rows={3}
            maxLength={500}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. 2 blankets missing from sack #2"
          />
        </form>
      </Modal>
    </div>
  );
}
