import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronDown, LogOut, ShieldCheck, UserCircle2 } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { cn } from "../ui/cn";

export interface UserProfileMenuProps {
  onLogoutClick: () => void;
  className?: string;
}

export function getInitials(name?: string): string {
  if (!name) return "BR";
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

/**
 * Reusable top-header user avatar & profile dropdown reading AuthContext read-only.
 */
export function UserProfileMenu({
  onLogoutClick,
  className,
}: UserProfileMenuProps) {
  const { user, isAuthenticated } = useAuth();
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

  const displayName = user?.full_name || "Shelter Coordinator";
  const shelterLabel = isAuthenticated && user ? user.role : "Warm Chain Shelter";
  const initials = getInitials(user?.full_name);

  return (
    <div ref={containerRef} className={cn("relative", className)}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label="Open user profile menu"
        className={cn(
          "flex items-center gap-2.5 rounded-xl border border-shelter-sage bg-shelter-white p-1 pr-2.5 transition-colors duration-150",
          "hover:bg-shelter-cream focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25",
          open && "border-shelter-forest/25 bg-shelter-cream"
        )}
      >
        <div className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-shelter-forest text-xs font-semibold text-shelter-white">
          {initials}
          {user?.is_verified && (
            <span
              title="Verified shelter"
              className="absolute -bottom-1 -right-1 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-shelter-amber text-shelter-charcoal ring-2 ring-shelter-white"
            >
              <ShieldCheck className="h-2.5 w-2.5" strokeWidth={2.5} />
            </span>
          )}
        </div>

        <div className="hidden min-w-0 text-left sm:block">
          <p className="max-w-[132px] truncate text-xs font-semibold leading-tight text-shelter-charcoal">
            {displayName}
          </p>
          <p className="max-w-[132px] truncate text-[11px] capitalize leading-tight text-shelter-charcoal/60">
            {shelterLabel}
          </p>
        </div>

        <ChevronDown
          className={cn(
            "hidden h-4 w-4 text-shelter-charcoal/60 transition-transform duration-150 sm:block",
            open && "rotate-180"
          )}
          strokeWidth={1.75}
          aria-hidden="true"
        />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="User menu"
          className="absolute right-0 mt-2 w-60 rounded-2xl border border-shelter-sage bg-shelter-white p-2 shadow-shelter-dropdown"
        >
          <div className="border-b border-shelter-sage px-3 py-2.5">
            <p className="truncate text-sm font-semibold text-shelter-charcoal">
              {displayName}
            </p>
            <p className="truncate text-xs text-shelter-charcoal/60">
              {user?.email || "Not signed in (Preview)"}
            </p>
          </div>

          <div className="py-1.5">
            <Link
              to="/shelters/profile"
              role="menuitem"
              onClick={() => setOpen(false)}
              className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-shelter-charcoal transition-colors hover:bg-shelter-cream"
            >
              <UserCircle2
                className="h-4 w-4 text-shelter-forest"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <span>Shelter Profile</span>
            </Link>
          </div>

          <div className="border-t border-shelter-sage pt-1.5">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setOpen(false);
                onLogoutClick();
              }}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm font-medium text-shelter-charcoal transition-colors hover:bg-shelter-amber/15"
            >
              <LogOut
                className="h-4 w-4 text-shelter-forest"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              <span>Log Out</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
