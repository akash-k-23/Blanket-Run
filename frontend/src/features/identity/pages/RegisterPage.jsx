import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Building2, HeartHandshake, ShieldCheck } from "lucide-react";
import {
  Alert,
  Button,
  Card,
  CardBody,
  CardHeader,
  Input,
  Select,
  Textarea,
} from "../../../components";
import { getFriendlyApiError, getHomePathForRole } from "../../../utils/format";
import { validateRegisterForm } from "../../../utils/validation";
import { useAuth } from "../AuthContext";

const INITIAL_FORM = {
  full_name: "",
  email: "",
  password: "",
  phone: "",
  role: "DONOR",
  donor_profile: {
    display_name: "",
    donor_type: "INDIVIDUAL",
    contact_phone: "",
    city: "",
    organization_reg_no: "",
  },
  shelter_profile: {
    organization_name: "",
    registration_number: "",
    contact_name: "",
    contact_phone: "",
    address_text: "",
    city: "",
    state: "",
    postal_code: "",
    latitude: "",
    longitude: "",
    capacity_beds: "",
  },
};

export function RegisterPage() {
  const { isAuthenticated, user, register } = useAuth();
  const navigate = useNavigate();

  const [values, setValues] = useState(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitError, setSubmitError] = useState(null);
  const [errorMeta, setErrorMeta] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated && user) {
    return <Navigate to={getHomePathForRole(user.role)} replace />;
  }

  const clearError = (key) => {
    if (fieldErrors[key]) {
      setFieldErrors((prev) => ({ ...prev, [key]: null }));
    }
  };

  const updateField = (name, val) => {
    setValues((prev) => ({ ...prev, [name]: val }));
    clearError(name);
  };

  const updateProfileField = (section, name, val) => {
    setValues((prev) => ({
      ...prev,
      [section]: {
        ...prev[section],
        [name]: val,
      },
    }));
    clearError(`${section}.${name}`);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError(null);
    setErrorMeta(null);

    const errors = validateRegisterForm(values);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    const payload = {
      full_name: values.full_name.trim(),
      email: values.email.trim().toLowerCase(),
      password: values.password,
      phone: values.phone.trim() || null,
      role: values.role,
    };

    if (values.role === "DONOR") {
      payload.donor_profile = {
        display_name: values.donor_profile.display_name.trim(),
        donor_type: values.donor_profile.donor_type,
        contact_phone: values.donor_profile.contact_phone.trim(),
        city: values.donor_profile.city.trim(),
        organization_reg_no: values.donor_profile.organization_reg_no.trim() || null,
      };
    } else {
      const bedsRaw = String(values.shelter_profile.capacity_beds).trim();
      payload.shelter_profile = {
        organization_name: values.shelter_profile.organization_name.trim(),
        registration_number: values.shelter_profile.registration_number.trim(),
        contact_name: values.shelter_profile.contact_name.trim(),
        contact_phone: values.shelter_profile.contact_phone.trim(),
        address_text: values.shelter_profile.address_text.trim(),
        city: values.shelter_profile.city.trim(),
        state: values.shelter_profile.state.trim(),
        postal_code: values.shelter_profile.postal_code.trim(),
        latitude: Number(values.shelter_profile.latitude),
        longitude: Number(values.shelter_profile.longitude),
        capacity_beds: bedsRaw === "" ? null : Number(bedsRaw),
      };
    }

    setSubmitting(true);
    try {
      const created = await register(payload);
      navigate("/login", {
        replace: true,
        state: {
          registeredMessage: `Welcome, ${created.full_name}. Your ${created.role.toLowerCase()} profile (${created.profile_id}) is now Pending Admin Verification. Sign in below.`,
        },
      });
    } catch (err) {
      setErrorMeta(err);
      setSubmitError(getFriendlyApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-layout-wide">
      <div className="page-header">
        <div>
          <h1>Create your Blanket Run account</h1>
          <p className="page-header-subtitle">
            Register as a Donor or Shelter organization. Every new profile begins as{" "}
            <strong>Pending Review</strong> until approved by an administrator.
          </p>
        </div>
      </div>

      <Card>
        <CardHeader
          title="Registration details"
          description="Public registration is restricted to Donor and Shelter accounts. Administrator accounts are created internally."
        />
        <CardBody>
          <form className="auth-form-stack" onSubmit={handleSubmit} noValidate>
            {submitError && (
              <Alert
                variant={errorMeta?.isDatabaseNotConfigured ? "warning" : "danger"}
                title={
                  errorMeta?.isDatabaseNotConfigured
                    ? "Database integration pending"
                    : "Registration failed"
                }
              >
                {submitError}
              </Alert>
            )}

            <div>
              <div className="section-kicker">1. Choose account type</div>
              <div className="role-toggle" role="radiogroup" aria-label="Account type">
                <button
                  type="button"
                  role="radio"
                  aria-checked={values.role === "DONOR"}
                  className={`role-option${values.role === "DONOR" ? " selected" : ""}`}
                  onClick={() => updateField("role", "DONOR")}
                >
                  <span className="role-option-icon" aria-hidden="true">
                    <HeartHandshake size={18} />
                  </span>
                  <span>
                    <div className="role-option-title">Donor</div>
                    <div className="role-option-desc">
                      Individuals or organizations contributing blankets and winter jackets.
                    </div>
                  </span>
                </button>

                <button
                  type="button"
                  role="radio"
                  aria-checked={values.role === "SHELTER"}
                  className={`role-option${values.role === "SHELTER" ? " selected" : ""}`}
                  onClick={() => updateField("role", "SHELTER")}
                >
                  <span className="role-option-icon" aria-hidden="true">
                    <Building2 size={18} />
                  </span>
                  <span>
                    <div className="role-option-title">Shelter</div>
                    <div className="role-option-desc">
                      Registered winter shelters receiving verified blanket allocations.
                    </div>
                  </span>
                </button>
              </div>
              {fieldErrors.role && <span className="field-error">{fieldErrors.role}</span>}
            </div>

            <hr className="section-divider" />

            <div>
              <div className="section-kicker">2. Account credentials</div>
              <div className="form-grid">
                <Input
                  label="Full name"
                  name="full_name"
                  placeholder="Asha Menon"
                  value={values.full_name}
                  onChange={(e) => updateField("full_name", e.target.value)}
                  error={fieldErrors.full_name}
                  required
                />
                <Input
                  label="Email address"
                  type="email"
                  name="email"
                  autoComplete="email"
                  placeholder="asha@organization.org"
                  value={values.email}
                  onChange={(e) => updateField("email", e.target.value)}
                  error={fieldErrors.email}
                  required
                />
                <Input
                  label="Password"
                  type="password"
                  name="password"
                  autoComplete="new-password"
                  placeholder="At least 8 characters"
                  hint="Hashed securely with Argon2 on the server."
                  value={values.password}
                  onChange={(e) => updateField("password", e.target.value)}
                  error={fieldErrors.password}
                  required
                />
                <Input
                  label="Account phone"
                  type="tel"
                  name="phone"
                  placeholder="+91-9800000001"
                  hint="Optional display phone number."
                  value={values.phone}
                  onChange={(e) => updateField("phone", e.target.value)}
                  error={fieldErrors.phone}
                />
              </div>
            </div>

            <hr className="section-divider" />

            {values.role === "DONOR" ? (
              <div>
                <div className="section-kicker">3. Donor profile</div>
                <div className="form-grid">
                  <Input
                    label="Display / organization name"
                    name="display_name"
                    placeholder="Warm Hearts College Drive"
                    value={values.donor_profile.display_name}
                    onChange={(e) =>
                      updateProfileField("donor_profile", "display_name", e.target.value)
                    }
                    error={fieldErrors["donor_profile.display_name"]}
                    required
                  />
                  <Select
                    label="Donor type"
                    name="donor_type"
                    value={values.donor_profile.donor_type}
                    onChange={(e) =>
                      updateProfileField("donor_profile", "donor_type", e.target.value)
                    }
                    required
                  >
                    <option value="INDIVIDUAL">Individual</option>
                    <option value="ORGANIZATION">Organization / Drive</option>
                  </Select>
                  <Input
                    label="Contact phone"
                    type="tel"
                    name="donor_contact_phone"
                    placeholder="+91-9800000001"
                    value={values.donor_profile.contact_phone}
                    onChange={(e) =>
                      updateProfileField("donor_profile", "contact_phone", e.target.value)
                    }
                    error={fieldErrors["donor_profile.contact_phone"]}
                    required
                  />
                  <Input
                    label="City"
                    name="donor_city"
                    placeholder="New Delhi"
                    value={values.donor_profile.city}
                    onChange={(e) =>
                      updateProfileField("donor_profile", "city", e.target.value)
                    }
                    error={fieldErrors["donor_profile.city"]}
                    required
                  />
                  <Input
                    className="form-col-span-2"
                    label="Organization registration number"
                    name="organization_reg_no"
                    placeholder="Optional (e.g., CLUB-2026-112)"
                    value={values.donor_profile.organization_reg_no}
                    onChange={(e) =>
                      updateProfileField(
                        "donor_profile",
                        "organization_reg_no",
                        e.target.value
                      )
                    }
                  />
                </div>
              </div>
            ) : (
              <div>
                <div className="section-kicker">3. Shelter profile & location</div>
                <div className="form-grid">
                  <Input
                    label="Organization name"
                    name="organization_name"
                    placeholder="Northgate Winter Shelter"
                    value={values.shelter_profile.organization_name}
                    onChange={(e) =>
                      updateProfileField(
                        "shelter_profile",
                        "organization_name",
                        e.target.value
                      )
                    }
                    error={fieldErrors["shelter_profile.organization_name"]}
                    required
                  />
                  <Input
                    label="NGO / shelter registration number"
                    name="registration_number"
                    placeholder="NGO-DL-2021-0491"
                    value={values.shelter_profile.registration_number}
                    onChange={(e) =>
                      updateProfileField(
                        "shelter_profile",
                        "registration_number",
                        e.target.value
                      )
                    }
                    error={fieldErrors["shelter_profile.registration_number"]}
                    required
                  />
                  <Input
                    label="Primary contact name"
                    name="contact_name"
                    placeholder="Meera Nair"
                    value={values.shelter_profile.contact_name}
                    onChange={(e) =>
                      updateProfileField(
                        "shelter_profile",
                        "contact_name",
                        e.target.value
                      )
                    }
                    error={fieldErrors["shelter_profile.contact_name"]}
                    required
                  />
                  <Input
                    label="Contact phone"
                    type="tel"
                    name="shelter_contact_phone"
                    placeholder="+91-9811112222"
                    value={values.shelter_profile.contact_phone}
                    onChange={(e) =>
                      updateProfileField(
                        "shelter_profile",
                        "contact_phone",
                        e.target.value
                      )
                    }
                    error={fieldErrors["shelter_profile.contact_phone"]}
                    required
                  />
                  <Textarea
                    className="form-col-span-2"
                    label="Full street address"
                    name="address_text"
                    placeholder="14 Station Road, Civil Lines"
                    value={values.shelter_profile.address_text}
                    onChange={(e) =>
                      updateProfileField(
                        "shelter_profile",
                        "address_text",
                        e.target.value
                      )
                    }
                    error={fieldErrors["shelter_profile.address_text"]}
                    required
                  />
                  <Input
                    label="City"
                    name="shelter_city"
                    placeholder="New Delhi"
                    value={values.shelter_profile.city}
                    onChange={(e) =>
                      updateProfileField("shelter_profile", "city", e.target.value)
                    }
                    error={fieldErrors["shelter_profile.city"]}
                    required
                  />
                  <Input
                    label="State"
                    name="shelter_state"
                    placeholder="Delhi"
                    value={values.shelter_profile.state}
                    onChange={(e) =>
                      updateProfileField("shelter_profile", "state", e.target.value)
                    }
                    error={fieldErrors["shelter_profile.state"]}
                    required
                  />
                  <Input
                    label="Postal code"
                    name="postal_code"
                    placeholder="110054"
                    value={values.shelter_profile.postal_code}
                    onChange={(e) =>
                      updateProfileField("shelter_profile", "postal_code", e.target.value)
                    }
                    error={fieldErrors["shelter_profile.postal_code"]}
                    required
                  />
                  <Input
                    label="Bed capacity"
                    type="number"
                    min="0"
                    step="1"
                    name="capacity_beds"
                    placeholder="120"
                    hint="Optional non-negative integer."
                    value={values.shelter_profile.capacity_beds}
                    onChange={(e) =>
                      updateProfileField(
                        "shelter_profile",
                        "capacity_beds",
                        e.target.value
                      )
                    }
                    error={fieldErrors["shelter_profile.capacity_beds"]}
                  />
                  <Input
                    label="Latitude"
                    type="number"
                    step="any"
                    min="-90"
                    max="90"
                    name="latitude"
                    placeholder="28.6814"
                    hint="Decimal degrees (-90 to 90)."
                    value={values.shelter_profile.latitude}
                    onChange={(e) =>
                      updateProfileField("shelter_profile", "latitude", e.target.value)
                    }
                    error={fieldErrors["shelter_profile.latitude"]}
                    required
                  />
                  <Input
                    label="Longitude"
                    type="number"
                    step="any"
                    min="-180"
                    max="180"
                    name="longitude"
                    placeholder="77.2219"
                    hint="Decimal degrees (-180 to 180)."
                    value={values.shelter_profile.longitude}
                    onChange={(e) =>
                      updateProfileField("shelter_profile", "longitude", e.target.value)
                    }
                    error={fieldErrors["shelter_profile.longitude"]}
                    required
                  />
                </div>
              </div>
            )}

            <Alert variant="info">
              <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                <ShieldCheck size={15} aria-hidden="true" />
                Verification status cannot be self-selected. All new{" "}
                {values.role === "DONOR" ? "donors" : "shelters"} enter the admin
                verification queue as <strong>PENDING</strong>.
              </span>
            </Alert>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              fullWidth
              loading={submitting}
            >
              {submitting
                ? "Submitting registration..."
                : `Register as ${values.role === "DONOR" ? "Donor" : "Shelter"}`}
            </Button>

            <div className="auth-footer-link">
              Already registered? <Link to="/login">Sign in</Link>
            </div>
          </form>
        </CardBody>
      </Card>
    </div>
  );
}
