import type { ReactNode } from "react";
import { cn } from "./cn";

export interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  secondaryAction?: ReactNode;
  compact?: boolean;
  className?: string;
}

/**
 * Warm minimalist empty state placeholder for tables, feeds, and lists.
 */
export function EmptyState({
  icon,
  title,
  description,
  action,
  secondaryAction,
  compact = false,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-dashed border-shelter-forest/20 bg-shelter-cream/60 text-center",
        compact ? "px-5 py-9" : "px-6 py-12 sm:py-14",
        className
      )}
    >
      <div
        className="flex h-12 w-12 items-center justify-center rounded-xl border border-shelter-sage bg-shelter-white text-shelter-forest shadow-shelter-sm"
        aria-hidden="true"
      >
        {icon}
      </div>
      <h3 className="mt-4 text-base font-semibold text-shelter-charcoal">
        {title}
      </h3>
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-shelter-charcoal/65">
        {description}
      </p>
      {(action || secondaryAction) && (
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5">
          {action}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}
