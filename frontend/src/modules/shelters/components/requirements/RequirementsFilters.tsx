import { Search, X } from "lucide-react";
import type {
  ManagedRequirementStatus,
  RequirementUrgency,
} from "../../data/requirementsDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { SecondaryButton } from "../ui/SecondaryButton";
import { cn } from "../ui/cn";

export type CategoryTab = "all" | "Blankets" | "Jackets";
export type SortOption =
  | "newest"
  | "oldest"
  | "highest_urgency"
  | "lowest_urgency";

export interface RequirementsFiltersProps {
  activeTab: CategoryTab;
  onTabChange: (tab: CategoryTab) => void;
  counts: { all: number; blankets: number; jackets: number };
  searchQuery: string;
  onSearchChange: (value: string) => void;
  urgencyFilter: "all" | RequirementUrgency;
  onUrgencyChange: (value: "all" | RequirementUrgency) => void;
  statusFilter: "all" | ManagedRequirementStatus;
  onStatusChange: (value: "all" | ManagedRequirementStatus) => void;
  sortBy: SortOption;
  onSortChange: (value: SortOption) => void;
  hasActiveFilters: boolean;
  onClearFilters: () => void;
}

const selectClasses =
  "h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/65 px-3 text-xs font-medium text-shelter-charcoal transition-colors focus:border-shelter-forest focus:bg-shelter-white focus:outline-none focus:ring-2 focus:ring-shelter-forest/20 sm:w-auto";

/**
 * Segmented category tabs + search, urgency, status, sort, and clear-filters toolbar.
 */
export function RequirementsFilters({
  activeTab,
  onTabChange,
  counts,
  searchQuery,
  onSearchChange,
  urgencyFilter,
  onUrgencyChange,
  statusFilter,
  onStatusChange,
  sortBy,
  onSortChange,
  hasActiveFilters,
  onClearFilters,
}: RequirementsFiltersProps) {
  const tabs: Array<{ id: CategoryTab; label: string; count: number }> = [
    { id: "all", label: "All Requirements", count: counts.all },
    { id: "Blankets", label: "Blankets", count: counts.blankets },
    { id: "Jackets", label: "Jackets", count: counts.jackets },
  ];

  return (
    <div className="space-y-4">
      {/* Segmented category tabs */}
      <div
        role="tablist"
        aria-label="Filter requirements by category"
        className="inline-flex w-full flex-wrap gap-1.5 rounded-2xl border border-shelter-sage bg-shelter-white p-1.5 shadow-shelter-sm sm:w-auto"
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
                "inline-flex flex-1 items-center justify-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition-colors duration-150 sm:flex-none sm:text-sm",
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

      {/* Search, filter & sort toolbar */}
      <DashboardCard padding="sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Search input */}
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
              placeholder="Search by requirement ID or item..."
              aria-label="Search by requirement ID or item"
              className="h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/65 pl-10 pr-3 text-sm text-shelter-charcoal placeholder:text-shelter-charcoal/45 transition-colors focus:border-shelter-forest focus:bg-shelter-white focus:outline-none focus:ring-2 focus:ring-shelter-forest/20"
            />
          </div>

          {/* Dropdown filters + clear */}
          <div className="grid grid-cols-1 gap-2.5 sm:flex sm:flex-wrap sm:items-center">
            <select
              value={urgencyFilter}
              onChange={(e) =>
                onUrgencyChange(e.target.value as "all" | RequirementUrgency)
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
              value={statusFilter}
              onChange={(e) =>
                onStatusChange(
                  e.target.value as "all" | ManagedRequirementStatus
                )
              }
              aria-label="Filter by status"
              className={selectClasses}
            >
              <option value="all">All Status</option>
              <option value="open">Open</option>
              <option value="partially_fulfilled">Partially Fulfilled</option>
              <option value="fulfilled">Fulfilled</option>
              <option value="expired">Expired</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => onSortChange(e.target.value as SortOption)}
              aria-label="Sort requirements"
              className={selectClasses}
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="highest_urgency">Highest Urgency</option>
              <option value="lowest_urgency">Lowest Urgency</option>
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
