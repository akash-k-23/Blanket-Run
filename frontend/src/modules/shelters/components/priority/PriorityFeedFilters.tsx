import { Search, X } from "lucide-react";
import type {
  PriorityCategory,
  PriorityUrgency,
} from "../../data/priorityFeedDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { SecondaryButton } from "../ui/SecondaryButton";
import { cn } from "../ui/cn";

export type PriorityCategoryTab = "all" | PriorityCategory;
export type PriorityReadFilter = "all" | "unread" | "read";
export type PrioritySortOption = "newest" | "oldest" | "highest_priority";

export interface PriorityFeedFiltersProps {
  activeTab: PriorityCategoryTab;
  onTabChange: (tab: PriorityCategoryTab) => void;
  counts: {
    all: number;
    shelterRequests: number;
    incomingDonations: number;
    weatherAlerts: number;
    inventoryUpdates: number;
  };
  searchQuery: string;
  onSearchChange: (value: string) => void;
  urgencyFilter: "all" | PriorityUrgency;
  onUrgencyChange: (value: "all" | PriorityUrgency) => void;
  readFilter: PriorityReadFilter;
  onReadFilterChange: (value: PriorityReadFilter) => void;
  sortBy: PrioritySortOption;
  onSortChange: (value: PrioritySortOption) => void;
  hasActiveFilters: boolean;
  onClearFilters: () => void;
}

const selectClasses =
  "h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/65 px-3 text-xs font-medium text-shelter-charcoal transition-colors focus:border-shelter-forest focus:bg-shelter-white focus:outline-none focus:ring-2 focus:ring-shelter-forest/20 sm:w-auto";

/**
 * Category tabs with live counts + search, urgency, read status, sort, and clear filters.
 */
export function PriorityFeedFilters({
  activeTab,
  onTabChange,
  counts,
  searchQuery,
  onSearchChange,
  urgencyFilter,
  onUrgencyChange,
  readFilter,
  onReadFilterChange,
  sortBy,
  onSortChange,
  hasActiveFilters,
  onClearFilters,
}: PriorityFeedFiltersProps) {
  const tabs: Array<{ id: PriorityCategoryTab; label: string; count: number }> = [
    { id: "all", label: "All Updates", count: counts.all },
    {
      id: "Shelter Request",
      label: "Shelter Requests",
      count: counts.shelterRequests,
    },
    {
      id: "Incoming Donation",
      label: "Incoming Donations",
      count: counts.incomingDonations,
    },
    {
      id: "Weather Alert",
      label: "Weather Alerts",
      count: counts.weatherAlerts,
    },
    {
      id: "Inventory Update",
      label: "Inventory Updates",
      count: counts.inventoryUpdates,
    },
  ];

  return (
    <div className="space-y-4">
      {/* Category tabs — locally scrollable on narrow mobile screens */}
      <div className="overflow-x-auto pb-1">
        <div
          role="tablist"
          aria-label="Filter priority updates by category"
          className="inline-flex min-w-max gap-1.5 rounded-2xl border border-shelter-sage bg-shelter-white p-1.5 shadow-shelter-sm"
        >
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => onTabChange(tab.id)}
                className={cn(
                  "inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors duration-150 sm:text-sm",
                  "focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/30",
                  isActive
                    ? "bg-shelter-forest text-shelter-white shadow-shelter-sm"
                    : "text-shelter-charcoal/70 hover:bg-shelter-sage/75 hover:text-shelter-charcoal"
                )}
              >
                <span className="whitespace-nowrap">{tab.label}</span>
                <span
                  className={cn(
                    "inline-flex min-w-[22px] items-center justify-center rounded-full px-1.5 py-0.5 text-[11px] font-bold tabular-nums",
                    isActive
                      ? "bg-shelter-white/20 text-shelter-white"
                      : "bg-shelter-sage text-shelter-forest"
                  )}
                >
                  {tab.count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Search, filter & sort bar */}
      <DashboardCard padding="sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative min-w-0 flex-1 lg:max-w-sm">
            <Search
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-shelter-charcoal/50"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search alerts, requests or donation IDs..."
              aria-label="Search alerts, requests or donation IDs"
              className="h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/65 pl-10 pr-3 text-sm text-shelter-charcoal placeholder:text-shelter-charcoal/45 transition-colors focus:border-shelter-forest focus:bg-shelter-white focus:outline-none focus:ring-2 focus:ring-shelter-forest/20"
            />
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:flex sm:flex-wrap sm:items-center">
            <select
              value={urgencyFilter}
              onChange={(e) =>
                onUrgencyChange(e.target.value as "all" | PriorityUrgency)
              }
              aria-label="Filter by urgency"
              className={selectClasses}
            >
              <option value="all">All Urgency</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <select
              value={readFilter}
              onChange={(e) =>
                onReadFilterChange(e.target.value as PriorityReadFilter)
              }
              aria-label="Filter by read status"
              className={selectClasses}
            >
              <option value="all">All Status</option>
              <option value="unread">Unread</option>
              <option value="read">Read</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) =>
                onSortChange(e.target.value as PrioritySortOption)
              }
              aria-label="Sort priority feed"
              className={selectClasses}
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="highest_priority">Highest Priority</option>
            </select>

            {hasActiveFilters && (
              <SecondaryButton
                size="sm"
                tone="sage"
                onClick={onClearFilters}
                leftIcon={<X className="h-3.5 w-3.5" strokeWidth={2} />}
                className="h-10"
              >
                Clear Filters
              </SecondaryButton>
            )}
          </div>
        </div>
      </DashboardCard>
    </div>
  );
}
