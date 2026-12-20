import { useEffect, useRef, useState } from "react";
import { Bell, Snowflake } from "lucide-react";
import { StatusBadge } from "../ui/StatusBadge";
import { cn } from "../ui/cn";

export interface NotificationDropdownProps {
  unreadCount?: number;
  className?: string;
}

/**
 * Reusable notification bell & dropdown panel (UI foundation only — no API polling).
 */
export function NotificationDropdown({
  unreadCount = 0,
  className,
}: NotificationDropdownProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    const handleClickOutside = (event: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };

    document.addEventListener("mousedown", handleClickOutside);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className={cn("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label="Open notifications"
        className={cn(
          "relative flex h-10 w-10 items-center justify-center rounded-xl border border-shelter-sage bg-shelter-white text-shelter-charcoal transition-colors duration-150",
          "hover:bg-shelter-cream focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25",
          open && "border-shelter-forest/25 bg-shelter-cream"
        )}
      >
        <Bell className="h-[18px] w-[18px]" strokeWidth={1.75} />
        <span
          aria-hidden="true"
          className={cn(
            "absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-shelter-amber ring-2 ring-shelter-white",
            unreadCount === 0 && "opacity-90"
          )}
        />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Notifications"
          className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-2xl border border-shelter-sage bg-shelter-white p-4 shadow-shelter-dropdown"
        >
          <div className="flex items-center justify-between border-b border-shelter-sage pb-3">
            <p className="text-sm font-semibold text-shelter-charcoal">
              Notifications
            </p>
            <StatusBadge tone={unreadCount > 0 ? "amber" : "neutral"} size="sm">
              {unreadCount} unread
            </StatusBadge>
          </div>

          <div className="py-7 text-center">
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-shelter-sage bg-shelter-cream text-shelter-forest">
              <Snowflake className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
            </div>
            <p className="mt-3 text-sm font-semibold text-shelter-charcoal">
              No active alerts
            </p>
            <p className="mt-1 text-xs leading-relaxed text-shelter-charcoal/65">
              Cold-night warnings and stale-weather notifications will appear
              here once weather monitoring is connected.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
