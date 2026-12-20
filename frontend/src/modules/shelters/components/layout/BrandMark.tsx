import { cn } from "../ui/cn";

export interface BrandMarkProps {
  /** "light" renders light wordmark for the Forest Green sidebar; "dark" for white/cream surfaces. */
  tone?: "light" | "dark";
  /** Renders icon emblem only (collapsed sidebar / compact mobile header). */
  compact?: boolean;
  className?: string;
}

/**
 * Custom Blanket Run – Warm Chain brand emblem combining:
 * 1. A heart silhouette (humanitarian care)
 * 2. Layered folded blanket bands across the lower half
 * 3. A subtle amber warmth accent dot
 */
export function BrandMark({
  tone = "light",
  compact = false,
  className,
}: BrandMarkProps) {
  const isLight = tone === "light";

  return (
    <div className={cn("flex items-center gap-3", className)}>
      <div
        className={cn(
          "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border",
          isLight
            ? "border-shelter-white/15 bg-shelter-forest-hover"
            : "border-shelter-sage bg-shelter-forest"
        )}
        aria-hidden="true"
      >
        <svg
          width="24"
          height="24"
          viewBox="0 0 28 28"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="h-6 w-6"
        >
          {/* Heart outline */}
          <path
            d="M14 23.2L6.3 15.8C4.1 13.7 4.1 10.2 6.2 8.1C8.2 6.1 11.4 6.2 13.3 8.3L14 9.1L14.7 8.3C16.6 6.2 19.8 6.1 21.8 8.1C23.9 10.2 23.9 13.7 21.7 15.8L14 23.2Z"
            stroke="#FFFFFF"
            strokeWidth="1.75"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Folded blanket upper crease */}
          <path
            d="M8.5 15.4C10.5 14.3 12.6 14.3 14 15.4C15.4 16.5 17.5 16.5 19.5 15.4"
            stroke="#DDA65C"
            strokeWidth="1.75"
            strokeLinecap="round"
          />
          {/* Folded blanket lower layer */}
          <path
            d="M10.4 18.6C12 17.9 13.1 17.9 14 18.5C14.9 19.1 16 19.1 17.6 18.6"
            stroke="#E7EAE5"
            strokeWidth="1.65"
            strokeLinecap="round"
          />
          {/* Small amber warmth accent */}
          <circle cx="14" cy="11.8" r="1.5" fill="#DDA65C" />
        </svg>
      </div>

      {!compact && (
        <div className="min-w-0 leading-none">
          <p
            className={cn(
              "truncate text-[15px] font-bold tracking-tight",
              isLight ? "text-shelter-white" : "text-shelter-charcoal"
            )}
          >
            Blanket Run
          </p>
          <p
            className={cn(
              "mt-1 truncate text-[11px] font-semibold uppercase tracking-[0.14em]",
              isLight ? "text-shelter-amber" : "text-shelter-forest"
            )}
          >
            Warm Chain
          </p>
        </div>
      )}
    </div>
  );
}
