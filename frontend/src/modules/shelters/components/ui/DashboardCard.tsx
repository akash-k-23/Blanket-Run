import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export interface DashboardCardProps extends HTMLAttributes<HTMLDivElement> {
  title?: string;
  description?: string;
  action?: ReactNode;
  footer?: ReactNode;
  padding?: "none" | "sm" | "md" | "lg";
  tone?: "white" | "sage" | "forest" | "amber";
}

const paddingMap = {
  none: "",
  sm: "p-4",
  md: "p-5 sm:p-6",
  lg: "p-6 sm:p-7",
};

const toneMap = {
  white:
    "bg-shelter-white border-shelter-sage text-shelter-charcoal shadow-shelter-card",
  sage:
    "bg-shelter-sage border-shelter-forest/10 text-shelter-charcoal shadow-shelter-sm",
  forest:
    "bg-shelter-forest border-shelter-forest text-shelter-white shadow-shelter-card",
  amber:
    "bg-shelter-amber/15 border-shelter-amber/50 text-shelter-charcoal shadow-shelter-sm",
};

/**
 * Primary reusable container card (16px corner radius, subtle border, soft shadow).
 */
export function DashboardCard({
  title,
  description,
  action,
  footer,
  padding = "md",
  tone = "white",
  className,
  children,
  ...props
}: DashboardCardProps) {
  const hasHeader = Boolean(title || description || action);

  return (
    <section
      className={cn(
        "rounded-2xl border",
        toneMap[tone],
        paddingMap[padding],
        className
      )}
      {...props}
    >
      {hasHeader && (
        <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1 space-y-1">
            {title && (
              <h2
                className={cn(
                  "text-base font-semibold tracking-tight sm:text-[17px]",
                  tone === "forest" ? "text-shelter-white" : "text-shelter-charcoal"
                )}
              >
                {title}
              </h2>
            )}
            {description && (
              <p
                className={cn(
                  "text-sm leading-relaxed",
                  tone === "forest"
                    ? "text-shelter-sage"
                    : "text-shelter-charcoal/65"
                )}
              >
                {description}
              </p>
            )}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}

      {children}

      {footer && (
        <div
          className={cn(
            "mt-5 flex flex-wrap items-center justify-between gap-3 border-t pt-4",
            tone === "forest"
              ? "border-shelter-white/15"
              : "border-shelter-sage"
          )}
        >
          {footer}
        </div>
      )}
    </section>
  );
}
