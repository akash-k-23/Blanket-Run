import { useEffect, useState, type FormEvent } from "react";
import { Plus, X } from "lucide-react";
import type {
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

export interface CreateRequirementPayload {
  itemType: RequirementItemLabel;
  requiredQty: number;
  neededBy: string;
  urgency: RequirementUrgency;
  notes: string;
}

export interface CreateRequirementModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreate: (payload: CreateRequirementPayload) => void;
}

const initialValues: RequirementFormValues = {
  itemType: "Blankets",
  requiredQty: "",
  neededBy: "",
  urgency: "high",
  notes: "",
};

export function CreateRequirementModal({
  isOpen,
  onClose,
  onCreate,
}: CreateRequirementModalProps) {
  const [values, setValues] = useState<RequirementFormValues>(initialValues);
  const [errors, setErrors] = useState<RequirementFormErrors>({});

  useEffect(() => {
    if (!isOpen) return;
    setValues(initialValues);
    setErrors({});
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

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
    const validationErrors = validateRequirementForm(values);
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      return;
    }

    onCreate({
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
      aria-labelledby="create-req-title"
      className="fixed inset-0 z-[60] flex items-end justify-center p-0 sm:items-center sm:p-4"
    >
      <div
        onClick={onClose}
        className="absolute inset-0 bg-shelter-charcoal/50"
      />

      <div className="relative z-10 max-h-[92vh] w-full overflow-y-auto rounded-t-2xl border border-shelter-sage bg-shelter-white shadow-shelter-dropdown sm:max-w-lg sm:rounded-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-shelter-sage px-5 py-4 sm:px-6">
          <div>
            <div className="flex items-center gap-2">
              <h2
                id="create-req-title"
                className="text-lg font-bold tracking-tight text-shelter-charcoal"
              >
                Add New Requirement
              </h2>
              <StatusBadge tone="neutral" size="sm">
                Local State
              </StatusBadge>
            </div>
            <p className="mt-0.5 text-xs text-shelter-charcoal/65">
              Publish a new blanket or jacket request for demonstration tracking.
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
            idPrefix="create-req"
            values={values}
            errors={errors}
            onChange={handleFieldChange}
          />

          <div className="mt-6 flex flex-col-reverse gap-2.5 border-t border-shelter-sage pt-4 sm:flex-row sm:justify-end">
            <SecondaryButton onClick={onClose} className="w-full sm:w-auto">
              Cancel
            </SecondaryButton>
            <PrimaryButton
              type="submit"
              leftIcon={<Plus className="h-4 w-4" strokeWidth={2} />}
              className="w-full sm:w-auto"
            >
              Create Requirement
            </PrimaryButton>
          </div>
        </form>
      </div>
    </div>
  );
}
