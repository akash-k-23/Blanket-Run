import { ChevronRight, Menu, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import type { ShelterNavItem } from "../../config/navigation";
import { NotificationDropdown } from "./NotificationDropdown";
import { UserProfileMenu } from "./UserProfileMenu";

export interface ShelterHeaderProps {
  activeItem: ShelterNavItem;
  isSidebarCollapsed: boolean;
  onOpenMobileMenu: () => void;
  onToggleCollapse: () => void;
  onLogoutClick: () => void;
}

/**
 * Clean solid-white top navigation header with breadcrumb, notifications, and profile menu.
 */
export function ShelterHeader({
  activeItem,
  isSidebarCollapsed,
  onOpenMobileMenu,
  onToggleCollapse,
  onLogoutClick,
}: ShelterHeaderProps) {
  return (
    <header className="sticky top-0 z-20 h-16 border-b border-shelter-sage bg-shelter-white">
      <div className="mx-auto flex h-full max-w-[1280px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        {/* Left: menu/collapse trigger + breadcrumb/title */}
        <div className="flex min-w-0 items-center gap-3">
          {/* Mobile drawer trigger */}
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-shelter-sage bg-shelter-white text-shelter-charcoal transition-colors hover:bg-shelter-cream focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25 md:hidden"
          >
            <Menu className="h-5 w-5" strokeWidth={1.75} />
          </button>

          {/* Tablet / Desktop sidebar collapse toggle */}
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={isSidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={isSidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-shelter-sage bg-shelter-white text-shelter-charcoal transition-colors hover:bg-shelter-cream focus:outline-none focus-visible:ring-2 focus-visible:ring-shelter-forest/25 md:flex"
          >
            {isSidebarCollapsed ? (
              <PanelLeftOpen className="h-[18px] w-[18px]" strokeWidth={1.75} />
            ) : (
              <PanelLeftClose className="h-[18px] w-[18px]" strokeWidth={1.75} />
            )}
          </button>

          <div className="min-w-0">
            <div className="hidden items-center gap-1.5 text-[11px] font-medium text-shelter-charcoal/55 sm:flex">
              <span>Blanket Run</span>
              <ChevronRight className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
              <span>Shelter Portal</span>
            </div>
            <p className="truncate text-sm font-semibold text-shelter-charcoal sm:text-[15px]">
              {activeItem.label}
            </p>
          </div>
        </div>

        {/* Right: Notification bell + User avatar/dropdown */}
        <div className="flex shrink-0 items-center gap-2.5 sm:gap-3">
          <NotificationDropdown />
          <div className="hidden h-6 w-px bg-shelter-sage sm:block" aria-hidden="true" />
          <UserProfileMenu onLogoutClick={onLogoutClick} />
        </div>
      </div>
    </header>
  );
}
