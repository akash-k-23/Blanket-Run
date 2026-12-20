import { Check, CheckCheck, Clock } from "lucide-react";
import type { DemoWeatherAlert } from "../../data/weatherDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { SecondaryButton } from "../ui/SecondaryButton";
import { StatusBadge } from "../ui/StatusBadge";
import { ReqUrgencyBadge } from "../requirements/RequirementsBadges";
import { cn } from "../ui/cn";

export interface WeatherAlertsListProps {
  alerts: DemoWeatherAlert[];
  onToggleRead: (id: string) => void;
  onMarkAllRead: () => void;
}

/**
 * Interactive Weather Alerts card with Mark as Read / Unread React state.
 */
export function WeatherAlertsList({
  alerts,
  onToggleRead,
  onMarkAllRead,
}: WeatherAlertsListProps) {
  const unreadCount = alerts.filter((a) => !a.isRead).length;

  return (
    <DashboardCard
      padding="lg"
      className="flex h-full flex-col"
      title="Weather Alerts"
      description="Sample Cold-Night warnings around the shelter zone."
      action={
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={unreadCount > 0 ? "amber" : "neutral"} dot>
            {unreadCount} unread
          </StatusBadge>
          {unreadCount > 0 && (
            <SecondaryButton
              size="sm"
              tone="sage"
              onClick={onMarkAllRead}
              leftIcon={<CheckCheck className="h-3.5 w-3.5" strokeWidth={1.9} />}
            >
              Mark All Read
            </SecondaryButton>
          )}
        </div>
      }
    >
      <div className="space-y-3">
        {alerts.map((alert) => (
          <article
            key={alert.id}
            className={cn(
              "rounded-2xl border p-4 transition-colors duration-150",
              alert.isRead
                ? "border-shelter-sage bg-shelter-cream/40"
                : "border-shelter-amber/50 bg-shelter-amber/10"
            )}
          >
            <div className="flex flex-wrap items-start justify-between gap-2.5">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <ReqUrgencyBadge urgency={alert.urgency} />
                  {!alert.isRead ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-shelter-forest px-2 py-0.5 text-[10px] font-semibold text-shelter-white">
                      Unread
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-shelter-sage px-2 py-0.5 text-[10px] font-semibold text-shelter-charcoal/70">
                      Read
                    </span>
                  )}
                </div>

                <h3 className="text-sm font-bold text-shelter-charcoal">
                  {alert.title}
                </h3>
              </div>

              <button
                type="button"
                onClick={() => onToggleRead(alert.id)}
                className={cn(
                  "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-semibold transition-colors",
                  alert.isRead
                    ? "border-shelter-sage bg-shelter-white text-shelter-charcoal/70 hover:bg-shelter-cream"
                    : "border-shelter-forest bg-shelter-forest text-shelter-white hover:bg-shelter-forest-hover"
                )}
              >
                <Check className="h-3.5 w-3.5" strokeWidth={2} aria-hidden="true" />
                <span>{alert.isRead ? "Mark Unread" : "Mark as Read"}</span>
              </button>
            </div>

            <p className="mt-2 text-xs leading-relaxed text-shelter-charcoal/75 sm:text-[13px]">
              {alert.description}
            </p>

            <p className="mt-2.5 inline-flex items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/60">
              <Clock className="h-3.5 w-3.5 text-shelter-forest" strokeWidth={1.75} aria-hidden="true" />
              <span>{alert.timestamp}</span>
            </p>
          </article>
        ))}
      </div>
    </DashboardCard>
  );
}
