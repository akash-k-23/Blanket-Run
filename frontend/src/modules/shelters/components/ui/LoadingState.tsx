import { Loader2 } from "lucide-react";
import { DashboardCard } from "./DashboardCard";
import { cn } from "./cn";

export interface LoadingStateProps {
  label?: string;
  description?: string;
  compact?: boolean;
  className?: string;
}

/**
 * Calm loading feedback component matching the Warm Chain design system.
 */
export function LoadingState({
  label = "Loading shelter data...",
  description,
  compact = false,
  className,
}: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-shelter-sage bg-shelter-white text-center shadow-shelter-sm",
        compact ? "px-4 py-8" : "px-6 py-12",
        className
      )}
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-shelter-sage text-shelter-forest">
        <Loader2 className="h-5 w-5 animate-spin" strokeWidth={1.75} aria-hidden="true" />
      </div>
      <p className="mt-3.5 text-sm font-semibold text-shelter-charcoal">{label}</p>
      {description && (
        <p className="mt-1 max-w-sm text-xs leading-relaxed text-shelter-charcoal/65">
          {description}
        </p>
      )}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-pulse rounded-lg bg-shelter-sage", className)}
    />
  );
}

export function SkeletonStatCard() {
  return (
    <DashboardCard padding="md">
      <div className="flex items-start justify-between">
        <Skeleton className="h-10 w-10 rounded-xl" />
        <Skeleton className="h-5 w-16 rounded-full" />
      </div>
      <div className="mt-5 space-y-2.5">
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-7 w-20" />
        <Skeleton className="h-3 w-36" />
      </div>
    </DashboardCard>
  );
}

export function SkeletonList({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="Loading list items">
      {Array.from({ length: rows }).map((_, idx) => (
        <div
          key={idx}
          className="flex flex-col gap-3 rounded-2xl border border-shelter-sage bg-shelter-white p-4 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-center gap-3.5">
            <Skeleton className="h-10 w-10 shrink-0 rounded-xl" />
            <div className="min-w-0 space-y-2">
              <Skeleton className="h-4 w-40" />
              <Skeleton className="h-3 w-56 max-w-[55vw]" />
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Skeleton className="h-6 w-20 rounded-full" />
            <Skeleton className="h-8 w-20 rounded-lg" />
          </div>
        </div>
      ))}
    </div>
  );
}
