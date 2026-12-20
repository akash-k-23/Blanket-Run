import { useEffect, useMemo, useState } from "react";
import {
  CheckCheck,
  CheckCircle2,
  Clock,
  CloudSnow,
  Flame,
  Search,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  INITIAL_PRIORITY_FEED,
  PRIORITY_URGENCY_RANK,
  type PriorityFeedItem,
  type PriorityUrgency,
} from "../data/priorityFeedDemoData";
import { useAsyncWeatherQuery } from "../hooks";
import { getPriorityFeed } from "../services/shelterService";
import {
  formatMeasurement,
  formatUtcTimestamp,
} from "../services/weatherAdapters";
import {
  DashboardCard,
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  PrimaryButton,
  StatusBadge,
  UrgencyBadge,
} from "../components";
import { PrioritySummaryCards } from "../components/priority/PrioritySummaryCards";
import {
  PriorityFeedFilters,
  type PriorityCategoryTab,
  type PriorityReadFilter,
  type PrioritySortOption,
} from "../components/priority/PriorityFeedFilters";
import { PriorityFeedList } from "../components/priority/PriorityFeedList";
import { PriorityDetailsDrawer } from "../components/priority/PriorityDetailsDrawer";

export function PriorityFeedPage() {
  const { isAuthenticated, token } = useAuth();
  // Live API mode activates only when genuine authentication state is present.
  // While Member 1's auth remains a stub, Demo Mode runs safely with zero requests.
  const isLiveMode = isAuthenticated && Boolean(token);

  const [liveSearch, setLiveSearch] = useState("");
  const [liveCity, setLiveCity] = useState("");
  const [liveColdNightOnly, setLiveColdNightOnly] = useState(false);
  const [liveLimit, setLiveLimit] = useState<number>(50);

  const livePriorityQuery = useAsyncWeatherQuery(
    isLiveMode,
    (signal) =>
      getPriorityFeed(
        {
          city: liveCity.trim() || undefined,
          cold_night_only: liveColdNightOnly,
          limit: liveLimit,
        },
        { signal }
      ),
    `priority:${liveCity.trim()}:${liveColdNightOnly}:${liveLimit}`
  );

  const [items, setItems] = useState<PriorityFeedItem[]>(INITIAL_PRIORITY_FEED);
  const [activeTab, setActiveTab] = useState<PriorityCategoryTab>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | PriorityUrgency>(
    "all"
  );
  const [readFilter, setReadFilter] = useState<PriorityReadFilter>("all");
  const [sortBy, setSortBy] = useState<PrioritySortOption>("newest");
  const [selectedItemId, setSelectedItemId] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!toastMessage) return;
    const timer = window.setTimeout(() => setToastMessage(null), 3200);
    return () => window.clearTimeout(timer);
  }, [toastMessage]);

  const unreadCount = useMemo(
    () => items.filter((i) => !i.isRead).length,
    [items]
  );
  const criticalCount = useMemo(
    () => items.filter((i) => i.urgency === "critical").length,
    [items]
  );

  const selectedItem = useMemo(
    () => items.find((i) => i.id === selectedItemId) ?? null,
    [items, selectedItemId]
  );

  const tabCounts = useMemo(
    () => ({
      all: items.length,
      shelterRequests: items.filter((i) => i.category === "Shelter Request")
        .length,
      incomingDonations: items.filter(
        (i) => i.category === "Incoming Donation"
      ).length,
      weatherAlerts: items.filter((i) => i.category === "Weather Alert").length,
      inventoryUpdates: items.filter((i) => i.category === "Inventory Update")
        .length,
    }),
    [items]
  );

  const hasActiveFilters =
    activeTab !== "all" ||
    searchQuery.trim() !== "" ||
    urgencyFilter !== "all" ||
    readFilter !== "all" ||
    sortBy !== "newest";

  const filteredItems = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    const matches = items.filter((item) => {
      if (activeTab !== "all" && item.category !== activeTab) return false;
      if (urgencyFilter !== "all" && item.urgency !== urgencyFilter) {
        return false;
      }
      if (readFilter === "unread" && item.isRead) return false;
      if (readFilter === "read" && !item.isRead) return false;
      if (query) {
        const haystack = [
          item.id,
          item.title,
          item.shortDescription,
          item.category,
          item.relatedRequirementId ?? "",
          item.relatedDonationId ?? "",
        ]
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(query)) return false;
      }
      return true;
    });

    return [...matches].sort((a, b) => {
      switch (sortBy) {
        case "oldest":
          return a.createdAt.localeCompare(b.createdAt);
        case "highest_priority":
          return (
            PRIORITY_URGENCY_RANK[b.urgency] -
              PRIORITY_URGENCY_RANK[a.urgency] ||
            b.createdAt.localeCompare(a.createdAt)
          );
        case "newest":
        default:
          return b.createdAt.localeCompare(a.createdAt);
      }
    });
  }, [items, activeTab, searchQuery, urgencyFilter, readFilter, sortBy]);

  const handleClearFilters = () => {
    setActiveTab("all");
    setSearchQuery("");
    setUrgencyFilter("all");
    setReadFilter("all");
    setSortBy("newest");
  };

  const handleToggleRead = (id: string) => {
    setItems((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, isRead: !item.isRead } : item
      )
    );
  };

  const handleMarkAllRead = () => {
    setItems((prev) => prev.map((item) => ({ ...item, isRead: true })));
    setToastMessage("All priority updates marked as read.");
  };

  const filteredLiveItems = useMemo(() => {
    const source = livePriorityQuery.data?.items ?? [];
    const needle = liveSearch.trim().toLowerCase();
    if (!needle) return source;
    return source.filter((item) =>
      `${item.shelter_id} ${item.city ?? ""} ${item.urgency_level}`
        .toLowerCase()
        .includes(needle)
    );
  }, [livePriorityQuery.data, liveSearch]);

  if (isLiveMode) {
    const isInitialLoading =
      livePriorityQuery.isLoading && !livePriorityQuery.data;
    const headerBadge =
      isInitialLoading ? (
        <StatusBadge tone="neutral" size="md">
          Syncing
        </StatusBadge>
      ) : livePriorityQuery.isError && !livePriorityQuery.data ? (
        <StatusBadge tone="neutral" size="md">
          Unavailable
        </StatusBadge>
      ) : (
        <StatusBadge tone="forest" size="md" dot>
          Authenticated API
        </StatusBadge>
      );

    return (
      <div className="space-y-6 sm:space-y-7">
        <PageHeader
          eyebrow="Urgency Ranking"
          title="Priority Feed"
          description="Shelter urgency rankings derived strictly from Member 3 requirements and weather records."
          badge={headerBadge}
        />

        <p className="rounded-xl border border-shelter-sage bg-shelter-sage/45 px-4 py-2.5 text-xs text-shelter-charcoal/80">
          Live API view displays shelter urgency rankings from{" "}
          <span className="font-mono">GET /api/v1/shelters/priority</span>.
          Donation, inventory, and reservation events belong to Member 2/4 modules
          and are not fabricated here.
        </p>

        <DashboardCard padding="md">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="relative block">
              <span className="sr-only">Search ranked shelters</span>
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-shelter-charcoal/45"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <input
                type="search"
                value={liveSearch}
                onChange={(e) => setLiveSearch(e.target.value)}
                placeholder="Search shelter ID or city..."
                className="h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/50 pl-9 pr-3 text-sm text-shelter-charcoal placeholder:text-shelter-charcoal/45 focus:border-shelter-forest focus:outline-none focus:ring-2 focus:ring-shelter-forest/20"
              />
            </label>

            <input
              type="text"
              value={liveCity}
              onChange={(e) => setLiveCity(e.target.value)}
              placeholder="Filter by city (optional)"
              aria-label="Filter by city"
              className="h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/50 px-3 text-sm text-shelter-charcoal placeholder:text-shelter-charcoal/45 focus:border-shelter-forest focus:outline-none focus:ring-2 focus:ring-shelter-forest/20"
            />

            <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border border-shelter-sage bg-shelter-cream/50 px-3 text-xs font-semibold text-shelter-charcoal">
              <input
                type="checkbox"
                checked={liveColdNightOnly}
                onChange={(e) => setLiveColdNightOnly(e.target.checked)}
                className="h-4 w-4 accent-[#173F35]"
              />
              <CloudSnow className="h-4 w-4 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              <span>Cold-Night Only</span>
            </label>

            <select
              value={liveLimit}
              onChange={(e) => setLiveLimit(Number(e.target.value))}
              aria-label="Result limit"
              className="h-10 w-full rounded-xl border border-shelter-sage bg-shelter-cream/50 px-3 text-sm text-shelter-charcoal focus:border-shelter-forest focus:outline-none focus:ring-2 focus:ring-shelter-forest/20"
            >
              <option value={10}>Limit: 10</option>
              <option value={25}>Limit: 25</option>
              <option value={50}>Limit: 50</option>
              <option value={100}>Limit: 100</option>
            </select>
          </div>
        </DashboardCard>

        {livePriorityQuery.isError && livePriorityQuery.error && (
          <ErrorBanner
            title="Unable to load priority feed"
            message={livePriorityQuery.error.message}
            errorCode={livePriorityQuery.error.errorCode}
            isRetrying={livePriorityQuery.isLoading}
            onRetry={livePriorityQuery.retry}
          />
        )}

        {isInitialLoading ? (
          <LoadingState
            label="Loading shelter priority rankings..."
            description="Fetching urgency-ranked shelters from the API."
          />
        ) : filteredLiveItems.length === 0 ? (
          <EmptyState
            icon={<Flame className="h-5 w-5" strokeWidth={1.75} />}
            title="No ranked shelters found"
            description="No active shelter priority entries matched the current filters."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {filteredLiveItems.map((entry) => (
              <DashboardCard
                key={entry.shelter_id}
                padding="lg"
                title={entry.shelter_id}
                description={entry.city ?? "City unavailable"}
                action={<UrgencyBadge level={entry.urgency_level} size="sm" />}
              >
                <div className="space-y-3 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge tone="forest">
                      Score: {entry.urgency_score.toFixed(1)}
                    </StatusBadge>
                    {entry.is_cold_night_triggered && (
                      <StatusBadge tone="amber" dot>
                        Cold-Night Triggered
                      </StatusBadge>
                    )}
                    {entry.is_weather_stale && (
                      <StatusBadge tone="amber" dot>
                        Stale Weather
                      </StatusBadge>
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                    <div className="rounded-xl border border-shelter-sage bg-shelter-cream/60 p-2.5">
                      <p className="text-[11px] text-shelter-charcoal/60">Active Reqs</p>
                      <p className="mt-0.5 text-sm font-bold text-shelter-charcoal">
                        {entry.active_requirements_count}
                      </p>
                    </div>
                    <div className="rounded-xl border border-shelter-sage bg-shelter-cream/60 p-2.5">
                      <p className="text-[11px] text-shelter-charcoal/60">Remaining</p>
                      <p className="mt-0.5 text-sm font-bold text-shelter-charcoal">
                        {entry.total_quantity_remaining}
                      </p>
                    </div>
                    <div className="rounded-xl border border-shelter-sage bg-shelter-cream/60 p-2.5">
                      <p className="text-[11px] text-shelter-charcoal/60">Forecast Low</p>
                      <p className="mt-0.5 text-sm font-bold text-shelter-forest">
                        {formatMeasurement(entry.min_forecast_temp_c, "°C")}
                      </p>
                    </div>
                    <div className="rounded-xl border border-shelter-sage bg-shelter-cream/60 p-2.5">
                      <p className="text-[11px] text-shelter-charcoal/60">Fulfilled</p>
                      <p className="mt-0.5 text-sm font-bold text-shelter-charcoal">
                        {entry.total_quantity_fulfilled}/{entry.total_quantity_needed}
                      </p>
                    </div>
                  </div>
                  <p className="text-[11px] text-shelter-charcoal/60">
                    Weather Updated: {formatUtcTimestamp(entry.weather_updated_at)}
                  </p>
                </div>
              </DashboardCard>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6 sm:space-y-7">
      {/* 1. Page Header with live counts & Mark All as Read */}
      <PageHeader
        eyebrow="Urgency Ranking"
        title="Priority Feed"
        description="Stay updated on urgent shelter requirements, incoming donations and winter resource alerts."
        badge={<StatusBadge tone="neutral" size="md">Demo Data</StatusBadge>}
        actions={
          <PrimaryButton
            disabled={unreadCount === 0}
            onClick={handleMarkAllRead}
            leftIcon={<CheckCheck className="h-4 w-4" strokeWidth={2} />}
          >
            Mark All as Read
          </PrimaryButton>
        }
      />

      {/* Compact status strip: Total / Unread / Critical / Last Updated */}
      <div className="flex flex-wrap items-center gap-2.5">
        <StatusBadge tone="sage" size="md">
          Total Alerts: {items.length}
        </StatusBadge>
        <StatusBadge tone={unreadCount > 0 ? "amber" : "neutral"} size="md" dot>
          Unread Alerts: {unreadCount}
        </StatusBadge>
        <StatusBadge tone="solid-forest" size="md" dot>
          Critical Alerts: {criticalCount}
        </StatusBadge>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-shelter-sage bg-shelter-white px-3 py-1 text-xs font-medium text-shelter-charcoal/70">
          <Clock
            className="h-3.5 w-3.5 text-shelter-forest"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          Last Updated: Dec 20, 2026 · 08:45 AM
        </span>
      </div>

      {/* 2. Priority Summary Cards (Critical 3, High 5, Medium 4, Low 2) */}
      <PrioritySummaryCards items={items} />

      {/* 3 & 4. Category Tabs + Search & Filters */}
      <PriorityFeedFilters
        activeTab={activeTab}
        onTabChange={setActiveTab}
        counts={tabCounts}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        urgencyFilter={urgencyFilter}
        onUrgencyChange={setUrgencyFilter}
        readFilter={readFilter}
        onReadFilterChange={setReadFilter}
        sortBy={sortBy}
        onSortChange={setSortBy}
        hasActiveFilters={hasActiveFilters}
        onClearFilters={handleClearFilters}
      />

      {/* 5 & 9. Priority Feed List / Empty State */}
      <PriorityFeedList
        items={filteredItems}
        totalCount={items.length}
        hasActiveFilters={hasActiveFilters}
        onClearFilters={handleClearFilters}
        onViewDetails={(item) => setSelectedItemId(item.id)}
        onToggleRead={handleToggleRead}
      />

      {/* 7. Details Drawer */}
      <PriorityDetailsDrawer
        item={selectedItem}
        onClose={() => setSelectedItemId(null)}
        onToggleRead={handleToggleRead}
      />

      {/* Success Toast */}
      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed bottom-20 right-4 z-[70] flex max-w-sm items-center gap-3 rounded-xl border border-shelter-forest bg-shelter-forest px-4 py-3 text-sm font-medium text-shelter-white shadow-shelter-dropdown md:bottom-6 md:right-6"
        >
          <CheckCircle2
            className="h-4 w-4 shrink-0 text-shelter-amber"
            strokeWidth={2}
            aria-hidden="true"
          />
          <span className="flex-1">{toastMessage}</span>
          <button
            type="button"
            onClick={() => setToastMessage(null)}
            aria-label="Dismiss notification"
            className="rounded-lg p-1 text-shelter-sage/80 transition-colors hover:bg-shelter-white/10 hover:text-shelter-white"
          >
            <X className="h-3.5 w-3.5" strokeWidth={2} />
          </button>
        </div>
      )}
    </div>
  );
}
