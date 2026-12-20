import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2 } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  Input,
  PageLoader,
  Select,
  Textarea,
} from "../../../components";
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { useAuth } from "../../identity/AuthContext";
import { HandoverStatusBadge } from "../components/HandoverStatusBadge";
import { HandoverTimeline } from "../components/HandoverTimeline";
import "../custodyLedger.css";

const MIN_EVIDENCE = 20;

export function AdminInvestigationDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [inv, setInv] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [foundQty, setFoundQty] = useState("0");
  const [returnedQty, setReturnedQty] = useState("0");
  const [lostQty, setLostQty] = useState("0");
  const [overReceiptNote, setOverReceiptNote] = useState("");
  const [evidenceNote, setEvidenceNote] = useState("");

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await custodyLedgerApi.getInvestigation(id);
      setInv(data);
    } catch (err) {
      setError(getFriendlyApiError(err, "Unable to load investigation details."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleClaim = async () => {
    setSubmitting(true);
    setError("");
    setSuccessMsg("");
    try {
      await custodyLedgerApi.claimInvestigation(id);
      setSuccessMsg("Investigation claimed. You may now submit the split resolution.");
      await loadDetail();
    } catch (err) {
      setError(getFriendlyApiError(err, "Could not claim investigation."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <PageLoader label="Loading investigation case..." />;

  if (!inv) {
    return (
      <div className="cl-page">
        <Alert variant="danger">{error || "Investigation not found."}</Alert>
      </div>
    );
  }

  const expectedSum = Number(inv.qty_under_investigation || 0);
  const nFound = Math.max(0, Number.parseInt(foundQty || "0", 10) || 0);
  const nReturned = Math.max(0, Number.parseInt(returnedQty || "0", 10) || 0);
  const nLost = Math.max(0, Number.parseInt(lostQty || "0", 10) || 0);
  const actualSum = nFound + nReturned + nLost;
  const sumValid = actualSum === expectedSum;

  const trimmedEvidence = evidenceNote.trim();
  const evidenceValid = trimmedEvidence.length >= MIN_EVIDENCE;

  const isClaimedByMe =
    inv.status === "UNDER_REVIEW" && inv.assigned_admin_id === user?.user_id;

  const handleResolve = async (e) => {
    e.preventDefault();
    if (!sumValid || !evidenceValid) return;

    setSubmitting(true);
    setError("");
    setSuccessMsg("");
    try {
      const payload = {
        found_at_shelter_qty: nFound,
        returned_to_donor_qty: nReturned,
        confirmed_lost_qty: nLost,
        evidence_note: trimmedEvidence,
      };
      if (inv.reason === "OVER_RECEIPT" && overReceiptNote) {
        payload.over_receipt_note = overReceiptNote;
      }
      const res = await custodyLedgerApi.resolveInvestigation(id, payload);
      setSuccessMsg(
        `Resolved cleanly. Ledger entries appended: ${res.ledger_entry_numbers
          .map((n) => `#${n}`)
          .join(", ")}.`
      );
      await loadDetail();
    } catch (err) {
      setError(getFriendlyApiError(err, "Failed to resolve investigation."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="cl-page">
      <div className="cl-page-header">
        <div>
          <Link to="/admin/investigations" className="text-sm text-muted">
            <ArrowLeft size={14} /> Back to queue
          </Link>
          <h1 className="cl-page-title">Investigation Review</h1>
          <p className="cl-page-subtitle cl-mono">{inv.investigation_id}</p>
        </div>
        <div className="cl-actions-row">
          <HandoverStatusBadge status={inv.status} />
          {inv.status === "OPEN" && (
            <Button loading={submitting} onClick={handleClaim}>
              Claim Case
            </Button>
          )}
        </div>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {successMsg && <Alert variant="success">{successMsg}</Alert>}

      <div className="cl-grid-2">
        <Card>
          <CardHeader title="Side-by-Side Counts" />
          <CardBody>
            <div className="cl-kv">
              <span className="cl-kv-label">Reason</span>
              <span className="cl-kv-value">{inv.reason}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Source Inventory State</span>
              <span className="cl-kv-value">{inv.source_inventory_state}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Donor Dispatched Qty</span>
              <span className="cl-kv-value">{inv.dispatched_qty}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Shelter Counted Qty</span>
              <span className="cl-kv-value">{inv.shelter_received_qty}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Qty Requiring Reconciliation</span>
              <span className="cl-kv-value">{expectedSum}</span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Assigned Admin</span>
              <span className="cl-kv-value cl-mono">
                {inv.assigned_admin_id || "Unassigned"}
              </span>
            </div>
            <div className="cl-kv">
              <span className="cl-kv-label">Linked Handover</span>
              <span className="cl-kv-value cl-mono">
                <Link to={`/handovers/${inv.handover_id}`}>{inv.handover_id}</Link>
              </span>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Split Resolution"
            description="Every unit must be accounted for with ≥20-character documentary evidence."
          />
          <CardBody>
            {inv.status === "RESOLVED" && inv.resolution ? (
              <div className="cl-page">
                <Alert variant="success" title="Case Resolved">
                  Resolved at {formatDateTime(inv.resolution.resolved_at)}
                </Alert>
                <div className="cl-kv">
                  <span className="cl-kv-label">Found at Shelter (&rarr; Delivered)</span>
                  <span className="cl-kv-value">{inv.resolution.found_at_shelter_qty}</span>
                </div>
                <div className="cl-kv">
                  <span className="cl-kv-label">Returned to Donor (&rarr; Available)</span>
                  <span className="cl-kv-value">{inv.resolution.returned_to_donor_qty}</span>
                </div>
                <div className="cl-kv">
                  <span className="cl-kv-label">Confirmed Lost (&rarr; Lost)</span>
                  <span className="cl-kv-value">{inv.resolution.confirmed_lost_qty}</span>
                </div>
                {inv.resolution.over_receipt_note && (
                  <div className="cl-kv">
                    <span className="cl-kv-label">Over-Receipt Finding</span>
                    <span className="cl-kv-value">{inv.resolution.over_receipt_note}</span>
                  </div>
                )}
                <p className="text-sm">
                  <strong>Evidence:</strong> {inv.resolution.evidence_note}
                </p>
              </div>
            ) : isClaimedByMe ? (
              <form onSubmit={handleResolve} className="cl-page">
                <div className="cl-grid-3">
                  <Input
                    label="Found at Shelter"
                    type="number"
                    min={0}
                    step={1}
                    value={foundQty}
                    onChange={(e) => setFoundQty(e.target.value)}
                  />
                  <Input
                    label="Returned to Donor"
                    type="number"
                    min={0}
                    step={1}
                    value={returnedQty}
                    onChange={(e) => setReturnedQty(e.target.value)}
                  />
                  <Input
                    label="Confirmed Lost"
                    type="number"
                    min={0}
                    step={1}
                    value={lostQty}
                    onChange={(e) => setLostQty(e.target.value)}
                  />
                </div>

                <div
                  className={`cl-split-summary ${sumValid ? "cl-split-ok" : "cl-split-bad"}`}
                >
                  <span>
                    Split Sum: <strong>{actualSum}</strong> / {expectedSum}
                  </span>
                  <span>{sumValid ? "Balanced" : "Must equal required quantity"}</span>
                </div>

                {inv.reason === "OVER_RECEIPT" && (
                  <Select
                    label="Over-Receipt Classification"
                    value={overReceiptNote}
                    onChange={(e) => setOverReceiptNote(e.target.value)}
                  >
                    <option value="">Select finding...</option>
                    <option value="COUNTING_ERROR">COUNTING_ERROR</option>
                    <option value="EXTRA_UNLOGGED_UNITS">EXTRA_UNLOGGED_UNITS</option>
                    <option value="WRONG_LOT_MIXUP">WRONG_LOT_MIXUP</option>
                  </Select>
                )}

                <Textarea
                  label="Evidence Note (required)"
                  rows={4}
                  value={evidenceNote}
                  onChange={(e) => setEvidenceNote(e.target.value)}
                  placeholder="Describe verification photos, phone confirmation, or storeroom log..."
                  hint={`${trimmedEvidence.length} / ${MIN_EVIDENCE} minimum characters`}
                  required
                />

                {inv.source_inventory_state === "IN_TRANSIT" && nLost > 0 && (
                  <Alert variant="warning">
                    Because source state is <strong>IN_TRANSIT</strong>, marking {nLost} unit(s)
                    lost will emit two chained ledger entries:{" "}
                    <code>IN_TRANSIT &rarr; UNACCOUNTED</code> then{" "}
                    <code>UNACCOUNTED &rarr; LOST</code>.
                  </Alert>
                )}

                <Button
                  type="submit"
                  loading={submitting}
                  disabled={!sumValid || !evidenceValid}
                >
                  <CheckCircle2 size={16} />
                  Submit Resolution
                </Button>
              </form>
            ) : (
              <p className="text-sm text-muted">
                {inv.status === "OPEN"
                  ? "Claim this investigation first to unlock the resolution form."
                  : "This investigation is currently claimed by another administrator."}
              </p>
            )}
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Linked Ledger Timeline" />
        <CardBody>
          <HandoverTimeline entries={inv.timeline || []} />
        </CardBody>
      </Card>
    </div>
  );
}
