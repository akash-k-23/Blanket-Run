import {
  Boxes,
  Check,
  Clock,
  CloudSnow,
  Eye,
  Gift,
  PackageOpen,
} from "lucide-react";
import type {
  PriorityCategory,
  PriorityFeedItem,
} from "../../data/priorityFeedDemoData";
import { StatusBadge } from "../ui/StatusBadge";
import { ReqUrgencyBadge } from "../requirements/RequirementsBadges";
import { cn } from "../ui/cn";

export interface PriorityFeedCardProps {
  item: PriorityFeedItem;
  onViewDetails: (item: PriorityFeedItem) => void;
  onToggleRead: (id: string) => void;
}

const categoryIconMap: Record<PriorityCategory, typeof PackageOpen> = {
  "Shelter Request": PackageOpen,
  "Incoming Donation": Gift,
  "Weather Alert": CloudSnow,
  "Inventory Update": Boxes,
};

/**
 * Individual priority event card with subtle unread accent bar,
 * metadata badges, View Details, and Mark as Read / Unread action.
 */
export function PriorityFeedCard({
  item,
  onViewDetails,
  onToggleRead,
}: PriorityFeedCardProps) {
  const Icon = categoryIconMap[item.category];

  return (
    <article
      className={cn(
        "flex h-full flex-col justify-between rounded-2xl border bg-shelter-white p-5 shadow-shelter-card transition-shadow duration-150 hover:shadow-shelter-dropdown",
        item.isRead
          ? "border-shelter-sage"
          : "border-shelter-amber/60 border-l-4 border-l-shelter-forest"
      )}
    >
      <div>
        {/* Top row: Icon + Event ID + Unread dot + Urgency */}
        <div className="flex flex-wrap items-start justify-between gap-2.5">
          <div className="flex items-center gap-3">
            <div
              className={cn(
                "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
                item.isRead
                  ? "bg-shelter-sage text-shelter-forest"
                  : "bg-shelter-forest text-shelter-amber"
              )}
              aria-hidden="true"
            >
              <Icon className="h-4 w-4" strokeWidth={1.85} />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs font-bold text-shelter-forest">
                  {item.id}
                </span>
                {!item.isRead && (
                  <span
                    className="inline-flex items-center gap-1 rounded-full bg-shelter-amber/20 px-2 py-0.5 text-[10px] font-bold text-shelter-charcoal"
                    aria-label="Unread update"
                  >
                    <span className="h-1.5 w-1.5 rounded-full bg-shelter-amber" />
                    Unread
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-[11px] font-medium text-shelter-charcoal/60">
                {item.category}
              </p>
            </div>
          </div>

          <ReqUrgencyBadge urgency={item.urgency} />
        </div>

        {/* Title & short description */}
        <h3 className="mt-4 text-base font-bold tracking-tight text-shelter-charcoal">
          {item.title}
        </h3>
        <p className="mt-1.5 text-sm leading-relaxed text-shelter-charcoal/70">
          {item.shortDescription}
        </p>

        {/* Related IDs & timestamp */}
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/60">
            <Clock
              className="h-3.5 w-3.5 text-shelter-forest"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <span>{item.dateLabel}</span>
          </span>

          {item.relatedRequirementId && (
            <StatusBadge tone="sage" size="sm">
              {item.relatedRequirementId}
            </StatusBadge>
          )}
          {item.relatedDonationId && (
            <StatusBadge tone="neutral" size="sm">
              {item.relatedDonationId}
            </StatusBadge>
          )}
        </div>
      </div>

      {/* Footer actions */}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-2.5 border-t border-shelter-sage pt-3.5">
        <button
          type="button"
          onClick={() => onToggleRead(item.id)}
          className={cn(
            "inline-flex h-9 items-center gap-1.5 rounded-xl border px-3 text-xs font-semibold transition-colors",
            "focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25",
            item.isRead
              ? "border-shelter-sage bg-shelter-cream/65 text-shelter-charcoal/70 hover:bg-shelter-sage/75"
              : "border-shelter-forest/25 bg-shelter-sage text-shelter-forest hover:bg-shelter-forest/10"
          )}
        >
          <Check className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />
          <span>{item.isRead ? "Mark as Unread" : "Mark as Read"}</span>
        </button>

        <button
          type="button"
          onClick={() => onViewDetails(item)}
          className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-shelter-forest bg-shelter-forest px-3.5 text-xs font-semibold text-shelter-white transition-colors hover:bg-shelter-forest-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/30"
        >
          <Eye className="h-3.5 w-3.5" strokeWidth={1.85} aria-hidden="true" />
          <span>View Details</span>
        </button>
      </div>
    </article>
  );
}
