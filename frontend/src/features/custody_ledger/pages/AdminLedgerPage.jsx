import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  Input,
  PageLoader,
  Select,
} from "../../../components";
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { HandoverStatusBadge } from "../components/HandoverStatusBadge";
import "../custodyLedger.css";

const EVENT_TYPES = [
  "LOT_REGISTERED",
  "STOCK_RESERVED",
  "RESERVATION_RELEASED",
  "STOCK_WITHDRAWN",
  "STOCK_DISPATCHED",
  "PARTIAL_DISPATCH_RELEASE",
  "OTP_LOCKED",
  "SHELTER_COUNT_SUBMITTED",
  "HANDOVER_CONFIRMED",
  "SHORTFALL_RECORDED",
  "DISPUTE_OPENED",
  "DISCREPANCY_RESOLVED",
  "URGENCY_CHANGED",
  "RECONCILIATION_MISMATCH",
];

export function AdminLedgerPage() {
  const [entries, setEntries] = useState([]);
  const [total, setTotal] = useState(0);
  const [eventType, setEventType] = useState("");
  const [lotId, setLotId] = useState("");
  const [handoverId, setHandoverId] = useState("");

  const [chainResult, setChainResult] = useState(null);
  const [reconciliation, setReconciliation] = useState(null);

  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [reconciling, setReconciling] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [ledgerRes, recRes] = await Promise.all([
        custodyLedgerApi.listLedger({
          event_type: eventType,
          lot_id: lotId.trim(),
          handover_id: handoverId.trim(),
          page_size: 50,
        }),
        custodyLedgerApi.getLatestReconciliation(),
      ]);
      setEntries(ledgerRes.items || []);
      setTotal(ledgerRes.total || 0);
      setReconciliation(recRes);
    } catch (err) {
      setError(getFriendlyApiError(err, "Unable to load Honest Ledger data."));
    } finally {
      setLoading(false);
    }
  }, [eventType, lotId, handoverId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleVerifyChain = async () => {
    setVerifying(true);
    setError("");
    try {
      const res = await custodyLedgerApi.verifyChain();
      setChainResult(res);
    } catch (err) {
      setError(getFriendlyApiError(err, "Hash chain verification failed."));
    } finally {
      setVerifying(false);
    }
  };

  const handleRunReconciliation = async () => {
    setReconciling(true);
    setError("");
    try {
      const res = await custodyLedgerApi.runReconciliation();
      setReconciliation(res);
      await loadData();
    } catch (err) {
      setError(getFriendlyApiError(err, "Reconciliation run failed."));
    } finally {
      setReconciling(false);
    }
  };

  if (loading) return <PageLoader label="Loading Honest Ledger..." />;

  const hasMismatch = reconciliation?.status === "MISMATCH_FOUND";

  return (
    <div className="cl-page">
      <div className="cl-page-header">
        <div>
          <h1 className="cl-page-title">Honest Ledger &amp; Integrity</h1>
          <p className="cl-page-subtitle">
            Append-only, SHA-256 hash-chained audit trail. Reconciliation detects tampering and
            never auto-repairs.
          </p>
        </div>
        <div className="cl-actions-row">
          <Button variant="secondary" loading={verifying} onClick={handleVerifyChain}>
            <ShieldCheck size={16} />
            Verify Hash Chain
          </Button>
          <Button loading={reconciling} onClick={handleRunReconciliation}>
            <RefreshCw size={16} />
            Run Reconciliation
          </Button>
        </div>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {chainResult && (
        <Alert
          variant={chainResult.valid ? "success" : "danger"}
          title={
            chainResult.valid
              ? "SHA-256 Hash Chain Verified"
              : `Integrity Alert: Chain broken at entry #${chainResult.broken_at_entry}`
          }
        >
          Checked <strong>{chainResult.entries_checked}</strong> entries (latest #
          {chainResult.latest_entry_number}).{" "}
          {!chainResult.valid &&
            `${chainResult.discrepancies?.length || 0} discrepancy item(s) detected.`}
        </Alert>
      )}

      {hasMismatch && (
        <Alert
          variant="danger"
          title={`Reconciliation Mismatch Detected (${reconciliation.discrepancies.length})`}
        >
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <ShieldAlert size={16} />
            <span>
              Report-only mode active: zero inventory lots or ledger entries were modified. Inspect
              discrepancies below.
            </span>
          </div>
        </Alert>
      )}

      <div className="cl-grid-3">
        <div className="cl-stat">
          <span className="cl-stat-label">Ledger Entries</span>
          <span className="cl-stat-value">{total}</span>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Reconciliation Status</span>
          <div style={{ marginTop: "0.25rem" }}>
            <HandoverStatusBadge status={reconciliation?.status || "NOT_RUN"} />
          </div>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Last Audit Run</span>
          <span className="text-sm font-medium">
            {formatDateTime(reconciliation?.checked_at)}
          </span>
        </div>
      </div>

      {reconciliation?.discrepancies?.length > 0 && (
        <Card>
          <CardHeader title="Reconciliation Discrepancy Report" />
          <CardBody>
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Check</th>
                    <th>Code</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {reconciliation.discrepancies.map((d, idx) => (
                    <tr key={`${d.code}-${idx}`}>
                      <td>{d.check}</td>
                      <td className="cl-mono">
                        <Badge variant="danger">{d.code}</Badge>
                      </td>
                      <td>{d.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardBody>
        </Card>
      )}

      <Card>
        <CardBody>
          <div className="cl-filter-bar">
            <Select
              label="Event Type"
              value={eventType}
              onChange={(e) => setEventType(e.target.value)}
            >
              <option value="">All events</option>
              {EVENT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </Select>
            <Input
              label="Lot ID"
              placeholder="lot_..."
              value={lotId}
              onChange={(e) => setLotId(e.target.value)}
            />
            <Input
              label="Handover ID"
              placeholder="hnd_..."
              value={handoverId}
              onChange={(e) => setHandoverId(e.target.value)}
            />
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Append-Only Ledger Entries" />
        <CardBody>
          <div className="cl-table-wrap">
            <table className="cl-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Event</th>
                  <th>Actor</th>
                  <th>Qty Deltas</th>
                  <th>Entry Hash</th>
                  <th>Occurred (UTC)</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr key={entry.entry_id}>
                    <td>
                      <Badge variant="sage" dot={false}>
                        #{entry.entry_number}
                      </Badge>
                    </td>
                    <td>
                      <strong>{entry.event_type}</strong>
                    </td>
                    <td>{entry.actor_role}</td>
                    <td className="cl-mono">
                      {Object.keys(entry.qty_deltas || {}).length === 0
                        ? "—"
                        : Object.entries(entry.qty_deltas)
                            .map(([k, v]) => `${k}: ${v > 0 ? `+${v}` : v}`)
                            .join(", ")}
                    </td>
                    <td className="cl-mono" title={entry.entry_hash}>
                      {String(entry.entry_hash).slice(0, 16)}…
                    </td>
                    <td className="cl-mono">{entry.occurred_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
