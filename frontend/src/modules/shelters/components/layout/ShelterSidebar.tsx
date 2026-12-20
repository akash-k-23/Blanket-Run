import { useEffect } from "react";
import { NavLink } from "react-router-dom";
import { LogOut, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { SHELTER_NAV_ITEMS, type ShelterNavItem } from "../../config/navigation";
import { BrandMark } from "./BrandMark";
import { getInitials } from "./UserProfileMenu";
import { cn } from "../ui/cn";

export interface ShelterSidebarProps {
  isMobileOpen: boolean;
  isCollapsed: boolean;
  onMobileClose: () => void;
  onLogoutClick: () => void;
}

function SidebarNavLink({
  item,
  collapsed,
  onNavigate,
}: {
  item: ShelterNavItem;
  collapsed: boolean;
  onNavigate: () => void;
}) {
  const Icon = item.icon;

  return (
    <NavLink
      to={item.to ?? "/shelters"}
      end={item.end}
      title={collapsed ? item.label : undefined}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          "group flex items-center rounded-xl py-2.5 text-sm font-medium transition-colors duration-150",
          "focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-amber",
          collapsed ? "justify-center px-2.5" : "gap-3 px-3.5",
          isActive
            ? "bg-shelter-forest-hover text-shelter-white"
            : "text-shelter-sage/85 hover:bg-shelter-white/10 hover:text-shelter-white"
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={cn(
              "h-[18px] w-[18px] shrink-0 transition-colors",
              isActive
                ? "text-shelter-amber"
                : "text-shelter-sage/80 group-hover:text-shelter-white"
            )}
            strokeWidth={isActive ? 2 : 1.75}
            aria-hidden="true"
          />
          {!collapsed && <span className="truncate">{item.label}</span>}
        </>
      )}
    </NavLink>
  );
}

function SidebarInner({
  collapsed,
  showCloseButton,
  onClose,
  onLogoutClick,
}: {
  collapsed: boolean;
  showCloseButton?: boolean;
  onClose: () => void;
  onLogoutClick: () => void;
}) {
  const { user, isAuthenticated } = useAuth();
  const navLinks = SHELTER_NAV_ITEMS.filter((item) => item.action !== "logout");

  const userName = user?.full_name || "Shelter Coordinator";
  const shelterName =
    isAuthenticated && user ? `${user.role} account` : "Warm Chain Shelter";
  const initials = getInitials(user?.full_name);

  return (
    <div className="flex h-full flex-col bg-shelter-forest text-shelter-white">
      {/* Brand identity header */}
      <div
        className={cn(
          "flex h-16 shrink-0 items-center border-b border-shelter-white/10",
          collapsed ? "justify-center px-3" : "justify-between px-5"
        )}
      >
        <BrandMark tone="light" compact={collapsed} />
        {showCloseButton && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation menu"
            className="flex h-9 w-9 items-center justify-center rounded-xl text-shelter-sage transition-colors hover:bg-shelter-white/10 hover:text-shelter-white focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-amber"
          >
            <X className="h-5 w-5" strokeWidth={1.75} />
          </button>
        )}
      </div>

      {/* Primary navigation links */}
      <nav
        aria-label="Shelter workspace navigation"
        className="flex-1 overflow-y-auto px-3 py-5"
      >
        {!collapsed && (
          <p className="mb-2 px-3.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-shelter-sage/60">
            Navigation
          </p>
        )}
        <ul className="space-y-1">
          {navLinks.map((item) => (
            <li key={item.id}>
              <SidebarNavLink
                item={item}
                collapsed={collapsed}
                onNavigate={onClose}
              />
            </li>
          ))}
        </ul>
      </nav>

      {/* Bottom pinned user profile + shelter name + Log Out */}
      <div className="shrink-0 border-t border-shelter-white/10 p-3">
        <div
          className={cn(
            "flex items-center rounded-xl bg-shelter-forest-hover/65 p-2.5",
            collapsed ? "justify-center" : "gap-3"
          )}
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-shelter-amber text-xs font-bold text-shelter-charcoal">
            {initials}
          </div>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-shelter-white">
                {userName}
              </p>
              <p className="truncate text-[11px] capitalize text-shelter-sage/75">
                {shelterName}
              </p>
            </div>
          )}
        </div>

        <button
          type="button"
          title={collapsed ? "Log Out" : undefined}
          onClick={() => {
            onClose();
            onLogoutClick();
          }}
          className={cn(
            "mt-2 flex w-full items-center rounded-xl py-2.5 text-sm font-medium text-shelter-sage transition-colors duration-150",
            "hover:bg-shelter-white/10 hover:text-shelter-white focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-amber",
            collapsed ? "justify-center px-2.5" : "gap-3 px-3.5"
          )}
        >
          <LogOut
            className="h-[18px] w-[18px] shrink-0 text-shelter-amber"
            strokeWidth={1.75}
            aria-hidden="true"
          />
          {!collapsed && <span>Log Out</span>}
        </button>
      </div>
    </div>
  );
}

/**
 * Full-height Forest Green (#173F35) sidebar:
 * - Fixed expanded rail on desktop (`lg+`), collapsible to icon rail
 * - Collapsible rail on tablet (`md`)
 * - Slide-over drawer on mobile (`<md`)
 */
export function ShelterSidebar({
  isMobileOpen,
  isCollapsed,
  onMobileClose,
  onLogoutClick,
}: ShelterSidebarProps) {
  useEffect(() => {
    if (!isMobileOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onMobileClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileOpen, onMobileClose]);

  return (
    <>
      {/* Tablet & Desktop full-height fixed sidebar below shared 49px MainLayout bar */}
      <aside
        className={cn(
          "fixed bottom-0 left-0 top-[49px] z-30 hidden transition-[width] duration-200 md:block",
          isCollapsed ? "w-[76px]" : "w-[260px]"
        )}
      >
        <SidebarInner
          collapsed={isCollapsed}
          onClose={onMobileClose}
          onLogoutClick={onLogoutClick}
        />
      </aside>

      {/* Mobile slide-over drawer */}
      <div
        className={cn(
          "fixed inset-0 z-50 md:hidden",
          isMobileOpen ? "pointer-events-auto" : "pointer-events-none"
        )}
        aria-hidden={!isMobileOpen}
      >
        <div
          onClick={onMobileClose}
          className={cn(
            "absolute inset-0 bg-shelter-charcoal/50 transition-opacity duration-200",
            isMobileOpen ? "opacity-100" : "opacity-0"
          )}
        />
        <aside
          role="dialog"
          aria-modal="true"
          aria-label="Shelter navigation drawer"
          className={cn(
            "absolute inset-y-0 left-0 w-[272px] max-w-[84vw] shadow-shelter-dropdown transition-transform duration-200",
            isMobileOpen ? "translate-x-0" : "-translate-x-full"
          )}
        >
          <SidebarInner
            collapsed={false}
            showCloseButton
            onClose={onMobileClose}
            onLogoutClick={onLogoutClick}
          />
        </aside>
      </div>
    </>
  );
}
