import { useEffect, useRef, useState } from "react";
import {
  Eye,
  Layers,
  MoreHorizontal,
  Pencil,
  Shirt,
  Trash2,
} from "lucide-react";
import {
  formatShortDate,
  getFulfilmentPct,
  getRemainingQty,
  type ManagedRequirement,
} from "../../data/requirementsDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import {
  FulfilmentBar,
  ReqStatusBadge,
  ReqUrgencyBadge,
} from "./RequirementsBadges";
import { cn } from "../ui/cn";

export interface RequirementsTableProps {
  requirements: ManagedRequirement[];
  onViewDetails: (req: ManagedRequirement) => void;
  onEdit: (req: ManagedRequirement) => void;
  onDelete: (req: ManagedRequirement) => void;
}

function RowActionsMenu({
  requirement,
  openUpward,
  onViewDetails,
  onEdit,
  onDelete,
}: {
  requirement: ManagedRequirement;
  openUpward: boolean;
  onViewDetails: (req: ManagedRequirement) => void;
  onEdit: (req: ManagedRequirement) => void;
  onDelete: (req: ManagedRequirement) => void;
}) {
  const [open, setOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    const handleOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };

    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={menuRef} className="relative inline-flex justify-end">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`Actions for ${requirement.id}`}
        className={cn(
          "flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-shelter-charcoal/70 transition-colors",
          "hover:border-shelter-sage hover:bg-shelter-cream hover:text-shelter-charcoal",
          "focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25",
          open && "border-shelter-sage bg-shelter-cream text-shelter-charcoal"
        )}
      >
        <MoreHorizontal className="h-4 w-4" strokeWidth={1.9} />
      </button>

      {open && (
        <div
          role="menu"
          className={cn(
            "absolute right-0 z-30 w-44 rounded-xl border border-shelter-sage bg-shelter-white p-1.5 shadow-shelter-dropdown",
            openUpward ? "bottom-full mb-1.5" : "top-full mt-1.5"
          )}
        >
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false);
              onViewDetails(requirement);
            }}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-shelter-charcoal transition-colors hover:bg-shelter-cream"
          >
            <Eye className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.85} />
            <span>View Details</span>
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false);
              onEdit(requirement);
            }}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-shelter-charcoal transition-colors hover:bg-shelter-cream"
          >
            <Pencil className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.85} />
            <span>Edit</span>
          </button>
          <div className="my-1 border-t border-shelter-sage" />
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false);
              onDelete(requirement);
            }}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-semibold text-[#7A3528] transition-colors hover:bg-[#F7ECEA]"
          >
            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.85} />
            <span>Delete</span>
          </button>
        </div>
      )}
    </div>
  );
}

/**
 * Full-width desktop/tablet requirements data table with visual fulfilment bars
 * and per-row action menus.
 */
export function RequirementsTable({
  requirements,
  onViewDetails,
  onEdit,
  onDelete,
}: RequirementsTableProps) {
  return (
    <DashboardCard padding="none" className="hidden overflow-visible lg:block">
      <div className="overflow-x-auto xl:overflow-visible">
        <table className="w-full min-w-[940px] border-collapse text-left">
          <thead>
            <tr className="border-b border-shelter-sage bg-shelter-cream/55 text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/60">
              <th className="py-3.5 pl-6 pr-3">Requirement ID</th>
              <th className="px-3 py-3.5">Item Type</th>
              <th className="px-3 py-3.5 text-right">Required</th>
              <th className="px-3 py-3.5 text-right">Fulfilled</th>
              <th className="px-3 py-3.5">Remaining &amp; Progress</th>
              <th className="px-3 py-3.5">Needed By</th>
              <th className="px-3 py-3.5">Urgency</th>
              <th className="px-3 py-3.5">Status</th>
              <th className="py-3.5 pl-3 pr-6 text-right">Actions</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-shelter-sage text-sm">
            {requirements.map((req, idx) => {
              const remaining = getRemainingQty(req);
              const pct = getFulfilmentPct(req);
              const Icon = req.itemType === "Blankets" ? Layers : Shirt;
              const openUpward =
                requirements.length > 2 && idx >= requirements.length - 2;

              return (
                <tr
                  key={req.id}
                  className="transition-colors duration-100 hover:bg-shelter-cream/55"
                >
                  <td className="whitespace-nowrap py-4 pl-6 pr-3">
                    <button
                      type="button"
                      onClick={() => onViewDetails(req)}
                      className="font-mono text-xs font-bold text-shelter-forest hover:underline focus:outline-none focus-visible:underline"
                    >
                      {req.id}
                    </button>
                  </td>

                  <td className="whitespace-nowrap px-3 py-4">
                    <div className="flex items-center gap-2.5">
                      <span
                        className={cn(
                          "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
                          req.itemType === "Blankets"
                            ? "bg-shelter-sage text-shelter-forest"
                            : "bg-shelter-amber/20 text-shelter-charcoal"
                        )}
                        aria-hidden="true"
                      >
                        <Icon className="h-4 w-4" strokeWidth={1.75} />
                      </span>
                      <span className="font-semibold text-shelter-charcoal">
                        {req.itemType}
                      </span>
                    </div>
                  </td>

                  <td className="whitespace-nowrap px-3 py-4 text-right font-semibold tabular-nums text-shelter-charcoal">
                    {req.requiredQty}
                  </td>

                  <td className="whitespace-nowrap px-3 py-4 text-right font-semibold tabular-nums text-shelter-forest">
                    {req.fulfilledQty}
                  </td>

                  <td className="min-w-[168px] px-3 py-4">
                    <div className="space-y-1">
                      <span className="block text-xs font-medium tabular-nums text-shelter-charcoal/70">
                        {remaining} remaining
                      </span>
                      <FulfilmentBar percentage={pct} compact />
                    </div>
                  </td>

                  <td className="whitespace-nowrap px-3 py-4 text-xs font-medium text-shelter-charcoal/75">
                    {formatShortDate(req.neededBy)}
                  </td>

                  <td className="whitespace-nowrap px-3 py-4">
                    <ReqUrgencyBadge urgency={req.urgency} />
                  </td>

                  <td className="whitespace-nowrap px-3 py-4">
                    <ReqStatusBadge status={req.status} />
                  </td>

                  <td className="whitespace-nowrap py-4 pl-3 pr-6 text-right">
                    <RowActionsMenu
                      requirement={req}
                      openUpward={openUpward}
                      onViewDetails={onViewDetails}
                      onEdit={onEdit}
                      onDelete={onDelete}
                    />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </DashboardCard>
  );
}
