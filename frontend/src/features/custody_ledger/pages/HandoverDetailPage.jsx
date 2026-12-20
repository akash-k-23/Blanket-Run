import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { KeyRound, ShieldCheck, ShieldX, Truck } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  PageLoader,
  Textarea,
} from "../../../components";
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { useAuth } from "../../identity/AuthContext";
import { HandoverStatusBadge } from "../components/HandoverStatusBadge";
import { HandoverTimeline } from "../components/HandoverTimeline";
import { OneTimeOtpModal } from "../components/OneTimeOtpModal";
import "../custodyLedger.css";

export function HandoverDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [handover, setHandover] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [otpData, setOtpData] = useState(null);
  const [otpModalOpen, setOtpModalOpen] = useState(false);

  const [ackNote, setAckNote] = useState("");

  const loadHandover = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await custodyLedgerApi.getHandover(id);
      setHandover(data);
    } catch (err) {
      setError(getFriendlyApiError(err, "Unable to load handover details."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadHandover();
  }, [loadHandover]);

  const handleGenerateOtp = async () => {
    setSubmitting(true);
    setError("");
    setActionMsg("");
    try {
      const res = await custodyLedgerApi.generateOtp(id);
      setOtpData(res);
      setOtpModalOpen(true);
      await loadHandover();
    } catch (err) {
      setError(getFriendlyApiError(err, "Could not generate OTP."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCloseOtpModal = () => {
    setOtpModalOpen(false);
    setOtpData(null); // Clear plaintext OTP from memory immediately on close
  };

  const handleAcknowledge = async (decision) => {
    if (decision === "DISPUTE" && ackNote.trim().length < 5) {
      setError("Please add a brief note explaining why you are disputing this handover.");
      return;
    }
    setSubmitting(true);
    setError("");
    setActionMsg("");
    try {
      const res = await custodyLedgerApi.acknowledgeHandover(id, {
        decision,
        note: ackNote.trim() || undefined,
      });
      setActionMsg(
        decision === "AGREE"
          ? `Handover acknowledged (${res.status}). Delivered: ${res.confirmed_delivered_qty}, Unaccounted: ${res.unaccounted_qty}.`
          : `Handover disputed (${res.dispute_reason}). Investigation ${res.investigation_id} opened; stock remains frozen in In transit.`
      );
      setAckNote("");
      await loadHandover();
    } catch (err) {
      setError(getFriendlyApiError(err, "Could not submit donor acknowledgement."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <PageLoader label="Loading handover custody record..." />;

  if (!handover) {
    return (
      <div className="cl-page">
        <Alert variant="danger" title="Handover unavailable">
          {error || "Handover record could not be found."}
        </Alert>
      </div>
    );
  }

  const isDonor = user?.role === "DONOR";
  const isAdmin = user?.role === "ADMIN";
  const isOverReceipt = handover.dispute_reason === "OVER_RECEIPT";
  const isLockedOtp = handover.active_otp?.status === "LOCKED";
  const canGenerateOtp = isDonor && handover.status === "IN_TRANSIT" && !isLockedOtp;
  const canAcknowledge =
    isDonor && handover.status === "AWAITING_DONOR_ACK" && !isOverReceipt;

  return (
    <div className="cl-page">
      <div className="cl-page-header">
        <div>
          <h1 className="cl-page-title">Handover Custody Detail</h1>
          <p className="cl-page-subtitle cl-mono">{handover.handover_id}</p>
        </div>
        <div className="cl-actions-row">
          <HandoverStatusBadge status={handover.status} />
          {handover.investigation_id && isAdmin && (
            <Link
              to={`/admin/investigations/${handover.investigation_id}`}
              className="btn btn-secondary btn-sm"
            >
              Open Investigation
            </Link>
          )}
        </div>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {actionMsg && <Alert variant="success">{actionMsg}</Alert>}

      {isOverReceipt && (
        <Alert variant="danger" title="Over-receipt auto-disputed">
          Shelter reported <strong>{handover.shelter_received_qty}</strong> items vs{" "}
          <strong>{handover.dispatched_qty}</strong> dispatched. Donor <strong>Agree</strong> is
          blocked; an administrator must investigate and reconcile without inflating lot totals.
        </Alert>
      )}

      {isLockedOtp && (
        <Alert variant="danger" title="OTP Locked (5 failed attempts)">
          OTP generation is paused until an administrator unlocks this handover from the SLA &amp;
          Locks console.
        </Alert>
      )}

      <div className="cl-grid-4">
        <div className="cl-stat">
          <span className="cl-stat-label">Reserved Snapshot</span>
          <span className="cl-stat-value">{handover.reserved_qty_snapshot}</span>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Dispatched</span>
          <span className="cl-stat-value">{handover.dispatched_qty}</span>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Shelter Count</span>
          <span className="cl-stat-value">
            {handover.shelter_received_qty ?? "—"}
          </span>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Confirmed Delivered</span>
          <span className="cl-stat-value">{handover.confirmed_delivered_qty}</span>
        </div>
      </div>

      <div className="cl-grid-2">
        <Card>
          <CardHeader
            title="Custody Metadata"
            description="Two-party verification protects every unit from ghost deliveries."
          />
          <CardBody>
            <div className="cl-kv">
              <span className="cl-kv-label">Item Type</span>
              <span className="cl-kv-value">{handover.item_type}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Lot ID</span>
              <span className="cl-kv-value cl-mono">{handover.lot_id}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Reservation ID</span>
              <span className="cl-kv-value cl-mono">{handover.reservation_id}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Released to Available</span>
              <span className="cl-kv-value">{handover.released_to_available_qty}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Unaccounted Qty</span>
              <span className="cl-kv-value">{handover.unaccounted_qty}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Dispatched At</span>
              <span className="cl-kv-value">{formatDateTime(handover.dispatched_at)}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Shelter SLA Due</span>
              <span className="cl-kv-value">{formatDateTime(handover.sla_shelter_due_at)}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">OTP Status</span>
              <span className="cl-kv-value">
                {handover.active_otp ? (
                  <HandoverStatusBadge status={handover.active_otp.status} />
                ) : (
                  "Not generated"
                )}
              </span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">OTP Regenerations Used</span>
              <span className="cl-kv-value">{handover.otp_regeneration_count} / 5</span>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Actions"
            description={
              isDonor
                ? "Generate a single-use OTP or independently acknowledge the shelter count."
                : "View current handover progress."
            }
          />
          <CardBody>
            {canGenerateOtp && (
              <div className="cl-page">
                <Alert variant="info" title="Step 1: Issue One-Time OTP">
                  <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                    <Truck size={16} />
                    <span>
                      Generate a 6-digit CSPRNG OTP valid for 15 minutes and share it directly
                      with the shelter. Plaintext is shown only once.
                    </span>
                  </div>
                </Alert>
                <Button loading={submitting} onClick={handleGenerateOtp}>
                  <KeyRound size={16} />
                  {handover.active_otp ? "Regenerate 6-Digit OTP" : "Generate 6-Digit OTP"}
                </Button>
              </div>
            )}

            {canAcknowledge && (
              <div className="cl-page">
                <Alert variant="warning" title="Independent Donor Acknowledgement Required">
                  Shelter submitted a blind count of{" "}
                  <strong>{handover.shelter_received_qty}</strong> (vs{" "}
                  <strong>{handover.dispatched_qty}</strong> dispatched).{" "}
                  {handover.shelter_count_note && (
                    <span>Note: &ldquo;{handover.shelter_count_note}&rdquo;</span>
                  )}
                </Alert>
                <Textarea
                  label="Acknowledgement / Dispute Note"
                  placeholder="Optional for Agree; recommended for Dispute (explain discrepancy)."
                  rows={3}
                  value={ackNote}
                  onChange={(e) => setAckNote(e.target.value)}
                />
                <div className="cl-actions-row">
                  <Button
                    variant="primary"
                    loading={submitting}
                    onClick={() => handleAcknowledge("AGREE")}
                  >
                    <ShieldCheck size={16} />
                    Agree with Count
                  </Button>
                  <Button
                    variant="danger"
                    loading={submitting}
                    onClick={() => handleAcknowledge("DISPUTE")}
                  >
                    <ShieldX size={16} />
                    Dispute Count
                  </Button>
                </div>
              </div>
            )}

            {!canGenerateOtp && !canAcknowledge && (
              <p className="text-sm text-muted">
                No pending action for your role on this handover right now. Review the immutable
                ledger timeline below for full provenance.
              </p>
            )}
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Immutable Ledger Timeline"
          description="Cryptographically hash-chained audit events linked to this handover."
        />
        <CardBody>
          <HandoverTimeline entries={handover.timeline || []} />
        </CardBody>
      </Card>

      <OneTimeOtpModal
        open={otpModalOpen}
        otpData={otpData}
        onClose={handleCloseOtpModal}
      />
    </div>
  );
}
