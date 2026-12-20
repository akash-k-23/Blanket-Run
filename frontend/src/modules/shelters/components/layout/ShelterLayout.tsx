import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { LogOut, X } from "lucide-react";
import { getActiveNavItem } from "../../config/navigation";
import { ShelterSidebar } from "./ShelterSidebar";
import { ShelterHeader } from "./ShelterHeader";
import { ShelterMobileNav } from "./ShelterMobileNav";
import { PrimaryButton } from "../ui/PrimaryButton";
import { SecondaryButton } from "../ui/SecondaryButton";
import { cn } from "../ui/cn";

/**
 * Primary responsive layout shell for Member 3:
 * - Desktop (`lg+`): Fixed expanded Forest Green sidebar, spacious Warm Cream content area
 * - Tablet (`md`): Collapsible Forest Green sidebar rail (default collapsed for roomier canvas)
 * - Mobile (`<md`): Compact header, drawer navigation, and fixed bottom navigation bar
 */
export function ShelterLayout() {
  const { pathname } = useLocation();
  const activeItem = getActiveNavItem(pathname);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [logoutModalOpen, setLogoutModalOpen] = useState(false);

  // Default to collapsed icon rail on tablet viewports for a roomier workspace.
  useEffect(() => {
    const syncInitialCollapse = () => {
      if (window.innerWidth >= 768 && window.innerWidth < 1024) {
        setSidebarCollapsed(true);
      } else if (window.innerWidth >= 1024) {
        setSidebarCollapsed(false);
      }
    };
    syncInitialCollapse();
    const media = window.matchMedia("(min-width: 1024px)");
    const handleChange = () => syncInitialCollapse();
    media.addEventListener("change", handleChange);
    return () => media.removeEventListener("change", handleChange);
  }, []);

  useEffect(() => {
    if (!logoutModalOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setLogoutModalOpen(false);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [logoutModalOpen]);

  return (
    <div className="min-h-[calc(100vh-49px)] w-full overflow-x-hidden bg-shelter-cream font-shelter-sans text-shelter-charcoal antialiased">
      <ShelterSidebar
        isMobileOpen={mobileMenuOpen}
        isCollapsed={sidebarCollapsed}
        onMobileClose={() => setMobileMenuOpen(false)}
        onLogoutClick={() => setLogoutModalOpen(true)}
      />

      <div
        className={cn(
          "flex min-h-[calc(100vh-49px)] min-w-0 flex-col transition-[margin] duration-200",
          sidebarCollapsed ? "md:ml-[76px]" : "md:ml-[260px]"
        )}
      >
        <ShelterHeader
          activeItem={activeItem}
          isSidebarCollapsed={sidebarCollapsed}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
          onLogoutClick={() => setLogoutModalOpen(true)}
        />

        <main className="flex-1 pb-24 md:pb-8">
          <div className="mx-auto w-full max-w-[1280px] px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
            <Outlet />
          </div>
        </main>

        <footer className="hidden border-t border-shelter-sage bg-shelter-cream md:block">
          <div className="mx-auto flex max-w-[1280px] items-center justify-between px-6 py-4 text-xs text-shelter-charcoal/55 lg:px-8">
            <span>Blanket Run – Warm Chain</span>
            <span>Member 3 · Shelter Operations UI Foundation</span>
          </div>
        </footer>
      </div>

      <ShelterMobileNav />

      {/* UI-only Log Out confirmation dialog shell */}
      {logoutModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="shelter-logout-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
        >
          <div
            onClick={() => setLogoutModalOpen(false)}
            className="absolute inset-0 bg-shelter-charcoal/50"
          />
          <div className="relative z-10 w-full max-w-md rounded-2xl border border-shelter-sage bg-shelter-white p-6 shadow-shelter-dropdown">
            <button
              type="button"
              onClick={() => setLogoutModalOpen(false)}
              aria-label="Close dialog"
              className="absolute right-4 top-4 flex h-8 w-8 items-center justify-center rounded-lg text-shelter-charcoal/60 transition-colors hover:bg-shelter-sage hover:text-shelter-charcoal"
            >
              <X className="h-4 w-4" strokeWidth={1.75} />
            </button>

            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-shelter-amber/20 text-shelter-forest">
              <LogOut className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
            </div>

            <h2
              id="shelter-logout-title"
              className="mt-4 text-lg font-bold tracking-tight text-shelter-charcoal"
            >
              Log out of Shelter Console?
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-shelter-charcoal/70">
              This is a UI foundation dialog for Phase 1. Logout session handling
              will connect to Member 1&apos;s shared{" "}
              <code className="rounded bg-shelter-sage px-1.5 py-0.5 text-xs">
                AuthContext
              </code>{" "}
              during integration.
            </p>

            <div className="mt-6 flex flex-wrap justify-end gap-2.5">
              <SecondaryButton onClick={() => setLogoutModalOpen(false)}>
                Cancel
              </SecondaryButton>
              <PrimaryButton
                onClick={() => setLogoutModalOpen(false)}
                leftIcon={<LogOut className="h-4 w-4" strokeWidth={1.75} />}
              >
                Acknowledge
              </PrimaryButton>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
