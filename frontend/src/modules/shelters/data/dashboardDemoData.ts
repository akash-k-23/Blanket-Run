import type { RequirementItemCategory, UrgencyLevel } from "../types";

/**
 * Demonstration data ONLY for Phase 2 UI development.
 * No live API calls are made here; replace with service hooks during backend integration.
 */

export interface DashboardStatItem {
  id: "blankets" | "jackets" | "pending" | "delivered";
  title: string;
  value: number;
  supportingText: string;
  accent: "forest" | "amber" | "neutral-slate" | "sage";
}

export const DEMO_DASHBOARD_STATS: DashboardStatItem[] = [
  {
    id: "blankets",
    title: "Required Blankets",
    value: 240,
    supportingText: "Total blankets requested.",
    accent: "forest",
  },
  {
    id: "jackets",
    title: "Required Jackets",
    value: 180,
    supportingText: "Total jackets requested.",
    accent: "amber",
  },
  {
    id: "pending",
    title: "Pending Donations",
    value: 85,
    supportingText: "Awaiting fulfilment.",
    accent: "neutral-slate",
  },
  {
    id: "delivered",
    title: "Delivered Resources",
    value: 335,
    supportingText: "Successfully received.",
    accent: "sage",
  },
];

export interface DemoWeatherSnapshot {
  locationLabel: string;
  currentTempC: number | null;
  forecastLowC: number | null;
  forecastHighC?: number | null;
  condition: string;
  windSpeedKph: number | null;
  humidityPct: number | null;
  urgency: UrgencyLevel | null;
  lastUpdated: string;
  monitoringStatus: string;
  freshness: "fresh" | "stale" | "offline";
  advisoryMessage: string;
}

export const DEMO_WEATHER_SNAPSHOT: DemoWeatherSnapshot = {
  locationLabel: "Northside Shelter Zone",
  currentTempC: 6,
  forecastLowC: 4,
  condition: "Cold",
  windSpeedKph: 12,
  humidityPct: 68,
  urgency: "critical",
  lastUpdated: "Dec 20, 2026 · 08:30 AM",
  monitoringStatus: "Active Monitoring",
  freshness: "fresh",
  advisoryMessage:
    "Cold temperatures may increase the urgency of your shelter requirements. Prepare additional winter resources.",
};

export interface DemoRequirementProgress {
  id: RequirementItemCategory;
  label: string;
  required: number;
  fulfilled: number;
  remaining: number;
  progressPct: number;
  barColorClass: string;
  trackTintClass: string;
}

export const DEMO_REQUIREMENT_PROGRESS: DemoRequirementProgress[] = [
  {
    id: "blanket",
    label: "Blankets",
    required: 240,
    fulfilled: 150,
    remaining: 90,
    progressPct: 62.5,
    barColorClass: "bg-shelter-forest",
    trackTintClass: "bg-shelter-sage",
  },
  {
    id: "jacket",
    label: "Jackets",
    required: 180,
    fulfilled: 100,
    remaining: 80,
    progressPct: 55.6,
    barColorClass: "bg-shelter-amber",
    trackTintClass: "bg-shelter-amber/20",
  },
];

export interface DemoUrgentRequirement {
  id: string;
  itemType: "Blankets" | "Jackets";
  category: RequirementItemCategory;
  requiredQty: number;
  remainingQty: number;
  urgency: UrgencyLevel;
  neededBy: string;
  note: string;
}

export const DEMO_URGENT_REQUIREMENTS: DemoUrgentRequirement[] = [
  {
    id: "REQ-2041",
    itemType: "Blankets",
    category: "blanket",
    requiredQty: 120,
    remainingQty: 54,
    urgency: "critical",
    neededBy: "Dec 21, 2026",
    note: "Overnight capacity surge expected below 5°C.",
  },
  {
    id: "REQ-2038",
    itemType: "Jackets",
    category: "jacket",
    requiredQty: 90,
    remainingQty: 42,
    urgency: "high",
    neededBy: "Dec 22, 2026",
    note: "Insulated adult winter jackets prioritized.",
  },
  {
    id: "REQ-2034",
    itemType: "Blankets",
    category: "blanket",
    requiredQty: 60,
    remainingQty: 18,
    urgency: "moderate",
    neededBy: "Dec 24, 2026",
    note: "Reserve thermal wool stock for intake desk.",
  },
];

export type DemoActivityStatus =
  | "Delivered"
  | "Pending"
  | "In Transit"
  | "Updated";

export interface DemoActivityEntry {
  id: string;
  dateTime: string;
  activity: string;
  requirementId: string;
  item: string;
  quantity: string;
  status: DemoActivityStatus;
}

export const DEMO_RECENT_ACTIVITY: DemoActivityEntry[] = [
  {
    id: "ACT-901",
    dateTime: "Dec 20 · 08:30 AM",
    activity: "Cold-Night trigger recalculated",
    requirementId: "REQ-2041",
    item: "Blankets",
    quantity: "—",
    status: "Updated",
  },
  {
    id: "ACT-900",
    dateTime: "Dec 19 · 06:45 PM",
    activity: "Donation batch verified at intake",
    requirementId: "REQ-2034",
    item: "Blankets",
    quantity: "42 units",
    status: "Delivered",
  },
  {
    id: "ACT-899",
    dateTime: "Dec 19 · 02:15 PM",
    activity: "Donor shipment dispatched",
    requirementId: "REQ-2038",
    item: "Jackets",
    quantity: "30 units",
    status: "In Transit",
  },
  {
    id: "ACT-898",
    dateTime: "Dec 18 · 05:10 PM",
    activity: "New jacket allocation reserved",
    requirementId: "REQ-2038",
    item: "Jackets",
    quantity: "55 units",
    status: "Pending",
  },
  {
    id: "ACT-897",
    dateTime: "Dec 18 · 11:20 AM",
    activity: "Winter supply handover confirmed",
    requirementId: "REQ-2029",
    item: "Blankets",
    quantity: "60 units",
    status: "Delivered",
  },
];
