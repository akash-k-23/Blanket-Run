import { Building2, Mail, MapPin, ShieldCheck, UserCircle2 } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import {
  DashboardCard,
  EmptyState,
  PageHeader,
  StatusBadge,
  VerificationBadge,
} from "../components";

export function ShelterProfilePage() {
  const { user, isAuthenticated } = useAuth();

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Account & Trust"
        title="Profile"
        description="Read-only shelter account overview sourced from the shared AuthContext and verification status surface."
        badge={
          <VerificationBadge
            status={user?.is_verified ? "verified" : "pending"}
            size="md"
          />
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <DashboardCard className="lg:col-span-5" padding="lg">
          <div className="flex items-center gap-4">
            <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-shelter-forest text-shelter-amber">
              <UserCircle2 className="h-7 w-7" strokeWidth={1.6} aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2 className="truncate text-lg font-bold tracking-tight text-shelter-charcoal">
                {user?.full_name || "Shelter Coordinator"}
              </h2>
              <p className="truncate text-sm text-shelter-charcoal/65">
                {isAuthenticated ? "Signed in session" : "Preview mode (unauthenticated)"}
              </p>
            </div>
          </div>

          <div className="mt-6 space-y-3">
            <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream px-4 py-3">
              <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/65">
                <Mail className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                Email
              </span>
              <span className="truncate text-xs font-semibold text-shelter-charcoal">
                {user?.email || "Not connected"}
              </span>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream px-4 py-3">
              <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/65">
                <ShieldCheck className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                Role
              </span>
              <StatusBadge tone="forest">
                {user?.role ? user.role.toUpperCase() : "SHELTER (PREVIEW)"}
              </StatusBadge>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-shelter-sage bg-shelter-cream px-4 py-3">
              <span className="inline-flex items-center gap-2 text-xs font-medium text-shelter-charcoal/65">
                <MapPin className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                Coordinates
              </span>
              <span className="text-xs font-semibold text-shelter-charcoal">
                Awaiting profile sync
              </span>
            </div>
          </div>
        </DashboardCard>

        <DashboardCard
          className="lg:col-span-7"
          padding="lg"
          title="Shelter Facility & Verification Gate"
          description="Active requirements and Cold-Night monitoring depend on Member 1's ShelterVerificationPort."
        >
          <EmptyState
            compact
            icon={<Building2 className="h-5 w-5" strokeWidth={1.75} />}
            title="No shelter facility profile linked"
            description="Once authentication and shelter onboarding are wired by Member 1, your registration number, city, capacity, and approval documents will appear here."
          />
        </DashboardCard>
      </div>
    </div>
  );
}
