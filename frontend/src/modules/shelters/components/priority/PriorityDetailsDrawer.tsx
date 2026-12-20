import { useEffect } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Boxes,
  Check,
  Clock,
  CloudSnow,
  Gift,
  PackageOpen,
  Tag,
  X,
} from "lucide-react";
import type {
  PriorityCategory,
  PriorityFeedItem,
} from "../../data/priorityFeedDemoData";
import { buttonClasses } from "../ui/Button";
import { SecondaryButton } from "../ui/SecondaryButton";
import { StatusBadge } from "../ui/StatusBadge";
import { ReqUrgencyBadge } from "../requirements/RequirementsBadges";
import { cn } from "../ui/cn";

export interface PriorityDetailsDrawerProps {
  item: PriorityFeedItem | null;
  onClose: () => void;
  onToggleRead: (id: string) => void;
}

const categoryIconMap: Record<PriorityCategory, typeof PackageOpen> = {
  "Shelter Request": PackageOpen,
  "Incoming Donation": Gift,
  "Weather Alert": CloudSnow,
  "Inventory Update": Boxes,
};

/**
 * Right-side drawer on desktop (`md+`) and bottom-sheet panel on mobile (`<md`).
 */
export function PriorityDetailsDrawer({
  item,
  onClose,
  onToggleRead,
}: PriorityDetailsDrawerProps) {
  useEffect(() => {
    if (!item) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [item, onClose]);

  if (!item) return null;

  const Icon = categoryIconMap[item.category];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="priority-details-title"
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
                item.isRead
                  ? "bg-shelter-sage text-shelter-forest"
                  : "bg-shelter-forest text-shelter-amber"
              )}
              aria-hidden="true"
            >
              <Icon className="h-5 w-5" strokeWidth={1.85} />
            </div>
            <div className="min-w-0">
              <p className="font-mono text-xs font-bold text-shelter-forest">
                {item.id}
              </p>
              <h2
                id="priority-details-title"
                className="truncate text-lg font-bold tracking-tight text-shelter-charcoal"
              >
                {item.title}
              </h2>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close details drawer"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-shelter-charcoal/60 transition-colors hover:bg-shelter-sage hover:text-shelter-charcoal"
          >
            <X className="h-4 w-4" strokeWidth={1.85} />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-5 py-5 sm:px-6">
          <div className="flex flex-wrap items-center gap-2">
            <ReqUrgencyBadge urgency={item.urgency} size="md" />
            <StatusBadge tone={item.isRead ? "neutral" : "amber-soft"} size="md" dot>
              {item.isRead ? "Read" : "Unread"}
            </StatusBadge>
            <StatusBadge tone="sage" size="md">
              {item.category}
            </StatusBadge>
          </div>

          {/* Full Description */}
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-[0.1em] text-shelter-charcoal/60">
              Full Details
            </h3>
            <p className="rounded-2xl border border-shelter-sage bg-shelter-cream/55 p-4 text-sm leading-relaxed text-shelter-charcoal/85">
              {item.fullDescription}
            </p>
          </div>

          {/* Metadata rows */}
          <dl className="space-y-2.5">
            <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-white px-4 py-3 text-xs">
              <dt className="inline-flex items-center gap-2 font-medium text-shelter-charcoal/65">
                <Clock className="h-4 w-4 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                Created Date
              </dt>
              <dd className="font-semibold text-shelter-charcoal">
                {item.dateLabel}
              </dd>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-white px-4 py-3 text-xs">
              <dt className="inline-flex items-center gap-2 font-medium text-shelter-charcoal/65">
                <Tag className="h-4 w-4 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
                Event Category
              </dt>
              <dd className="font-semibold text-shelter-charcoal">
                {item.category}
              </dd>
            </div>

            {item.relatedRequirementId && (
              <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-white px-4 py-3 text-xs">
                <dt className="font-medium text-shelter-charcoal/65">
                  Related Requirement
                </dt>
                <dd className="font-mono font-bold text-shelter-forest">
                  {item.relatedRequirementId}
                </dd>
              </div>
            )}

            {item.relatedDonationId && (
              <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-white px-4 py-3 text-xs">
                <dt className="font-medium text-shelter-charcoal/65">
                  Related Donation
                </dt>
                <dd className="font-mono font-bold text-shelter-forest">
                  {item.relatedDonationId}
                </dd>
              </div>
            )}
          </dl>

          {/* Working contextual navigation link */}
          <div className="rounded-2xl border border-shelter-forest/20 bg-shelter-sage/60 p-4">
            <p className="text-xs font-medium text-shelter-charcoal/75">
              Continue reviewing this update in the related workspace view:
            </p>
            <Link
              to={item.targetRoute}
              onClick={onClose}
              className={buttonClasses({
                variant: "primary",
                size: "sm",
                className: "mt-3",
              })}
            >
              <span>{item.targetLabel}</span>
              <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.85} aria-hidden="true" />
            </Link>
          </div>
        </div>

        {/* Footer */}
        <div className="flex shrink-0 items-center justify-between gap-2.5 border-t border-shelter-sage bg-shelter-white px-5 py-4 sm:px-6">
          <SecondaryButton
            size="sm"
            tone="sage"
            onClick={() => onToggleRead(item.id)}
            leftIcon={<Check className="h-3.5 w-3.5" strokeWidth={2} />}
          >
            {item.isRead ? "Mark as Unread" : "Mark as Read"}
          </SecondaryButton>

          <SecondaryButton onClick={onClose}>Close</SecondaryButton>
        </div>
      </aside>
    </div>
  );
}
