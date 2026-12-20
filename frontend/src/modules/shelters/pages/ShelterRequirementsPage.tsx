import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, PackageOpen, Plus, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  deriveRequirementStatus,
  formatShortDate,
  generateNextRequirementId,
  INITIAL_DEMO_REQUIREMENTS,
  URGENCY_RANK,
  type ManagedRequirement,
  type ManagedRequirementStatus,
  type RequirementUrgency,
} from "../data/requirementsDemoData";
import { useAsyncWeatherQuery } from "../hooks";
import {
  closeRequirement,
  createRequirement,
  listRequirements,
  normalizeShelterApiError,
  updateRequirement,
} from "../services/shelterService";
import {
  mapRequirementResponseToManaged,
  mapUiItemLabelToCategory,
} from "../services/weatherAdapters";
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  StatusBadge,
} from "../components";
import { RequirementsStats } from "../components/requirements/RequirementsStats";
import {
  RequirementsFilters,
  type CategoryTab,
  type SortOption,
} from "../components/requirements/RequirementsFilters";
import { RequirementsTable } from "../components/requirements/RequirementsTable";
import { RequirementCard } from "../components/requirements/RequirementCard";
import {
  CreateRequirementModal,
  type CreateRequirementPayload,
} from "../components/requirements/CreateRequirementModal";
import {
  EditRequirementModal,
  type EditRequirementPayload,
} from "../components/requirements/EditRequirementModal";
import { RequirementDetailsDrawer } from "../components/requirements/RequirementDetailsDrawer";
import { DeleteRequirementDialog } from "../components/requirements/DeleteRequirementDialog";

function formatNowTimestamp(): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date());
}

function getTodayIso(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function ShelterRequirementsPage() {
  const { isAuthenticated, token } = useAuth();
  // Live API mode activates only when genuine authentication state is present.
  // While Member 1's auth remains a stub, Demo Mode runs safely with zero requests.
  const isLiveMode = isAuthenticated && Boolean(token);

  const liveRequirementsQuery = useAsyncWeatherQuery(
    isLiveMode,
    (signal) => listRequirements(undefined, { signal }),
    "me:requirements"
  );

  const [demoRequirements, setDemoRequirements] = useState<ManagedRequirement[]>(
    INITIAL_DEMO_REQUIREMENTS
  );
  const [mutationError, setMutationError] = useState<{
    title: string;
    message: string;
    errorCode?: string | null;
  } | null>(null);
  const [isMutating, setIsMutating] = useState(false);

  const requirements = useMemo<ManagedRequirement[]>(() => {
    if (isLiveMode) {
      return (liveRequirementsQuery.data ?? []).map(mapRequirementResponseToManaged);
    }
    return demoRequirements;
  }, [isLiveMode, liveRequirementsQuery.data, demoRequirements]);
  const [activeTab, setActiveTab] = useState<CategoryTab>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [urgencyFilter, setUrgencyFilter] = useState<
    "all" | RequirementUrgency
  >("all");
  const [statusFilter, setStatusFilter] = useState<
    "all" | ManagedRequirementStatus
  >("all");
  const [sortBy, setSortBy] = useState<SortOption>("newest");

  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [selectedForDetails, setSelectedForDetails] =
    useState<ManagedRequirement | null>(null);
  const [selectedForEdit, setSelectedForEdit] =
    useState<ManagedRequirement | null>(null);
  const [selectedForDelete, setSelectedForDelete] =
    useState<ManagedRequirement | null>(null);

  const [toastMessage, setToastMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!toastMessage) return;
    const timer = window.setTimeout(() => setToastMessage(null), 3500);
    return () => window.clearTimeout(timer);
  }, [toastMessage]);

  const tabCounts = useMemo(
    () => ({
      all: requirements.length,
      blankets: requirements.filter((r) => r.itemType === "Blankets").length,
      jackets: requirements.filter((r) => r.itemType === "Jackets").length,
    }),
    [requirements]
  );

  const hasActiveFilters =
    activeTab !== "all" ||
    searchQuery.trim() !== "" ||
    urgencyFilter !== "all" ||
    statusFilter !== "all" ||
    sortBy !== "newest";

  const filteredRequirements = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    const matches = requirements.filter((req) => {
      if (activeTab !== "all" && req.itemType !== activeTab) return false;
      if (urgencyFilter !== "all" && req.urgency !== urgencyFilter) return false;
      if (statusFilter !== "all" && req.status !== statusFilter) return false;
      if (query) {
        const haystack = `${req.id} ${req.itemType} ${req.notes}`.toLowerCase();
        if (!haystack.includes(query)) return false;
      }
      return true;
    });

    return [...matches].sort((a, b) => {
      switch (sortBy) {
        case "oldest":
          return a.createdAt.localeCompare(b.createdAt) || a.id.localeCompare(b.id);
        case "highest_urgency":
          return (
            URGENCY_RANK[b.urgency] - URGENCY_RANK[a.urgency] ||
            b.createdAt.localeCompare(a.createdAt)
          );
        case "lowest_urgency":
          return (
            URGENCY_RANK[a.urgency] - URGENCY_RANK[b.urgency] ||
            b.createdAt.localeCompare(a.createdAt)
          );
        case "newest":
        default:
          return b.createdAt.localeCompare(a.createdAt) || b.id.localeCompare(a.id);
      }
    });
  }, [requirements, activeTab, searchQuery, urgencyFilter, statusFilter, sortBy]);

  const handleClearFilters = () => {
    setActiveTab("all");
    setSearchQuery("");
    setUrgencyFilter("all");
    setStatusFilter("all");
    setSortBy("newest");
  };

  const handleCreate = (payload: CreateRequirementPayload) => {
    if (isLiveMode) {
      if (isMutating) return;
      setMutationError(null);
      setIsMutating(true);
      createRequirement({
        category: mapUiItemLabelToCategory(payload.itemType),
        quantity_needed: payload.requiredQty,
        notes: payload.notes.trim() || null,
      })
        .then((created) => {
          setCreateModalOpen(false);
          setToastMessage(`Requirement ${created.id} created via API.`);
          liveRequirementsQuery.retry();
        })
        .catch((err: unknown) => {
          const normalized = normalizeShelterApiError(err);
          setMutationError({
            title: "Unable to create requirement",
            message: normalized.message,
            errorCode: normalized.errorCode,
          });
        })
        .finally(() => setIsMutating(false));
      return;
    }

    const newId = generateNextRequirementId(demoRequirements);
    const created: ManagedRequirement = {
      id: newId,
      itemType: payload.itemType,
      requiredQty: payload.requiredQty,
      fulfilledQty: 0,
      neededBy: payload.neededBy,
      createdAt: getTodayIso(),
      urgency: payload.urgency,
      status: "open",
      notes: payload.notes,
      timeline: [
        {
          id: `t-${newId}-1`,
          timestamp: formatNowTimestamp(),
          title: "Requirement created",
          detail: `Requested ${payload.requiredQty} ${payload.itemType.toLowerCase()} needed by ${formatShortDate(payload.neededBy)}.`,
        },
      ],
    };

    setDemoRequirements((prev) => [created, ...prev]);
    setCreateModalOpen(false);
    setToastMessage(`Requirement ${newId} created successfully.`);
  };

  const handleEditSave = (payload: EditRequirementPayload) => {
    if (isLiveMode) {
      if (isMutating) return;
      const existing = requirements.find((r) => r.id === payload.id);
      if (existing && payload.requiredQty < existing.fulfilledQty) {
        setMutationError({
          title: "Invalid quantity update",
          message: "Required quantity cannot be less than the quantity already fulfilled.",
          errorCode: "INVALID_QUANTITY",
        });
        return;
      }

      setMutationError(null);
      setIsMutating(true);
      updateRequirement(payload.id, {
        quantity_needed: payload.requiredQty,
        notes: payload.notes.trim() || null,
      })
        .then((updated) => {
          const mapped = mapRequirementResponseToManaged(updated);
          if (selectedForDetails?.id === payload.id) {
            setSelectedForDetails(mapped);
          }
          setSelectedForEdit(null);
          setToastMessage(`Requirement ${updated.id} updated via API.`);
          liveRequirementsQuery.retry();
        })
        .catch((err: unknown) => {
          const normalized = normalizeShelterApiError(err);
          setMutationError({
            title: "Unable to update requirement",
            message: normalized.message,
            errorCode: normalized.errorCode,
          });
        })
        .finally(() => setIsMutating(false));
      return;
    }

    let updatedRecord: ManagedRequirement | null = null;

    setDemoRequirements((prev) =>
      prev.map((item) => {
        if (item.id !== payload.id) return item;
        const nextStatus = deriveRequirementStatus(
          payload.requiredQty,
          item.fulfilledQty,
          item.status
        );
        const updated: ManagedRequirement = {
          ...item,
          itemType: payload.itemType,
          requiredQty: payload.requiredQty,
          neededBy: payload.neededBy,
          urgency: payload.urgency,
          status: nextStatus,
          notes: payload.notes,
          timeline: [
            {
              id: `t-${item.id}-${Date.now()}`,
              timestamp: formatNowTimestamp(),
              title: "Requirement updated",
              detail: `Updated to ${payload.requiredQty} ${payload.itemType.toLowerCase()} (${payload.urgency} urgency).`,
            },
            ...item.timeline,
          ],
        };
        updatedRecord = updated;
        return updated;
      })
    );

    if (selectedForDetails?.id === payload.id && updatedRecord) {
      setSelectedForDetails(updatedRecord);
    }
    setSelectedForEdit(null);
    setToastMessage(`Requirement ${payload.id} updated.`);
  };

  const handleDeleteConfirm = (id: string) => {
    if (isLiveMode) {
      if (isMutating) return;
      setMutationError(null);
      setIsMutating(true);
      closeRequirement(id)
        .then((closed) => {
          if (selectedForDetails?.id === id) {
            setSelectedForDetails(mapRequirementResponseToManaged(closed));
          }
          setSelectedForDelete(null);
          setToastMessage(`Requirement ${closed.id} soft-closed.`);
          liveRequirementsQuery.retry();
        })
        .catch((err: unknown) => {
          const normalized = normalizeShelterApiError(err);
          const message =
            normalized.statusCode === 409
              ? "Cannot close this requirement while an active reservation exists."
              : normalized.statusCode === 503
                ? "Reservation verification service is currently unavailable; this requirement cannot currently be closed."
                : normalized.message;
          setSelectedForDelete(null);
          setMutationError({
            title: "Unable to close requirement",
            message,
            errorCode: normalized.errorCode,
          });
        })
        .finally(() => setIsMutating(false));
      return;
    }

    setDemoRequirements((prev) => prev.filter((item) => item.id !== id));
    if (selectedForDetails?.id === id) setSelectedForDetails(null);
    setSelectedForDelete(null);
    setToastMessage(`Requirement ${id} deleted.`);
  };

  const isInitialLiveLoading =
    isLiveMode && liveRequirementsQuery.isLoading && !liveRequirementsQuery.data;

  const headerBadge = isLiveMode ? (
    liveRequirementsQuery.isLoading && !liveRequirementsQuery.data ? (
      <StatusBadge tone="neutral" size="md">
        Syncing
      </StatusBadge>
    ) : liveRequirementsQuery.isError && !liveRequirementsQuery.data ? (
      <StatusBadge tone="neutral" size="md">
        Unavailable
      </StatusBadge>
    ) : (
      <StatusBadge tone="forest" size="md" dot>
        Authenticated API
      </StatusBadge>
    )
  ) : (
    <StatusBadge tone="neutral" size="md">
      Demo Data
    </StatusBadge>
  );

  return (
    <div className="space-y-6 sm:space-y-7">
      {/* 1. Page Header */}
      <PageHeader
        eyebrow="Demand Management"
        title="My Requirements"
        description={
          isLiveMode
            ? "Manage your shelter's winter resource requirements and track API-backed fulfilment."
            : "Manage your shelter's winter resource requirements and track fulfilment (demonstration data)."
        }
        badge={headerBadge}
        actions={
          <PrimaryButton
            onClick={() => {
              setMutationError(null);
              setCreateModalOpen(true);
            }}
            disabled={isMutating}
            leftIcon={<Plus className="h-4 w-4" strokeWidth={2} />}
          >
            Add New Requirement
          </PrimaryButton>
        }
      />

      {/* Live API error banners */}
      {isLiveMode && liveRequirementsQuery.isError && liveRequirementsQuery.error && (
        <ErrorBanner
          title="Unable to load shelter requirements"
          message={liveRequirementsQuery.error.message}
          errorCode={liveRequirementsQuery.error.errorCode}
          isRetrying={liveRequirementsQuery.isLoading}
          onRetry={liveRequirementsQuery.retry}
        />
      )}
      {isLiveMode && mutationError && (
        <ErrorBanner
          title={mutationError.title}
          message={mutationError.message}
          errorCode={mutationError.errorCode}
          onRetry={() => setMutationError(null)}
        />
      )}

      {/* 2. Requirement Statistics */}
      <RequirementsStats requirements={requirements} />

      {/* 3 & 4. Category Tabs + Search & Filter Toolbar */}
      <RequirementsFilters
        activeTab={activeTab}
        onTabChange={setActiveTab}
        counts={tabCounts}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        urgencyFilter={urgencyFilter}
        onUrgencyChange={setUrgencyFilter}
        statusFilter={statusFilter}
        onStatusChange={setStatusFilter}
        sortBy={sortBy}
        onSortChange={setSortBy}
        hasActiveFilters={hasActiveFilters}
        onClearFilters={handleClearFilters}
      />

      {/* 5. Requirements Table (Desktop) / Stacked Cards (Tablet & Mobile) */}
      {isInitialLiveLoading ? (
        <LoadingState
          label="Loading shelter requirements..."
          description="Retrieving requirements for your authenticated shelter account."
        />
      ) : filteredRequirements.length === 0 ? (
        <EmptyState
          icon={<PackageOpen className="h-5 w-5" strokeWidth={1.75} />}
          title="No matching requirements found"
          description={
            requirements.length === 0
              ? isLiveMode
                ? liveRequirementsQuery.isError
                  ? "Requirements could not be loaded from the API. Retry using the banner above."
                  : "No requirements found for your shelter yet. Add a new one to start tracking."
                : "You have removed all demonstration requirements. Add a new one to start tracking."
              : "Try adjusting your search query, category tab, urgency, or status filter."
          }
          action={
            hasActiveFilters ? (
              <SecondaryButton onClick={handleClearFilters}>
                Clear Filters
              </SecondaryButton>
            ) : (
              <PrimaryButton
                onClick={() => setCreateModalOpen(true)}
                leftIcon={<Plus className="h-4 w-4" strokeWidth={2} />}
              >
                Add New Requirement
              </PrimaryButton>
            )
          }
        />
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-xs text-shelter-charcoal/65">
            <span>
              Showing{" "}
              <strong className="font-semibold text-shelter-charcoal">
                {filteredRequirements.length}
              </strong>{" "}
              of{" "}
              <strong className="font-semibold text-shelter-charcoal">
                {requirements.length}
              </strong>{" "}
              requirements
            </span>
          </div>

          <RequirementsTable
            requirements={filteredRequirements}
            onViewDetails={setSelectedForDetails}
            onEdit={setSelectedForEdit}
            onDelete={setSelectedForDelete}
          />

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:hidden">
            {filteredRequirements.map((req) => (
              <RequirementCard
                key={req.id}
                requirement={req}
                onViewDetails={setSelectedForDetails}
                onEdit={setSelectedForEdit}
                onDelete={setSelectedForDelete}
              />
            ))}
          </div>
        </div>
      )}

      {/* Modals & Drawer */}
      <CreateRequirementModal
        isOpen={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
        onCreate={handleCreate}
      />

      <EditRequirementModal
        requirement={selectedForEdit}
        onClose={() => setSelectedForEdit(null)}
        onSave={handleEditSave}
      />

      <RequirementDetailsDrawer
        requirement={selectedForDetails}
        suspendEscape={Boolean(selectedForEdit || selectedForDelete)}
        onClose={() => setSelectedForDetails(null)}
        onEdit={(req) => {
          setSelectedForEdit(req);
        }}
        onDelete={(req) => {
          setSelectedForDelete(req);
        }}
      />

      <DeleteRequirementDialog
        requirement={selectedForDelete}
        onClose={() => setSelectedForDelete(null)}
        onConfirm={handleDeleteConfirm}
      />

      {/* Success Toast Notification */}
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
