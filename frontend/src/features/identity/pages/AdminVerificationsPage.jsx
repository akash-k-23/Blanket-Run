import { useCallback, useEffect, useState } from "react";
import {
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Eye,
  HeartHandshake,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { identityApi } from "../../../api/identityApi";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  Modal,
  PageLoader,
  Textarea,
} from "../../../components";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import {
  MIN_REJECTION_REASON_LENGTH,
  validateRejectionReason,
} from "../../../utils/validation";

export function AdminVerificationsPage() {
  const [queue, setQueue] = useState({ shelters: [], donors: [], total_pending: 0 });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [errorMeta, setErrorMeta] = useState(null);
  const [activeTab, setActiveTab] = useState("shelters");

  const [selectedRecord, setSelectedRecord] = useState(null); // { type: 'shelter' | 'donor', data }
  const [rejectMode, setRejectMode] = useState(false);
  const [rejectionReason, setRejectionReason] = useState("");
  const [reasonError, setReasonError] = useState(null);
  const [decisionLoading, setDecisionLoading] = useState(false);
  const [decisionError, setDecisionError] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    setErrorMeta(null);
    try {
      const data = await identityApi.getPendingVerifications();
      setQueue({
        shelters: data?.shelters || [],
        donors: data?.donors || [],
        total_pending: data?.total_pending ?? 0,
      });
    } catch (err) {
      setErrorMeta(err);
      setLoadError(
        getFriendlyApiError(err, "Unable to fetch the pending verification queue.")
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const openReview = (type, data, startInReject = false) => {
    setSelectedRecord({ type, data });
    setRejectMode(startInReject);
    setRejectionReason("");
    setReasonError(null);
    setDecisionError(null);
  };

  const closeReview = () => {
    if (decisionLoading) return;
    setSelectedRecord(null);
    setRejectMode(false);
    setRejectionReason("");
    setReasonError(null);
    setDecisionError(null);
  };

  const submitDecision = async (decision) => {
    if (!selectedRecord) return;
    setDecisionError(null);
    setReasonError(null);

    const payload = { decision };
    if (decision === "REJECT") {
      const errMsg = validateRejectionReason(rejectionReason);
      if (errMsg) {
        setReasonError(errMsg);
        return;
      }
      payload.rejection_reason = rejectionReason.trim();
    }

    setDecisionLoading(true);
    try {
      const isShelter = selectedRecord.type === "shelter";
      const id = isShelter
        ? selectedRecord.data.shelter_id
        : selectedRecord.data.donor_id;
      const orgLabel = isShelter
        ? selectedRecord.data.organization_name
        : selectedRecord.data.display_name;

      const result = isShelter
        ? await identityApi.decideShelterVerification(id, payload)
        : await identityApi.decideDonorVerification(id, payload);

      setFeedback({
        variant: decision === "APPROVE" ? "success" : "info",
        title: decision === "APPROVE" ? "Organization approved" : "Application rejected",
        message: `${orgLabel} (${id}) is now ${result.verification_status}.`,
      });
      setSelectedRecord(null);
      setRejectMode(false);
      setRejectionReason("");
      await loadQueue();
    } catch (err) {
      setDecisionError(getFriendlyApiError(err, "Could not record verification decision."));
      if (err?.code === "ALREADY_DECIDED") {
        await loadQueue();
      }
    } finally {
      setDecisionLoading(false);
    }
  };

  if (loading && queue.total_pending === 0 && !loadError) {
    return <PageLoader label="Loading verification queue..." />;
  }

  const shelters = queue.shelters;
  const donors = queue.donors;

  return (
    <div className="profile-stack">
      <div className="page-header">
        <div>
          <h1>Verification Dashboard</h1>
          <p className="page-header-subtitle">
            Review pending shelter and donor applications. Approving enables full platform
            participation; rejecting requires a written reason.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadQueue} loading={loading}>
          <RefreshCw size={15} aria-hidden="true" />
          Refresh queue
        </Button>
      </div>

      {feedback && (
        <Alert variant={feedback.variant} title={feedback.title}>
          {feedback.message}
        </Alert>
      )}

      {loadError && (
        <Alert
          variant={errorMeta?.isDatabaseNotConfigured ? "warning" : "danger"}
          title={
            errorMeta?.isDatabaseNotConfigured
              ? "Database integration pending"
              : "Could not load verification queue"
          }
          action={
            <Button variant="secondary" size="sm" onClick={loadQueue}>
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      )}

      <div className="stats-grid">
        <div className="stat-card">
          <div>
            <div className="stat-label">Total Pending</div>
            <div className="stat-value">{queue.total_pending}</div>
          </div>
          <span className="stat-icon" aria-hidden="true">
            <ClipboardCheck size={20} />
          </span>
        </div>
        <div className="stat-card">
          <div>
            <div className="stat-label">Pending Shelters</div>
            <div className="stat-value">{shelters.length}</div>
          </div>
          <span className="stat-icon" aria-hidden="true">
            <Building2 size={20} />
          </span>
        </div>
        <div className="stat-card">
          <div>
            <div className="stat-label">Pending Donors</div>
            <div className="stat-value">{donors.length}</div>
          </div>
          <span className="stat-icon" aria-hidden="true">
            <HeartHandshake size={20} />
          </span>
        </div>
      </div>

      <Card>
        <CardHeader
          title={
            activeTab === "shelters"
              ? "Pending Shelter Queue"
              : "Pending Donor Queue"
          }
          description={
            activeTab === "shelters"
              ? "Uses PATCH /api/v1/admin/verifications/{shelter_id} to record decisions."
              : "Uses POST /api/v1/admin/donors/{donor_id}/verify to record decisions."
          }
          action={
            <div className="tab-bar" role="tablist" aria-label="Verification queues">
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "shelters"}
                className={`tab-btn${activeTab === "shelters" ? " active" : ""}`}
                onClick={() => setActiveTab("shelters")}
              >
                Shelters ({shelters.length})
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeTab === "donors"}
                className={`tab-btn${activeTab === "donors" ? " active" : ""}`}
                onClick={() => setActiveTab("donors")}
              >
                Donors ({donors.length})
              </button>
            </div>
          }
        />

        {activeTab === "shelters" ? (
          shelters.length === 0 ? (
            <EmptyState
              icon={Building2}
              title="No pending shelter requests"
              description="All submitted shelter verification requests have been reviewed."
            />
          ) : (
            <div className="table-scroll">
              <table className="table">
                <thead>
                  <tr>
                    <th>Organization</th>
                    <th>Registration No.</th>
                    <th>Location</th>
                    <th>Contact</th>
                    <th>Status</th>
                    <th>Submitted</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {shelters.map((shelter) => (
                    <tr key={shelter.shelter_id}>
                      <td>
                        <div className="font-semibold" style={{ color: "var(--color-forest)" }}>
                          {shelter.organization_name}
                        </div>
                        <div className="text-xs text-subtle mono">{shelter.shelter_id}</div>
                      </td>
                      <td className="mono">{shelter.registration_number}</td>
                      <td>
                        <div>
                          {shelter.city}, {shelter.state}
                        </div>
                        <div className="text-xs text-subtle">
                          {shelter.latitude}, {shelter.longitude}
                        </div>
                      </td>
                      <td>
                        <div>{shelter.contact_name}</div>
                        <div className="text-xs text-muted">{shelter.contact_phone}</div>
                      </td>
                      <td>
                        <Badge status={shelter.verification_status} />
                      </td>
                      <td className="text-xs text-muted">
                        {formatDateTime(shelter.created_at)}
                      </td>
                      <td>
                        <div className="action-row">
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => openReview("shelter", shelter, false)}
                          >
                            <Eye size={14} aria-hidden="true" />
                            Review
                          </Button>
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={() => openReview("shelter", shelter, true)}
                          >
                            <XCircle size={14} aria-hidden="true" />
                            Reject
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : donors.length === 0 ? (
          <EmptyState
            icon={HeartHandshake}
            title="No pending donor requests"
            description="All submitted donor verification requests have been reviewed."
          />
        ) : (
          <div className="table-scroll">
            <table className="table">
              <thead>
                <tr>
                  <th>Display Name</th>
                  <th>Type</th>
                  <th>City</th>
                  <th>Contact</th>
                  <th>Status</th>
                  <th>Submitted</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {donors.map((donor) => (
                  <tr key={donor.donor_id}>
                    <td>
                      <div className="font-semibold" style={{ color: "var(--color-forest)" }}>
                        {donor.display_name}
                      </div>
                      <div className="text-xs text-subtle mono">{donor.donor_id}</div>
                    </td>
                    <td>
                      <Badge variant="sage" dot={false}>
                        {donor.donor_type}
                      </Badge>
                    </td>
                    <td>{donor.city}</td>
                    <td className="text-xs text-muted">{donor.contact_phone}</td>
                    <td>
                      <Badge status={donor.verification_status} />
                    </td>
                    <td className="text-xs text-muted">
                      {formatDateTime(donor.created_at)}
                    </td>
                    <td>
                      <div className="action-row">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => openReview("donor", donor, false)}
                        >
                          <Eye size={14} aria-hidden="true" />
                          Review
                        </Button>
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => openReview("donor", donor, true)}
                        >
                          <XCircle size={14} aria-hidden="true" />
                          Reject
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={Boolean(selectedRecord)}
        onClose={closeReview}
        title={
          selectedRecord?.type === "shelter"
            ? selectedRecord.data.organization_name
            : selectedRecord?.data.display_name || "Review application"
        }
        description={
          selectedRecord?.type === "shelter"
            ? `Shelter ID: ${selectedRecord.data.shelter_id}`
            : `Donor ID: ${selectedRecord?.data.donor_id || ""}`
        }
        footer={
          rejectMode ? (
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setRejectMode(false);
                  setReasonError(null);
                }}
                disabled={decisionLoading}
              >
                Back
              </Button>
              <Button
                variant="danger"
                loading={decisionLoading}
                onClick={() => submitDecision("REJECT")}
              >
                <XCircle size={15} aria-hidden="true" />
                Confirm rejection
              </Button>
            </>
          ) : (
            <>
              <Button
                variant="danger"
                onClick={() => setRejectMode(true)}
                disabled={decisionLoading}
              >
                <XCircle size={15} aria-hidden="true" />
                Reject
              </Button>
              <Button
                variant="primary"
                loading={decisionLoading}
                onClick={() => submitDecision("APPROVE")}
              >
                <CheckCircle2 size={15} aria-hidden="true" />
                Approve
              </Button>
            </>
          )
        }
      >
        {selectedRecord && (
          <div className="auth-form-stack">
            {decisionError && (
              <Alert variant="danger" title="Decision failed">
                {decisionError}
              </Alert>
            )}

            <div className="profile-meta-row">
              <Badge status={selectedRecord.data.verification_status} />
              <span className="text-xs text-muted">
                Submitted {formatDateTime(selectedRecord.data.created_at)}
              </span>
            </div>

            {selectedRecord.type === "shelter" ? (
              <div className="detail-grid">
                <div>
                  <div className="detail-item-label">Registration Number</div>
                  <div className="detail-item-value mono">
                    {selectedRecord.data.registration_number}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">Bed Capacity</div>
                  <div className="detail-item-value">
                    {selectedRecord.data.capacity_beds ?? "Not provided"}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">Contact Person</div>
                  <div className="detail-item-value">
                    {selectedRecord.data.contact_name}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">Contact Phone</div>
                  <div className="detail-item-value">
                    {selectedRecord.data.contact_phone}
                  </div>
                </div>
                <div style={{ gridColumn: "1 / -1" }}>
                  <div className="detail-item-label">Address</div>
                  <div className="detail-item-value">
                    {selectedRecord.data.address_text}, {selectedRecord.data.city},{" "}
                    {selectedRecord.data.state} {selectedRecord.data.postal_code}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">Coordinates</div>
                  <div className="detail-item-value mono">
                    {selectedRecord.data.latitude}, {selectedRecord.data.longitude}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">User ID</div>
                  <div className="detail-item-value mono">
                    {selectedRecord.data.user_id}
                  </div>
                </div>
              </div>
            ) : (
              <div className="detail-grid">
                <div>
                  <div className="detail-item-label">Donor Type</div>
                  <div className="detail-item-value">{selectedRecord.data.donor_type}</div>
                </div>
                <div>
                  <div className="detail-item-label">Registration No.</div>
                  <div className="detail-item-value mono">
                    {selectedRecord.data.organization_reg_no || "None"}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">City</div>
                  <div className="detail-item-value">{selectedRecord.data.city}</div>
                </div>
                <div>
                  <div className="detail-item-label">Contact Phone</div>
                  <div className="detail-item-value">
                    {selectedRecord.data.contact_phone}
                  </div>
                </div>
                <div>
                  <div className="detail-item-label">User ID</div>
                  <div className="detail-item-value mono">
                    {selectedRecord.data.user_id}
                  </div>
                </div>
              </div>
            )}

            {rejectMode && (
              <>
                <hr className="section-divider" />
                <Textarea
                  label="Rejection reason"
                  placeholder="Explain why this application could not be verified (e.g., registration document could not be validated)."
                  hint={`Minimum ${MIN_REJECTION_REASON_LENGTH} characters (${rejectionReason.trim().length}/${MIN_REJECTION_REASON_LENGTH}). Stored on the applicant's profile.`}
                  value={rejectionReason}
                  onChange={(e) => {
                    setRejectionReason(e.target.value);
                    if (reasonError) setReasonError(null);
                  }}
                  error={reasonError}
                  required
                />
              </>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
