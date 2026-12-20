import type {
  RequirementItemLabel,
  RequirementUrgency,
} from "../../data/requirementsDemoData";
import { cn } from "../ui/cn";

export interface RequirementFormValues {
  itemType: RequirementItemLabel | "";
  requiredQty: string;
  neededBy: string;
  urgency: RequirementUrgency | "";
  notes: string;
}

export type RequirementFormErrors = Partial<
  Record<keyof RequirementFormValues, string>
>;

export interface RequirementFormFieldsProps {
  idPrefix: string;
  values: RequirementFormValues;
  errors: RequirementFormErrors;
  minQuantity?: number;
  helperNote?: string;
  onChange: <K extends keyof RequirementFormValues>(
    field: K,
    value: RequirementFormValues[K]
  ) => void;
}

const inputBase =
  "w-full rounded-xl border bg-shelter-cream/55 px-3.5 py-2.5 text-sm text-shelter-charcoal placeholder:text-shelter-charcoal/45 transition-colors focus:bg-shelter-white focus:outline-none focus:ring-2";

const validBorder =
  "border-shelter-sage focus:border-shelter-forest focus:ring-shelter-forest/20";
const errorBorder =
  "border-[#B85C4B] focus:border-[#7A3528] focus:ring-[#7A3528]/15";

export function validateRequirementForm(
  values: RequirementFormValues,
  options?: { minQuantity?: number }
): RequirementFormErrors {
  const errors: RequirementFormErrors = {};
  const minQty = options?.minQuantity ?? 1;

  if (!values.itemType) {
    errors.itemType = "Please select an item type.";
  }

  const trimmedQty = values.requiredQty.trim();
  const parsedQty = Number(trimmedQty);
  if (
    !trimmedQty ||
    !Number.isFinite(parsedQty) ||
    !Number.isInteger(parsedQty) ||
    parsedQty <= 0
  ) {
    errors.requiredQty = "Quantity must be a positive whole number.";
  } else if (parsedQty < minQty) {
    errors.requiredQty = `Required quantity cannot be less than fulfilled quantity (${minQty}).`;
  }

  if (!values.neededBy) {
    errors.neededBy = "Please choose a needed-by date.";
  }

  if (!values.urgency) {
    errors.urgency = "Please select an urgency level.";
  }

  return errors;
}

export function RequirementFormFields({
  idPrefix,
  values,
  errors,
  minQuantity = 1,
  helperNote,
  onChange,
}: RequirementFormFieldsProps) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {/* Item Type */}
        <div>
          <label
            htmlFor={`${idPrefix}-item-type`}
            className="mb-1.5 block text-xs font-semibold text-shelter-charcoal"
          >
            Item Type <span className="text-shelter-forest">*</span>
          </label>
          <select
            id={`${idPrefix}-item-type`}
            value={values.itemType}
            onChange={(e) =>
              onChange("itemType", e.target.value as RequirementItemLabel | "")
            }
            aria-invalid={Boolean(errors.itemType)}
            className={cn(
              inputBase,
              "h-11",
              errors.itemType ? errorBorder : validBorder
            )}
          >
            <option value="">Select item type...</option>
            <option value="Blankets">Blankets</option>
            <option value="Jackets">Jackets</option>
          </select>
          {errors.itemType && (
            <p className="mt-1 text-xs font-medium text-[#7A3528]">
              {errors.itemType}
            </p>
          )}
        </div>

        {/* Required Quantity */}
        <div>
          <label
            htmlFor={`${idPrefix}-quantity`}
            className="mb-1.5 block text-xs font-semibold text-shelter-charcoal"
          >
            Required Quantity <span className="text-shelter-forest">*</span>
          </label>
          <input
            id={`${idPrefix}-quantity`}
            type="number"
            min={minQuantity}
            step={1}
            inputMode="numeric"
            value={values.requiredQty}
            onChange={(e) => onChange("requiredQty", e.target.value)}
            placeholder="e.g. 50"
            aria-invalid={Boolean(errors.requiredQty)}
            className={cn(
              inputBase,
              "h-11 tabular-nums",
              errors.requiredQty ? errorBorder : validBorder
            )}
          />
          {errors.requiredQty ? (
            <p className="mt-1 text-xs font-medium text-[#7A3528]">
              {errors.requiredQty}
            </p>
          ) : (
            helperNote && (
              <p className="mt-1 text-[11px] text-shelter-charcoal/60">
                {helperNote}
              </p>
            )
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {/* Needed By Date */}
        <div>
          <label
            htmlFor={`${idPrefix}-needed-by`}
            className="mb-1.5 block text-xs font-semibold text-shelter-charcoal"
          >
            Needed By Date <span className="text-shelter-forest">*</span>
          </label>
          <input
            id={`${idPrefix}-needed-by`}
            type="date"
            value={values.neededBy}
            onChange={(e) => onChange("neededBy", e.target.value)}
            aria-invalid={Boolean(errors.neededBy)}
            className={cn(
              inputBase,
              "h-11",
              errors.neededBy ? errorBorder : validBorder
            )}
          />
          {errors.neededBy && (
            <p className="mt-1 text-xs font-medium text-[#7A3528]">
              {errors.neededBy}
            </p>
          )}
        </div>

        {/* Urgency */}
        <div>
          <label
            htmlFor={`${idPrefix}-urgency`}
            className="mb-1.5 block text-xs font-semibold text-shelter-charcoal"
          >
            Urgency <span className="text-shelter-forest">*</span>
          </label>
          <select
            id={`${idPrefix}-urgency`}
            value={values.urgency}
            onChange={(e) =>
              onChange("urgency", e.target.value as RequirementUrgency | "")
            }
            aria-invalid={Boolean(errors.urgency)}
            className={cn(
              inputBase,
              "h-11",
              errors.urgency ? errorBorder : validBorder
            )}
          >
            <option value="">Select urgency...</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          {errors.urgency && (
            <p className="mt-1 text-xs font-medium text-[#7A3528]">
              {errors.urgency}
            </p>
          )}
        </div>
      </div>

      {/* Additional Notes */}
      <div>
        <label
          htmlFor={`${idPrefix}-notes`}
          className="mb-1.5 block text-xs font-semibold text-shelter-charcoal"
        >
          Additional Notes{" "}
          <span className="font-normal text-shelter-charcoal/55">(optional)</span>
        </label>
        <textarea
          id={`${idPrefix}-notes`}
          rows={3}
          value={values.notes}
          onChange={(e) => onChange("notes", e.target.value)}
          placeholder="Size mix, warmth rating, delivery timing, or intake instructions..."
          className={cn(inputBase, validBorder, "resize-none")}
        />
      </div>
    </div>
  );
}
