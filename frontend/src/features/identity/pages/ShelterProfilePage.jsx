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
  Textarea,
} from "../../../components";
import { formatDateTime, getFriendlyApiError } from "../../../utils/format";
import { validateShelterProfileUpdate } from "../../../utils/validation";
import { useAuth } from "../AuthContext";
import { ProfileVerificationBanner } from "../components/ProfileVerificationBanner";

function buildFormFromProfile(data) {
  const sp = data?.shelter_profile;
  return {
    full_name: data?.user?.full_name || "",
    phone: data?.user?.phone || "",
    organization_name: sp?.organization_name || "",
    registration_number: sp?.registration_number || "",
    contact_name: sp?.contact_name || "",
    contact_phone: sp?.contact_phone || "",
    address_text: sp?.address_text || "",
    city: sp?.city || "",
    state: sp?.state || "",
    postal_code: sp?.postal_code || "",
    latitude: sp?.latitude ?? "",
    longitude: sp?.longitude ?? "",
    capacity_beds: sp?.capacity_beds ?? "",
  };
}

export function ShelterProfilePage() {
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
      setLoadError(getFriendlyApiError(err, "Unable to load your shelter profile."));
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

    const errors = validateShelterProfileUpdate(form);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    const bedsRaw = String(form.capacity_beds ?? "").trim();

    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        phone: form.phone.trim() || null,
        shelter_profile: {
          organization_name: form.organization_name.trim(),
          registration_number: form.registration_number.trim(),
          contact_name: form.contact_name.trim(),
          contact_phone: form.contact_phone.trim(),
          address_text: form.address_text.trim(),
          city: form.city.trim(),
          state: form.state.trim(),
          postal_code: form.postal_code.trim(),
          latitude: Number(form.latitude),
          longitude: Number(form.longitude),
          capacity_beds: bedsRaw === "" ? null : Number(bedsRaw),
        },
      };
      const updated = await identityApi.updateIdentityProfile(payload);
      setProfileData(updated);
      setForm(buildFormFromProfile(updated));
      setSaveSuccess("Your shelter profile changes have been saved.");
      await refreshUser();
    } catch (err) {
      setSaveError(getFriendlyApiError(err, "Could not save shelter profile changes."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <PageLoader label="Loading shelter profile..." />;
  }

  if (loadError) {
    return (
      <div className="profile-stack">
        <div className="page-header">
          <div>
            <h1>Shelter Profile</h1>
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

  const shelter = profileData?.shelter_profile;
  const user = profileData?.user;
  const verificationStatus =
    shelter?.verification_status || user?.verification_status || "PENDING";
  const weatherUrgency = shelter?.weather_state?.current_weather_urgency || "LOW";

  return (
    <div className="profile-stack">
      <div className="page-header">
        <div>
          <div className="profile-meta-row">
            <h1>{shelter?.organization_name || user?.full_name || "Shelter Profile"}</h1>
            <Badge status={verificationStatus} />
            <Badge status={weatherUrgency} />
          </div>
          <p className="page-header-subtitle">
            Keep your shelter registration details, contact information, and location
            coordinates accurate for verification and cold-night weather monitoring.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadProfile}>
          <RefreshCw size={15} aria-hidden="true" />
          Refresh
        </Button>
      </div>

      <ProfileVerificationBanner
        roleLabel="Shelter"
        verificationStatus={verificationStatus}
        verifiedAt={shelter?.verified_at}
        rejectionReason={shelter?.rejection_reason}
      />

      <Card>
        <CardHeader
          title="Verification & account summary"
          description="Read-only metadata maintained by the platform and admin reviewers."
        />
        <CardBody>
          <div className="detail-grid">
            <div>
              <div className="detail-item-label">Account Email</div>
              <div className="detail-item-value">{user?.email || "—"}</div>
            </div>
            <div>
              <div className="detail-item-label">Verification Status</div>
              <div className="detail-item-value">
                <Badge status={verificationStatus} />
              </div>
            </div>
            <div>
              <div className="detail-item-label">User ID</div>
              <div className="detail-item-value mono">{user?.user_id || "—"}</div>
            </div>
            <div>
              <div className="detail-item-label">Shelter ID</div>
              <div className="detail-item-value mono">{shelter?.shelter_id || "—"}</div>
            </div>
            <div>
              <div className="detail-item-label">Weather Urgency</div>
              <div className="detail-item-value">
                <Badge status={weatherUrgency} />
              </div>
            </div>
            <div>
              <div className="detail-item-label">Last Updated</div>
              <div className="detail-item-value">
                {formatDateTime(shelter?.updated_at || user?.updated_at)}
              </div>
            </div>
            {shelter?.verified_at && (
              <div>
                <div className="detail-item-label">Verified At</div>
                <div className="detail-item-value">{formatDateTime(shelter.verified_at)}</div>
              </div>
            )}
            {shelter?.verified_by && (
              <div>
                <div className="detail-item-label">Reviewed By</div>
                <div className="detail-item-value mono">{shelter.verified_by}</div>
              </div>
            )}
          </div>
        </CardBody>
      </Card>

      <Card>
        <form onSubmit={handleSubmit} noValidate>
          <CardHeader
            title="Edit shelter details"
            description="Role and verification fields cannot be changed by shelter accounts."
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
                  label="Account holder full name"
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
                  label="Organization name"
                  name="organization_name"
                  value={form.organization_name}
                  onChange={(e) => updateField("organization_name", e.target.value)}
                  error={fieldErrors.organization_name}
                  required
                />
                <Input
                  label="NGO / registration number"
                  name="registration_number"
                  value={form.registration_number}
                  onChange={(e) => updateField("registration_number", e.target.value)}
                  error={fieldErrors.registration_number}
                  required
                />
                <Input
                  label="Primary contact name"
                  name="contact_name"
                  value={form.contact_name}
                  onChange={(e) => updateField("contact_name", e.target.value)}
                  error={fieldErrors.contact_name}
                  required
                />
                <Input
                  label="Contact phone"
                  type="tel"
                  name="contact_phone"
                  value={form.contact_phone}
                  onChange={(e) => updateField("contact_phone", e.target.value)}
                  error={fieldErrors.contact_phone}
                  required
                />
                <Textarea
                  className="form-col-span-2"
                  label="Full street address"
                  name="address_text"
                  value={form.address_text}
                  onChange={(e) => updateField("address_text", e.target.value)}
                  error={fieldErrors.address_text}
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
                  label="State"
                  name="state"
                  value={form.state}
                  onChange={(e) => updateField("state", e.target.value)}
                  error={fieldErrors.state}
                  required
                />
                <Input
                  label="Postal code"
                  name="postal_code"
                  value={form.postal_code}
                  onChange={(e) => updateField("postal_code", e.target.value)}
                  error={fieldErrors.postal_code}
                  required
                />
                <Input
                  label="Bed capacity"
                  type="number"
                  min="0"
                  step="1"
                  name="capacity_beds"
                  value={form.capacity_beds}
                  onChange={(e) => updateField("capacity_beds", e.target.value)}
                  error={fieldErrors.capacity_beds}
                />
                <Input
                  label="Latitude"
                  type="number"
                  step="any"
                  min="-90"
                  max="90"
                  name="latitude"
                  value={form.latitude}
                  onChange={(e) => updateField("latitude", e.target.value)}
                  error={fieldErrors.latitude}
                  required
                />
                <Input
                  label="Longitude"
                  type="number"
                  step="any"
                  min="-180"
                  max="180"
                  name="longitude"
                  value={form.longitude}
                  onChange={(e) => updateField("longitude", e.target.value)}
                  error={fieldErrors.longitude}
                  required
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
