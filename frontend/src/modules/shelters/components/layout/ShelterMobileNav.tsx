import { NavLink } from "react-router-dom";
import { SHELTER_NAV_ITEMS } from "../../config/navigation";
import { cn } from "../ui/cn";

const mobileItemIds = new Set([
  "dashboard",
  "requirements",
  "cold-night",
  "priority",
  "profile",
]);

/**
 * Fixed mobile bottom navigation bar (shown below `md` breakpoint).
 */
export function ShelterMobileNav() {
  const mobileItems = SHELTER_NAV_ITEMS.filter((item) =>
    mobileItemIds.has(item.id)
  );

  return (
    <nav
      aria-label="Mobile quick navigation"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-shelter-sage bg-shelter-white md:hidden"
    >
      <ul className="grid grid-cols-5 px-1 py-1.5">
        {mobileItems.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.id} className="min-w-0">
              <NavLink
                to={item.to ?? "/shelters"}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "flex flex-col items-center justify-center gap-1 rounded-xl px-1 py-1.5 text-[10px] font-semibold transition-colors",
                    isActive
                      ? "bg-shelter-sage text-shelter-forest"
                      : "text-shelter-charcoal/65 hover:text-shelter-charcoal"
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={cn(
                        "h-[18px] w-[18px]",
                        isActive ? "text-shelter-forest" : "text-shelter-charcoal/60"
                      )}
                      strokeWidth={isActive ? 2 : 1.75}
                      aria-hidden="true"
                    />
                    <span className="max-w-full truncate">
                      {item.shortLabel ?? item.label}
                    </span>
                  </>
                )}
              </NavLink>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
