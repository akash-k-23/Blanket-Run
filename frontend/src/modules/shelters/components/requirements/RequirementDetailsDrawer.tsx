import { useEffect } from "react";
import {
  CalendarDays,
  Clock,
  FileText,
  Layers,
  Pencil,
  Shirt,
  Trash2,
  X,
} from "lucide-react";
import {
  formatShortDate,
  getFulfilmentPct,
  getRemainingQty,
  type ManagedRequirement,
} from "../../data/requirementsDemoData";
import { PrimaryButton } from "../ui/PrimaryButton";
import { SecondaryButton } from "../ui/SecondaryButton";
import {
  FulfilmentBar,
  ReqStatusBadge,
  ReqUrgencyBadge,
} from "./RequirementsBadges";
import { cn } from "../ui/cn";

export interface RequirementDetailsDrawerProps {
  requirement: ManagedRequirement | null;
  suspendEscape?: boolean;
  onClose: () => void;
  onEdit: (req: ManagedRequirement) => void;
  onDelete: (req: ManagedRequirement) => void;
}

/**
 * Right-side details drawer on desktop (`md+`) and bottom-sheet modal on mobile (`<md`).
 */
export function RequirementDetailsDrawer({
  requirement,
  suspendEscape = false,
  onClose,
  onEdit,
  onDelete,
}: RequirementDetailsDrawerProps) {
  useEffect(() => {
    if (!requirement || suspendEscape) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [requirement, suspendEscape, onClose]);

  if (!requirement) return null;

  const remaining = getRemainingQty(requirement);
  const pct = getFulfilmentPct(requirement);
  const Icon = requirement.itemType === "Blankets" ? Layers : Shirt;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="req-details-title"
      className="fixed inset-0 z-50 flex items-end justify-center md:items-stretch md:justify-end"
    >
      <div
        onClick={onClose}
        className="absolute inset-0 bg-shelter-charcoal/50"
      />

      <aside className="relative z-10 flex max-h-[92vh] w-full flex-col rounded-t-2xl border-t border-shelter-sage bg-shelter-white shadow-shelter-dropdown md:h-full md:max-h-none md:max-w-[460px] md:rounded-none md:border-l md:border-t-0">
        {/* Header */}
        <div className="flex shrink-0 items-start justify-between gap-3 border-b border-shelter-sage bg-shelter-cream/65 px-5 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div
              className={cn(
                "flex h-11 w-11 shrink-0 items-center justify-center rounded-xl",
                requirement.itemType === "Blankets"
                  ? "bg-shelter-forest text-shelter-white"
                  : "bg-shelter-amber text-shelter-charcoal"
              )}
              aria-hidden="true"
            >
              <Icon className="h-5 w-5" strokeWidth={1.85} />
            </div>
            <div>
              <p className="font-mono text-xs font-bold text-shelter-forest">
                {requirement.id}
              </p>
              <h2
                id="req-details-title"
                className="text-lg font-bold tracking-tight text-shelter-charcoal"
              >
                {requirement.itemType} Request
              </h2>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close details panel"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-shelter-charcoal/60 transition-colors hover:bg-shelter-sage hover:text-shelter-charcoal"
          >
            <X className="h-4 w-4" strokeWidth={1.85} />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5 sm:px-6">
          {/* Badges */}
          <div className="flex flex-wrap items-center gap-2">
            <ReqUrgencyBadge urgency={requirement.urgency} size="md" />
            <ReqStatusBadge status={requirement.status} size="md" />
          </div>

          {/* Quantities + Progress */}
          <div className="rounded-2xl border border-shelter-sage bg-shelter-cream/60 p-4">
            <dl className="grid grid-cols-3 gap-3 text-center">
              <div>
                <dt className="text-[11px] font-medium text-shelter-charcoal/60">
                  Total Required
                </dt>
                <dd className="mt-1 text-xl font-bold tabular-nums text-shelter-charcoal">
                  {requirement.requiredQty}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] font-medium text-shelter-charcoal/60">
                  Fulfilled
                </dt>
                <dd className="mt-1 text-xl font-bold tabular-nums text-shelter-forest">
                  {requirement.fulfilledQty}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] font-medium text-shelter-charcoal/60">
                  Remaining
                </dt>
                <dd className="mt-1 text-xl font-bold tabular-nums text-shelter-charcoal">
                  {remaining}
                </dd>
              </div>
            </dl>

            <div className="mt-4 border-t border-shelter-sage pt-3.5">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/60">
                Fulfilment Progress
              </p>
              <FulfilmentBar percentage={pct} />
            </div>
          </div>

          {/* Dates */}
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-shelter-sage bg-shelter-white p-3.5">
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/60">
                <Clock className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                Created Date
              </p>
              <p className="mt-1 text-sm font-semibold text-shelter-charcoal">
                {formatShortDate(requirement.createdAt)}
              </p>
            </div>
            <div className="rounded-xl border border-shelter-sage bg-shelter-white p-3.5">
              <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/60">
                <CalendarDays className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                Needed By
              </p>
              <p className="mt-1 text-sm font-semibold text-shelter-charcoal">
                {formatShortDate(requirement.neededBy)}
              </p>
            </div>
          </div>

          {/* Notes */}
          <div className="space-y-2">
            <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.1em] text-shelter-charcoal/60">
              <FileText className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              Additional Notes
            </h3>
            <p className="rounded-xl border border-shelter-sage bg-shelter-cream/45 p-3.5 text-sm leading-relaxed text-shelter-charcoal/85">
              {requirement.notes || "No additional notes provided."}
            </p>
          </div>

          {/* Vertical Fulfilment Activity Timeline */}
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-[0.1em] text-shelter-charcoal/60">
              Fulfilment Activity Timeline
            </h3>
            <ol className="relative space-y-4 border-l-2 border-shelter-sage pl-5">
              {requirement.timeline.map((item, idx) => (
                <li key={item.id} className="relative">
                  <span
                    aria-hidden="true"
                    className={cn(
                      "absolute -left-[25px] top-1 h-2.5 w-2.5 rounded-full ring-4 ring-shelter-white",
                      idx === 0 ? "bg-shelter-forest" : "bg-shelter-amber"
                    )}
                  />
                  <p className="text-[11px] font-medium text-shelter-charcoal/55">
                    {item.timestamp}
                  </p>
                  <p className="mt-0.5 text-sm font-semibold text-shelter-charcoal">
                    {item.title}
                  </p>
                  <p className="mt-0.5 text-xs leading-relaxed text-shelter-charcoal/70">
                    {item.detail}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </div>

        {/* Footer actions */}
        <div className="flex shrink-0 items-center justify-between gap-2.5 border-t border-shelter-sage bg-shelter-white px-5 py-4 sm:px-6">
          <button
            type="button"
            onClick={() => onDelete(requirement)}
            className="inline-flex h-10 items-center gap-2 rounded-xl border border-[#DFB9B1] bg-[#F7ECEA] px-3.5 text-sm font-semibold text-[#7A3528] transition-colors hover:bg-[#EFDDD9]"
          >
            <Trash2 className="h-4 w-4" strokeWidth={1.75} />
            <span>Delete</span>
          </button>

          <div className="flex items-center gap-2">
            <SecondaryButton onClick={onClose}>Close</SecondaryButton>
            <PrimaryButton
              onClick={() => onEdit(requirement)}
              leftIcon={<Pencil className="h-4 w-4" strokeWidth={1.75} />}
            >
              Edit
            </PrimaryButton>
          </div>
        </div>
      </aside>
    </div>
  );
}
