import { useEffect, useState, type FormEvent } from "react";
import { Check, X } from "lucide-react";
import type {
  ManagedRequirement,
  RequirementItemLabel,
  RequirementUrgency,
} from "../../data/requirementsDemoData";
import { PrimaryButton } from "../ui/PrimaryButton";
import { SecondaryButton } from "../ui/SecondaryButton";
import { StatusBadge } from "../ui/StatusBadge";
import {
  RequirementFormFields,
  validateRequirementForm,
  type RequirementFormErrors,
  type RequirementFormValues,
} from "./RequirementFormFields";

export interface EditRequirementPayload {
  id: string;
  itemType: RequirementItemLabel;
  requiredQty: number;
  neededBy: string;
  urgency: RequirementUrgency;
  notes: string;
}

export interface EditRequirementModalProps {
  requirement: ManagedRequirement | null;
  onClose: () => void;
  onSave: (payload: EditRequirementPayload) => void;
}

export function EditRequirementModal({
  requirement,
  onClose,
  onSave,
}: EditRequirementModalProps) {
  const [values, setValues] = useState<RequirementFormValues>({
    itemType: "",
    requiredQty: "",
    neededBy: "",
    urgency: "",
    notes: "",
  });
  const [errors, setErrors] = useState<RequirementFormErrors>({});

  useEffect(() => {
    if (!requirement) return;
    setValues({
      itemType: requirement.itemType,
      requiredQty: String(requirement.requiredQty),
      neededBy: requirement.neededBy,
      urgency: requirement.urgency,
      notes: requirement.notes,
    });
    setErrors({});
  }, [requirement]);

  useEffect(() => {
    if (!requirement) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [requirement, onClose]);

  if (!requirement) return null;

  const minQuantity = Math.max(1, requirement.fulfilledQty);

  const handleFieldChange = <K extends keyof RequirementFormValues>(
    field: K,
    value: RequirementFormValues[K]
  ) => {
    setValues((prev) => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: undefined }));
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const validationErrors = validateRequirementForm(values, { minQuantity });
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      return;
    }

    onSave({
      id: requirement.id,
      itemType: values.itemType as RequirementItemLabel,
      requiredQty: parseInt(values.requiredQty, 10),
      neededBy: values.neededBy,
      urgency: values.urgency as RequirementUrgency,
      notes: values.notes.trim(),
    });
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-req-title"
      className="fixed inset-0 z-[60] flex items-end justify-center p-0 sm:items-center sm:p-4"
    >
      <div
        onClick={onClose}
        className="absolute inset-0 bg-shelter-charcoal/50"
      />

      <div className="relative z-10 max-h-[92vh] w-full overflow-y-auto rounded-t-2xl border border-shelter-sage bg-shelter-white shadow-shelter-dropdown sm:max-w-lg sm:rounded-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-shelter-sage px-5 py-4 sm:px-6">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2
                id="edit-req-title"
                className="text-lg font-bold tracking-tight text-shelter-charcoal"
              >
                Edit Requirement
              </h2>
              <StatusBadge tone="forest" size="sm">
                {requirement.id}
              </StatusBadge>
            </div>
            <p className="mt-0.5 text-xs text-shelter-charcoal/65">
              Already fulfilled: {requirement.fulfilledQty} units (required cannot be
              lower).
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-shelter-charcoal/60 transition-colors hover:bg-shelter-sage hover:text-shelter-charcoal"
          >
            <X className="h-4 w-4" strokeWidth={1.85} />
          </button>
        </div>

        <form onSubmit={handleSubmit} noValidate className="p-5 sm:p-6">
          <RequirementFormFields
            idPrefix="edit-req"
            values={values}
            errors={errors}
            minQuantity={minQuantity}
            helperNote={
              requirement.fulfilledQty > 0
                ? `Minimum ${requirement.fulfilledQty} (matches fulfilled quantity).`
                : undefined
            }
            onChange={handleFieldChange}
          />

          <div className="mt-6 flex flex-col-reverse gap-2.5 border-t border-shelter-sage pt-4 sm:flex-row sm:justify-end">
            <SecondaryButton onClick={onClose} className="w-full sm:w-auto">
              Cancel
            </SecondaryButton>
            <PrimaryButton
              type="submit"
              leftIcon={<Check className="h-4 w-4" strokeWidth={2} />}
              className="w-full sm:w-auto"
            >
              Save Changes
            </PrimaryButton>
          </div>
        </form>
      </div>
    </div>
  );
}
