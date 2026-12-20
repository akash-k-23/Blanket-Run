import type { ReactNode } from "react";
import { AlertTriangle, Clock } from "lucide-react";
import { cn } from "./cn";

export interface StaleWeatherBannerProps {
  title?: string;
  message: string;
  lastUpdatedLabel?: string;
  action?: ReactNode;
  className?: string;
}

/**
 * Stale weather alert banner shell strictly styled in Amber (#DDA65C) & Charcoal (#252D2A).
 */
export function StaleWeatherBanner({
  title = "Weather Feed Warning",
  message,
  lastUpdatedLabel,
  action,
  className,
}: StaleWeatherBannerProps) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col gap-4 rounded-2xl border border-shelter-amber/60 bg-shelter-amber/15 px-5 py-4 sm:flex-row sm:items-center sm:justify-between",
        className
      )}
    >
      <div className="flex items-start gap-3.5">
        <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-shelter-amber text-shelter-charcoal">
          <AlertTriangle className="h-4 w-4" strokeWidth={2} aria-hidden="true" />
        </div>
        <div className="min-w-0 space-y-1">
          <p className="text-sm font-semibold text-shelter-charcoal">{title}</p>
          <p className="text-xs leading-relaxed text-shelter-charcoal/80 sm:text-[13px]">
            {message}
          </p>
          {lastUpdatedLabel && (
            <p className="inline-flex items-center gap-1.5 pt-0.5 text-[11px] font-semibold text-shelter-forest">
              <Clock className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span>{lastUpdatedLabel}</span>
            </p>
          )}
        </div>
      </div>

      {action && <div className="shrink-0 sm:pl-4">{action}</div>}
    </div>
  );
}
