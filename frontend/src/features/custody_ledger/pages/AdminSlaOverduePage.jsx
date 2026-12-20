import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ClockAlert, LockOpen } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  PageLoader,
} from "../../../components";
import { custodyLedgerApi } from "../../../api/custodyLedgerApi";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { HandoverStatusBadge } from "../components/HandoverStatusBadge";
import "../custodyLedger.css";

export function AdminSlaOverduePage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await custodyLedgerApi.getSlaOverdue();
      setData(res);
    } catch (err) {
      setError(getFriendlyApiError(err, "Unable to load SLA overdue monitor."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleUnlockOtp = async (handoverId) => {
    setError("");
    setActionMsg("");
    try {
      await custodyLedgerApi.unlockOtp(handoverId, {
        reason: "Admin verified off-band and unlocked OTP.",
      });
      setActionMsg(
        `Unlocked OTP for handover ${handoverId}. The donor can now generate a fresh code.`
      );
      await loadData();
    } catch (err) {
      setError(getFriendlyApiError(err, "Failed to unlock OTP."));
    }
  };

  if (loading) return <PageLoader label="Loading 24h SLA overdue & locked OTPs..." />;

  const shelterOverdue = data?.shelter_count_overdue || [];
  const donorOverdue = data?.donor_ack_overdue || [];
  const lockedOtps = data?.locked_otps || [];

  return (
    <div className="cl-page">
      <div className="cl-page-header">
        <div>
          <h1 className="cl-page-title">24-Hour SLA Overdue &amp; Locked OTPs</h1>
          <p className="cl-page-subtitle">
            Overdue handovers are flagged for follow-up only and are{" "}
            <strong>never auto-confirmed</strong>.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadData}>
          Refresh
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {actionMsg && <Alert variant="success">{actionMsg}</Alert>}

      <div className="cl-grid-3">
        <div className="cl-stat">
          <span className="cl-stat-label">Shelter Count &gt; 24h</span>
          <span className="cl-stat-value cl-stat-value-warning">
            {shelterOverdue.length}
          </span>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Donor Ack &gt; 24h</span>
          <span className="cl-stat-value cl-stat-value-warning">
            {donorOverdue.length}
          </span>
        </div>
        <div className="cl-stat">
          <span className="cl-stat-label">Locked OTPs</span>
          <span className="cl-stat-value cl-stat-value-danger">
            {lockedOtps.length}
          </span>
        </div>
      </div>

      <Card>
        <CardHeader title={`Locked OTPs Requiring Admin Unlock (${lockedOtps.length})`} />
        <CardBody>
          {lockedOtps.length === 0 ? (
            <EmptyState
              icon={LockOpen}
              title="No locked OTPs"
              description="All active handovers are within normal OTP verification attempts."
            />
          ) : (
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Handover</th>
                    <th>OTP ID</th>
                    <th>Failed Attempts</th>
                    <th>Locked At</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {lockedOtps.map((otp) => (
                    <tr key={otp.otp_id}>
                      <td className="cl-mono">
                        <Link to={`/handovers/${otp.handover_id}`}>
                          {otp.handover_id}
                        </Link>
                      </td>
                      <td className="cl-mono">{otp.otp_id}</td>
                      <td>
                        {otp.failed_attempts} / {otp.max_attempts}
                      </td>
                      <td>{formatDateTime(otp.locked_at)}</td>
                      <td>
                        <Button
                          size="sm"
                          onClick={() => handleUnlockOtp(otp.handover_id)}
                        >
                          <LockOpen size={15} />
                          Unlock OTP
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

      <Card>
        <CardHeader title={`Overdue Shelter Counts (${shelterOverdue.length})`} />
        <CardBody>
          {shelterOverdue.length === 0 ? (
            <EmptyState
              icon={ClockAlert}
              title="No overdue shelter counts"
              description="All dispatched handovers are within the 24-hour verification window."
            />
          ) : (
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Handover</th>
                    <th>Dispatched Qty</th>
                    <th>SLA Due</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {shelterOverdue.map((h) => (
                    <tr key={h.handover_id}>
                      <td className="cl-mono">
                        <Link to={`/handovers/${h.handover_id}`}>{h.handover_id}</Link>
                      </td>
                      <td>{h.dispatched_qty}</td>
                      <td>{formatDateTime(h.sla_shelter_due_at)}</td>
                      <td>
                        <HandoverStatusBadge status={h.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader title={`Overdue Donor Acknowledgements (${donorOverdue.length})`} />
        <CardBody>
          {donorOverdue.length === 0 ? (
            <EmptyState
              icon={ClockAlert}
              title="No overdue donor acknowledgements"
              description="All counted handovers awaiting acknowledgement are within 24 hours."
            />
          ) : (
            <div className="cl-table-wrap">
              <table className="cl-table">
                <thead>
                  <tr>
                    <th>Handover</th>
                    <th>Dispatched / Recv</th>
                    <th>SLA Due</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {donorOverdue.map((h) => (
                    <tr key={h.handover_id}>
                      <td className="cl-mono">
                        <Link to={`/handovers/${h.handover_id}`}>{h.handover_id}</Link>
                      </td>
                      <td>
                        {h.dispatched_qty} / {h.shelter_received_qty ?? "—"}
                      </td>
                      <td>{formatDateTime(h.sla_donor_due_at)}</td>
                      <td>
                        <HandoverStatusBadge status={h.status} />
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
