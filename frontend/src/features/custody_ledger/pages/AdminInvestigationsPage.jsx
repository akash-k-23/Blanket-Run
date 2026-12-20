import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { SearchCheck } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  PageLoader,
  Select,
} from "../../../components";
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { HandoverStatusBadge } from "../components/HandoverStatusBadge";
import "../custodyLedger.css";

export function AdminInvestigationsPage() {
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [reasonFilter, setReasonFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await custodyLedgerApi.listInvestigations({
        status: statusFilter,
        reason: reasonFilter,
        page_size: 50,
      });
      setItems(res.items || []);
    } catch (err) {
      setError(getFriendlyApiError(err, "Unable to load investigations queue."));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, reasonFilter]);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const handleClaim = async (invId) => {
    setError("");
    setActionMsg("");
    try {
      await custodyLedgerApi.claimInvestigation(invId);
      setActionMsg(`Investigation ${invId} claimed and moved to UNDER_REVIEW.`);
      await loadQueue();
    } catch (err) {
      setError(getFriendlyApiError(err, "Failed to claim investigation."));
    }
  };

  if (loading) return <PageLoader label="Loading investigations queue..." />;

  return (
    <div className="cl-page">
      <div className="cl-page-header">
        <div>
          <h1 className="cl-page-title">Discrepancy Investigations</h1>
          <p className="cl-page-subtitle">
            Claim open shortfalls, zero-receipts, disputes, and over-receipts to resolve with
            mandatory &ge;20-character evidence.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadQueue}>
          Refresh
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {actionMsg && <Alert variant="success">{actionMsg}</Alert>}

      <Card>
        <CardBody>
          <div className="cl-filter-bar">
            <Select
              label="Status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All statuses</option>
              <option value="OPEN">OPEN</option>
              <option value="UNDER_REVIEW">UNDER_REVIEW</option>
              <option value="RESOLVED">RESOLVED</option>
            </Select>
            <Select
              label="Reason"
              value={reasonFilter}
              onChange={(e) => setReasonFilter(e.target.value)}
            >
              <option value="">All reasons</option>
              <option value="SHORTFALL">SHORTFALL</option>
              <option value="ZERO_RECEIVED">ZERO_RECEIVED</option>
              <option value="OVER_RECEIPT">OVER_RECEIPT</option>
              <option value="DONOR_DISPUTED">DONOR_DISPUTED</option>
              <option value="DISPUTED_ZERO_RECEIVED">DISPUTED_ZERO_RECEIVED</option>
            </Select>
          </div>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title={`Investigation Cases (${items.length})`} />
        <CardBody>
          {items.length === 0 ? (
            <EmptyState
              icon={SearchCheck}
              title="No matching investigations"
              description="All handovers matching your filter are reconciled cleanly."
            />
          ) : (
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Investigation</th>
                    <th>Reason</th>
                    <th>Source State</th>
                    <th>Dispatched / Recv</th>
                    <th>Status</th>
                    <th>Opened</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((inv) => (
                    <tr key={inv.investigation_id}>
                      <td className="cl-mono">{inv.investigation_id}</td>
                      <td>{inv.reason}</td>
                      <td>{inv.source_inventory_state}</td>
                      <td>
                        {inv.dispatched_qty} / {inv.shelter_received_qty}
                      </td>
                      <td>
                        <HandoverStatusBadge status={inv.status} />
                      </td>
                      <td>{formatDateTime(inv.created_at)}</td>
                      <td>
                        <div className="cl-actions-row">
                          {inv.status === "OPEN" && (
                            <Button
                              size="sm"
                              onClick={() => handleClaim(inv.investigation_id)}
                            >
                              Claim
                            </Button>
                          )}
                          <Link
                            to={`/admin/investigations/${inv.investigation_id}`}
                            className="btn btn-secondary btn-sm"
                          >
                            Review
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
