import { AlertCircle, RefreshCw } from "lucide-react";
import { SecondaryButton } from "./SecondaryButton";
import { cn } from "./cn";

export interface ErrorBannerProps {
  title?: string;
  message: string;
  errorCode?: string | null;
  onRetry?: () => void;
  isRetrying?: boolean;
  className?: string;
}

/**
 * Accessible API error banner with optional Retry action.
 * Harmonized with the Blanket Run – Warm Chain palette.
 */
export function ErrorBanner({
  title = "Unable to load weather data",
  message,
  errorCode,
  onRetry,
  isRetrying = false,
  className,
}: ErrorBannerProps) {
  return (
    <div
      role="alert"
      aria-live="assertive"
      className={cn(
        "flex flex-col gap-4 rounded-2xl border border-[#DFB9B1] bg-[#F7ECEA] px-5 py-4 sm:flex-row sm:items-center sm:justify-between",
        className
      )}
    >
      <div className="flex items-start gap-3.5">
        <div
          className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#DFB9B1] bg-shelter-white text-[#7A3528]"
          aria-hidden="true"
        >
          <AlertCircle className="h-4 w-4" strokeWidth={2} />
        </div>

        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-sm font-semibold text-shelter-charcoal">{title}</p>
            {errorCode && (
              <span className="rounded-full border border-[#DFB9B1] bg-shelter-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#7A3528]">
                {errorCode}
              </span>
            )}
          </div>
          <p className="text-xs leading-relaxed text-shelter-charcoal/80 sm:text-[13px]">
            {message}
          </p>
        </div>
      </div>

      {onRetry && (
        <div className="shrink-0 sm:pl-4">
          <SecondaryButton
            size="sm"
            isLoading={isRetrying}
            onClick={onRetry}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" strokeWidth={1.9} />}
          >
            Retry
          </SecondaryButton>
        </div>
      )}
    </div>
  );
}
