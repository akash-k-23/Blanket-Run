import { useEffect } from "react";
import { AlertTriangle, Trash2, X } from "lucide-react";
import type { ManagedRequirement } from "../../data/requirementsDemoData";
import { SecondaryButton } from "../ui/SecondaryButton";

export interface DeleteRequirementDialogProps {
  requirement: ManagedRequirement | null;
  onClose: () => void;
  onConfirm: (id: string) => void;
}

/**
 * Confirmation modal with a restrained warm crimson warning accent harmonized
 * with the Blanket Run Cream & Forest Green design system.
 */
export function DeleteRequirementDialog({
  requirement,
  onClose,
  onConfirm,
}: DeleteRequirementDialogProps) {
  useEffect(() => {
    if (!requirement) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [requirement, onClose]);

  if (!requirement) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-req-title"
      className="fixed inset-0 z-[60] flex items-center justify-center p-4"
    >
      <div
        onClick={onClose}
        className="absolute inset-0 bg-shelter-charcoal/55"
      />

      <div className="relative z-10 w-full max-w-md rounded-2xl border border-shelter-sage bg-shelter-white p-6 shadow-shelter-dropdown">
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog"
          className="absolute right-4 top-4 flex h-8 w-8 items-center justify-center rounded-lg text-shelter-charcoal/60 transition-colors hover:bg-shelter-sage hover:text-shelter-charcoal"
        >
          <X className="h-4 w-4" strokeWidth={1.85} />
        </button>

        <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#DFB9B1] bg-[#F7ECEA] text-[#7A3528]">
          <AlertTriangle className="h-5 w-5" strokeWidth={1.9} aria-hidden="true" />
        </div>

        <h2
          id="delete-req-title"
          className="mt-4 text-lg font-bold tracking-tight text-shelter-charcoal"
        >
          Are you sure you want to delete this requirement?
        </h2>

        <p className="mt-2 text-sm leading-relaxed text-shelter-charcoal/70">
          This removes{" "}
          <span className="font-mono font-semibold text-shelter-forest">
            {requirement.id}
          </span>{" "}
          ({requirement.requiredQty} {requirement.itemType.toLowerCase()}) from
          the local demonstration list.
        </p>

        <div className="mt-6 flex flex-col-reverse gap-2.5 sm:flex-row sm:justify-end">
          <SecondaryButton onClick={onClose} className="w-full sm:w-auto">
            Cancel
          </SecondaryButton>
          <button
            type="button"
            onClick={() => onConfirm(requirement.id)}
            className="inline-flex h-10 w-full items-center justify-center gap-2 rounded-xl border border-[#7A3528] bg-[#7A3528] px-4 text-sm font-semibold text-shelter-white shadow-shelter-sm transition-colors hover:bg-[#642B20] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#7A3528]/35 sm:w-auto"
          >
            <Trash2 className="h-4 w-4" strokeWidth={1.85} aria-hidden="true" />
            <span>Delete Requirement</span>
          </button>
        </div>
      </div>
    </div>
  );
}
