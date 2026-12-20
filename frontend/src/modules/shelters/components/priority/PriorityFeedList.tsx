import { Flame } from "lucide-react";
import type { PriorityFeedItem } from "../../data/priorityFeedDemoData";
import { EmptyState } from "../ui/EmptyState";
import { SecondaryButton } from "../ui/SecondaryButton";
import { PriorityFeedCard } from "./PriorityFeedCard";

export interface PriorityFeedListProps {
  items: PriorityFeedItem[];
  totalCount: number;
  hasActiveFilters: boolean;
  onClearFilters: () => void;
  onViewDetails: (item: PriorityFeedItem) => void;
  onToggleRead: (id: string) => void;
}

/**
 * Responsive grid rendering PriorityFeedCards (2 columns on desktop, 1 on mobile)
 * or the EmptyState when filters yield no results.
 */
export function PriorityFeedList({
  items,
  totalCount,
  hasActiveFilters,
  onClearFilters,
  onViewDetails,
  onToggleRead,
}: PriorityFeedListProps) {
  if (items.length === 0) {
    return (
      <EmptyState
        icon={<Flame className="h-5 w-5" strokeWidth={1.75} />}
        title="No updates found."
        description="Try changing your filters or search terms."
        action={
          hasActiveFilters ? (
            <SecondaryButton onClick={onClearFilters}>
              Clear Filters
            </SecondaryButton>
          ) : undefined
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-xs text-shelter-charcoal/65">
        <span>
          Showing{" "}
          <strong className="font-semibold text-shelter-charcoal">
            {items.length}
          </strong>{" "}
          of{" "}
          <strong className="font-semibold text-shelter-charcoal">
            {totalCount}
          </strong>{" "}
          updates
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {items.map((item) => (
          <PriorityFeedCard
            key={item.id}
            item={item}
            onViewDetails={onViewDetails}
            onToggleRead={onToggleRead}
          />
        ))}
      </div>
    </div>
  );
}
