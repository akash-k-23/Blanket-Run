import {
  CloudSnow,
  Flame,
  History,
  LayoutDashboard,
  LogOut,
  PackageOpen,
  UserCircle2,
  type LucideIcon,
} from "lucide-react";

export interface ShelterNavItem {
  id:
    | "dashboard"
    | "requirements"
    | "cold-night"
    | "priority"
    | "weather-history"
    | "profile"
    | "logout";
  label: string;
  shortLabel?: string;
  to?: string;
  end?: boolean;
  icon: LucideIcon;
  section: "main" | "account";
  action?: "logout";
  description: string;
}

export const SHELTER_NAV_ITEMS: ShelterNavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    to: "/shelters",
    end: true,
    icon: LayoutDashboard,
    section: "main",
    description: "Shelter overview & nightly readiness",
  },
  {
    id: "requirements",
    label: "My Requirements",
    shortLabel: "Requirements",
    to: "/shelters/requirements",
    icon: PackageOpen,
    section: "main",
    description: "Blanket & jacket demand requests",
  },
  {
    id: "cold-night",
    label: "Cold-Night Monitor",
    shortLabel: "Cold-Night",
    to: "/shelters/cold-night",
    icon: CloudSnow,
    section: "main",
    description: "Forecast thresholds & freshness alerts",
  },
  {
    id: "priority",
    label: "Priority Feed",
    shortLabel: "Priority",
    to: "/shelters/priority",
    icon: Flame,
    section: "main",
    description: "Urgency-ranked shelter response queue",
  },
  {
    id: "weather-history",
    label: "Weather History",
    shortLabel: "History",
    to: "/shelters/weather-history",
    icon: History,
    section: "main",
    description: "Archived temperature & sync snapshots",
  },
  {
    id: "profile",
    label: "Profile",
    to: "/shelters/profile",
    icon: UserCircle2,
    section: "account",
    description: "Shelter identity & verification status",
  },
  {
    id: "logout",
    label: "Log Out",
    icon: LogOut,
    section: "account",
    action: "logout",
    description: "Sign out of shelter workspace",
  },
];

export function getActiveNavItem(pathname: string): ShelterNavItem {
  const normalized = pathname.replace(/\/+$/, "") || "/shelters";
  const exactMatch = SHELTER_NAV_ITEMS.find(
    (item) => item.to && item.to === normalized
  );
  if (exactMatch) return exactMatch;

  const prefixMatch = SHELTER_NAV_ITEMS.find(
    (item) => item.to && !item.end && normalized.startsWith(item.to)
  );
  return prefixMatch ?? SHELTER_NAV_ITEMS[0];
}
