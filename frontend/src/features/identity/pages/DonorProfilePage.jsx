import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Save } from "lucide-react";
import { identityApi } from "../../../api/identityApi";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardBody,
  CardFooter,
  CardHeader,
  Input,
  PageLoader,
  Select,
} from "../../../components";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { validateDonorProfileUpdate } from "../../../utils/validation";
import { useAuth } from "../AuthContext";
import { ProfileVerificationBanner } from "../components/ProfileVerificationBanner";

function buildFormFromProfile(data) {
  return {
    full_name: data?.user?.full_name || "",
    phone: data?.user?.phone || "",
    display_name: data?.donor_profile?.display_name || "",
    donor_type: data?.donor_profile?.donor_type || "INDIVIDUAL",
    organization_reg_no: data?.donor_profile?.organization_reg_no || "",
    contact_phone: data?.donor_profile?.contact_phone || "",
    city: data?.donor_profile?.city || "",
  };
}

export function DonorProfilePage() {
  const { refreshUser } = useAuth();
  const [profileData, setProfileData] = useState(null);
  const [form, setForm] = useState(() => buildFormFromProfile(null));
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [errorMeta, setErrorMeta] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [saveError, setSaveError] = useState(null);
  const [saveSuccess, setSaveSuccess] = useState(null);
  const [saving, setSaving] = useState(false);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    setErrorMeta(null);
    try {
      const data = await identityApi.getIdentityProfile();
      setProfileData(data);
      setForm(buildFormFromProfile(data));
    } catch (err) {
      setErrorMeta(err);
      setLoadError(getFriendlyApiError(err, "Unable to load your donor profile."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const updateField = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setSaveSuccess(null);
    if (fieldErrors[name]) {
      setFieldErrors((prev) => ({ ...prev, [name]: null }));
    }
  };

  const handleReset = () => {
    setForm(buildFormFromProfile(profileData));
    setFieldErrors({});
    setSaveError(null);
    setSaveSuccess(null);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaveError(null);
    setSaveSuccess(null);

    const errors = validateDonorProfileUpdate(form);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || null,
        donor_profile: {
          display_name: form.display_name.trim(),
          donor_type: form.donor_type,
          organization_reg_no: form.organization_reg_no.trim() || null,
          contact_phone: form.contact_phone.trim(),
          city: form.city.trim(),
        },
      };
      const updated = await identityApi.updateIdentityProfile(payload);
      setProfileData(updated);
      setForm(buildFormFromProfile(updated));
      setSaveSuccess("Your donor profile changes have been saved.");
      await refreshUser();
    } catch (err) {
      setSaveError(getFriendlyApiError(err, "Could not save profile changes."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <PageLoader label="Loading donor profile..." />;
  }

  if (loadError) {
    return (
      <div className="profile-stack">
        <div className="page-header">
          <div>
            <h1>Donor Profile</h1>
          </div>
        </div>
        <Alert
          variant={errorMeta?.isDatabaseNotConfigured ? "warning" : "danger"}
          title={
            errorMeta?.isDatabaseNotConfigured
              ? "Database integration pending"
              : "Could not load profile"
          }
          action={
            <Button variant="secondary" size="sm" onClick={loadProfile}>
              <RefreshCw size={14} aria-hidden="true" />
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      </div>
    );
  }

  const donor = profileData?.donor_profile;
  const user = profileData?.user;
  const verificationStatus =
    donor?.verification_status || user?.verification_status || "PENDING";

  return (
    <div className="profile-stack">
      <div className="page-header">
        <div>
          <div className="profile-meta-row">
            <h1>{donor?.display_name || user?.full_name || "Donor Profile"}</h1>
            <Badge status={verificationStatus} />
          </div>
          <p className="page-header-subtitle">
            Manage your account and donor organization details. Verification status and
            role assignments are controlled exclusively by administrators.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadProfile}>
          <RefreshCw size={15} aria-hidden="true" />
          Refresh
        </Button>
      </div>

      <ProfileVerificationBanner
        roleLabel="Donor"
        verificationStatus={verificationStatus}
        verifiedAt={donor?.verified_at}
        rejectionReason={donor?.rejection_reason}
      />

      <Card>
        <CardHeader
          title="Account summary"
          description="Read-only identifiers and audit timestamps from your verified account record."
        />
        <CardBody>
          <div className="detail-grid">
            <div>
              <div className="detail-item-label">Account Email</div>
              <div className="detail-item-value">{user?.email || "—"}</div>
            </div>
            <div>
              <div className="detail-item-label">Role</div>
              <div className="detail-item-value">{user?.role || "DONOR"}</div>
            </div>
            <div>
              <div className="detail-item-label">User ID</div>
              <div className="detail-item-value mono">{user?.user_id || "—"}</div>
            </div>
            <div>
              <div className="detail-item-label">Donor Profile ID</div>
              <div className="detail-item-value mono">{donor?.donor_id || "—"}</div>
            </div>
            <div>
              <div className="detail-item-label">Last Login</div>
              <div className="detail-item-value">{formatDateTime(user?.last_login_at)}</div>
            </div>
            <div>
              <div className="detail-item-label">Profile Updated</div>
              <div className="detail-item-value">
                {formatDateTime(donor?.updated_at || user?.updated_at)}
              </div>
            </div>
          </div>
        </CardBody>
      </Card>

      <Card>
        <form onSubmit={handleSubmit} noValidate>
          <CardHeader
            title="Edit donor details"
            description="Only permitted contact and organization fields can be updated."
          />
          <CardBody>
            <div className="auth-form-stack">
              {saveError && (
                <Alert variant="danger" title="Update failed">
                  {saveError}
                </Alert>
              )}
              {saveSuccess && (
                <Alert variant="success" title="Saved">
                  {saveSuccess}
                </Alert>
              )}

              <div className="form-grid">
                <Input
                  label="Full name"
                  name="full_name"
                  value={form.full_name}
                  onChange={(e) => updateField("full_name", e.target.value)}
                  error={fieldErrors.full_name}
                  required
                />
                <Input
                  label="Account phone"
                  type="tel"
                  name="phone"
                  value={form.phone}
                  onChange={(e) => updateField("phone", e.target.value)}
                  error={fieldErrors.phone}
                />
                <Input
                  label="Display / organization name"
                  name="display_name"
                  value={form.display_name}
                  onChange={(e) => updateField("display_name", e.target.value)}
                  error={fieldErrors.display_name}
                  required
                />
                <Select
                  label="Donor type"
                  name="donor_type"
                  value={form.donor_type}
                  onChange={(e) => updateField("donor_type", e.target.value)}
                  required
                >
                  <option value="INDIVIDUAL">Individual</option>
                  <option value="ORGANIZATION">Organization / Drive</option>
                </Select>
                <Input
                  label="Contact phone"
                  type="tel"
                  name="contact_phone"
                  value={form.contact_phone}
                  onChange={(e) => updateField("contact_phone", e.target.value)}
                  error={fieldErrors.contact_phone}
                  required
                />
                <Input
                  label="City"
                  name="city"
                  value={form.city}
                  onChange={(e) => updateField("city", e.target.value)}
                  error={fieldErrors.city}
                  required
                />
                <Input
                  className="form-col-span-2"
                  label="Organization registration number"
                  name="organization_reg_no"
                  placeholder="Optional"
                  value={form.organization_reg_no}
                  onChange={(e) => updateField("organization_reg_no", e.target.value)}
                />
              </div>
            </div>
          </CardBody>
          <CardFooter>
            <Button variant="secondary" type="button" onClick={handleReset} disabled={saving}>
              Reset changes
            </Button>
            <Button variant="primary" type="submit" loading={saving}>
              <Save size={15} aria-hidden="true" />
              {saving ? "Saving..." : "Save changes"}
            </Button>
          </CardFooter>
        </form>
      </Card>
    </div>
  );
}
