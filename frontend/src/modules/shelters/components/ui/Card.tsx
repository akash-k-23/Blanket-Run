import type { HTMLAttributes, ReactNode } from "react";
import { DashboardCard, type DashboardCardProps } from "./DashboardCard";
import { cn } from "./cn";

export interface CardProps extends Omit<DashboardCardProps, "tone"> {
  tone?: "default" | "sage" | "forest" | "amber";
}

export function Card({ tone = "default", ...props }: CardProps) {
  return (
    <DashboardCard
      tone={tone === "default" ? "white" : tone}
      {...props}
    />
  );
}

export function CardHeader({
  action,
  className,
  children,
  ...props
}: HTMLAttributes<HTMLDivElement> & { action?: ReactNode }) {
  return (
    <div
      className={cn(
        "flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between",
        className
      )}
      {...props}
    >
      <div className="min-w-0 flex-1 space-y-1">{children}</div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function CardTitle({
  className,
  children,
  ...props
}: HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn("text-base font-semibold tracking-tight text-inherit", className)}
      {...props}
    >
      {children}
    </h3>
  );
}

export function CardDescription({
  className,
  children,
  ...props
}: HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p
      className={cn("text-sm leading-relaxed text-shelter-charcoal/65", className)}
      {...props}
    >
      {children}
    </p>
  );
}

export function CardContent({
  className,
  children,
  ...props
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("mt-5", className)} {...props}>
      {children}
    </div>
  );
}

export function CardFooter({
  className,
  children,
  ...props
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-shelter-sage pt-4",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export { StatCard, type StatCardProps } from "./StatCard";
