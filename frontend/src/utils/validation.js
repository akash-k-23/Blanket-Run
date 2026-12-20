const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const MIN_PASSWORD_LENGTH = 8;
export const MIN_REJECTION_REASON_LENGTH = 10;

export function isValidEmail(email) {
  return EMAIL_PATTERN.test(String(email || "").trim());
}

export function validateLength(value, min, max, label) {
  const trimmed = String(value || "").trim();
  if (trimmed.length < min) {
    return `${label} must be at least ${min} characters.`;
  }
  if (max && trimmed.length > max) {
    return `${label} must be at most ${max} characters.`;
  }
  return null;
}

export function validateNumberRange(rawValue, min, max, label, { required = true } = {}) {
  const text = String(rawValue ?? "").trim();
  if (!text) {
    return required ? `${label} is required.` : null;
  }
  const num = Number(text);
  if (!Number.isFinite(num)) {
    return `${label} must be a valid number.`;
  }
  if (num < min || num > max) {
    return `${label} must be between ${min} and ${max}.`;
  }
  return null;
}

export function validateOptionalNonNegativeInt(rawValue, label) {
  const text = String(rawValue ?? "").trim();
  if (!text) return null;
  const num = Number(text);
  if (!Number.isInteger(num) || num < 0) {
    return `${label} must be a non-negative whole number.`;
  }
  return null;
}

export function validateLoginForm({ email, password }) {
  const errors = {};
  if (!isValidEmail(email)) {
    errors.email = "Enter a valid email address.";
  }
  if (!password) {
    errors.password = "Enter your password.";
  }
  return errors;
}

export function validateRegisterForm(values) {
  const errors = {};

  const nameErr = validateLength(values.full_name, 2, 100, "Full name");
  if (nameErr) errors.full_name = nameErr;

  if (!isValidEmail(values.email)) {
    errors.email = "Enter a valid email address.";
  }

  if (!values.password || values.password.length < MIN_PASSWORD_LENGTH) {
    errors.password = `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`;
  }

  if (values.role !== "DONOR" && values.role !== "SHELTER") {
    errors.role = "Self-registration is available only for Donor and Shelter accounts.";
  }

  if (values.role === "DONOR") {
    const dp = values.donor_profile;
    const displayErr = validateLength(dp.display_name, 2, 150, "Display name");
    if (displayErr) errors["donor_profile.display_name"] = displayErr;

    const phoneErr = validateLength(dp.contact_phone, 7, 20, "Contact phone");
    if (phoneErr) errors["donor_profile.contact_phone"] = phoneErr;

    const cityErr = validateLength(dp.city, 2, 80, "City");
    if (cityErr) errors["donor_profile.city"] = cityErr;
  }

  if (values.role === "SHELTER") {
    const sp = values.shelter_profile;
    const orgErr = validateLength(sp.organization_name, 3, 150, "Organization name");
    if (orgErr) errors["shelter_profile.organization_name"] = orgErr;

    if (!String(sp.registration_number || "").trim()) {
      errors["shelter_profile.registration_number"] = "Registration number is required.";
    }

    const contactErr = validateLength(sp.contact_name, 2, 100, "Contact name");
    if (contactErr) errors["shelter_profile.contact_name"] = contactErr;

    const phoneErr = validateLength(sp.contact_phone, 7, 20, "Contact phone");
    if (phoneErr) errors["shelter_profile.contact_phone"] = phoneErr;

    if (!String(sp.address_text || "").trim()) {
      errors["shelter_profile.address_text"] = "Address is required.";
    }

    const cityErr = validateLength(sp.city, 2, 80, "City");
    if (cityErr) errors["shelter_profile.city"] = cityErr;

    const stateErr = validateLength(sp.state, 2, 80, "State");
    if (stateErr) errors["shelter_profile.state"] = stateErr;

    const postalErr = validateLength(sp.postal_code, 4, 12, "Postal code");
    if (postalErr) errors["shelter_profile.postal_code"] = postalErr;

    const latErr = validateNumberRange(sp.latitude, -90, 90, "Latitude");
    if (latErr) errors["shelter_profile.latitude"] = latErr;

    const lngErr = validateNumberRange(sp.longitude, -180, 180, "Longitude");
    if (lngErr) errors["shelter_profile.longitude"] = lngErr;

    const bedsErr = validateOptionalNonNegativeInt(sp.capacity_beds, "Bed capacity");
    if (bedsErr) errors["shelter_profile.capacity_beds"] = bedsErr;
  }

  return errors;
}

export function validateDonorProfileUpdate(values) {
  const errors = {};
  const fullNameErr = validateLength(values.full_name, 2, 100, "Full name");
  if (fullNameErr) errors.full_name = fullNameErr;

  const displayErr = validateLength(values.display_name, 2, 150, "Display name");
  if (displayErr) errors.display_name = displayErr;

  const phoneErr = validateLength(values.contact_phone, 7, 20, "Contact phone");
  if (phoneErr) errors.contact_phone = phoneErr;

  const cityErr = validateLength(values.city, 2, 80, "City");
  if (cityErr) errors.city = cityErr;

  return errors;
}

export function validateShelterProfileUpdate(values) {
  const errors = {};
  const fullNameErr = validateLength(values.full_name, 2, 100, "Full name");
  if (fullNameErr) errors.full_name = fullNameErr;

  const orgErr = validateLength(values.organization_name, 3, 150, "Organization name");
  if (orgErr) errors.organization_name = orgErr;

  if (!String(values.registration_number || "").trim()) {
    errors.registration_number = "Registration number is required.";
  }

  const contactErr = validateLength(values.contact_name, 2, 100, "Contact name");
  if (contactErr) errors.contact_name = contactErr;

  const phoneErr = validateLength(values.contact_phone, 7, 20, "Contact phone");
  if (phoneErr) errors.contact_phone = phoneErr;

  if (!String(values.address_text || "").trim()) {
    errors.address_text = "Address is required.";
  }

  const cityErr = validateLength(values.city, 2, 80, "City");
  if (cityErr) errors.city = cityErr;

  const stateErr = validateLength(values.state, 2, 80, "State");
  if (stateErr) errors.state = stateErr;

  const postalErr = validateLength(values.postal_code, 4, 12, "Postal code");
  if (postalErr) errors.postal_code = postalErr;

  const latErr = validateNumberRange(values.latitude, -90, 90, "Latitude");
  if (latErr) errors.latitude = latErr;

  const lngErr = validateNumberRange(values.longitude, -180, 180, "Longitude");
  if (lngErr) errors.longitude = lngErr;

  const bedsErr = validateOptionalNonNegativeInt(values.capacity_beds, "Bed capacity");
  if (bedsErr) errors.capacity_beds = bedsErr;

  return errors;
}

export function validateRejectionReason(reason) {
  const trimmed = String(reason || "").trim();
  if (trimmed.length < MIN_REJECTION_REASON_LENGTH) {
    return `Please provide a clear rejection reason (at least ${MIN_REJECTION_REASON_LENGTH} characters).`;
  }
  return null;
}
