/**
 * Demonstration data ONLY for Phase 3 – My Requirements Management.
 * All CRUD interactions run against local React state in the browser.
 * Replace with Member 3 API service calls (`/api/v1/requirements/*`) in integration phase.
 */

export type RequirementItemLabel = "Blankets" | "Jackets";
export type RequirementUrgency = "critical" | "high" | "medium" | "low";
export type ManagedRequirementStatus =
  | "open"
  | "partially_fulfilled"
  | "fulfilled"
  | "expired";

export interface RequirementActivityItem {
  id: string;
  timestamp: string;
  title: string;
  detail: string;
}

export interface ManagedRequirement {
  id: string;
  itemType: RequirementItemLabel;
  requiredQty: number;
  fulfilledQty: number;
  neededBy: string; // YYYY-MM-DD
  createdAt: string; // YYYY-MM-DD
  urgency: RequirementUrgency;
  status: ManagedRequirementStatus;
  notes: string;
  timeline: RequirementActivityItem[];
}

export const URGENCY_RANK: Record<RequirementUrgency, number> = {
  critical: 4,
  high: 3,
  medium: 2,
  low: 1,
};

export function getRemainingQty(
  req: Pick<ManagedRequirement, "requiredQty" | "fulfilledQty">
): number {
  return Math.max(0, req.requiredQty - req.fulfilledQty);
}

export function getFulfilmentPct(
  req: Pick<ManagedRequirement, "requiredQty" | "fulfilledQty">
): number {
  if (req.requiredQty <= 0) return 0;
  return Math.min(100, (req.fulfilledQty / req.requiredQty) * 100);
}

export function deriveRequirementStatus(
  requiredQty: number,
  fulfilledQty: number,
  currentStatus?: ManagedRequirementStatus
): ManagedRequirementStatus {
  if (currentStatus === "expired" && fulfilledQty < requiredQty) {
    return "expired";
  }
  if (fulfilledQty >= requiredQty && requiredQty > 0) return "fulfilled";
  if (fulfilledQty > 0) return "partially_fulfilled";
  return "open";
}

export function generateNextRequirementId(
  existing: ManagedRequirement[]
): string {
  const maxNum = existing.reduce((max, item) => {
    const match = item.id.match(/REQ-(\d+)/);
    const num = match ? parseInt(match[1], 10) : 0;
    return Number.isFinite(num) ? Math.max(max, num) : max;
  }, 2048);
  return `REQ-${maxNum + 1}`;
}

export function formatShortDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(parsed);
}

export const INITIAL_DEMO_REQUIREMENTS: ManagedRequirement[] = [
  {
    id: "REQ-2041",
    itemType: "Blankets",
    requiredQty: 100,
    fulfilledQty: 30,
    neededBy: "2026-12-24",
    createdAt: "2026-12-18",
    urgency: "critical",
    status: "partially_fulfilled",
    notes:
      "Heavy thermal wool blankets prioritized for overnight shelter wing ahead of the sub-5°C forecast.",
    timeline: [
      {
        id: "t-2041-3",
        timestamp: "Dec 20, 2026 · 08:30 AM",
        title: "Cold-Night urgency escalated",
        detail: "Forecast low dropped to 4°C; requirement flagged Critical.",
      },
      {
        id: "t-2041-2",
        timestamp: "Dec 19, 2026 · 04:15 PM",
        title: "Partial fulfilment confirmed",
        detail: "30 blankets verified and logged into shelter storage.",
      },
      {
        id: "t-2041-1",
        timestamp: "Dec 18, 2026 · 10:05 AM",
        title: "Requirement created",
        detail: "Requested 100 blankets needed by Dec 24, 2026.",
      },
    ],
  },
  {
    id: "REQ-2042",
    itemType: "Jackets",
    requiredQty: 80,
    fulfilledQty: 20,
    neededBy: "2026-12-25",
    createdAt: "2026-12-17",
    urgency: "high",
    status: "partially_fulfilled",
    notes:
      "Mixed adult sizes (M–XXL), wind-resistant and insulated preferred.",
    timeline: [
      {
        id: "t-2042-2",
        timestamp: "Dec 19, 2026 · 01:40 PM",
        title: "First batch received",
        detail: "20 insulated winter jackets checked in at reception.",
      },
      {
        id: "t-2042-1",
        timestamp: "Dec 17, 2026 · 02:20 PM",
        title: "Requirement created",
        detail: "Requested 80 jackets needed by Dec 25, 2026.",
      },
    ],
  },
  {
    id: "REQ-2043",
    itemType: "Blankets",
    requiredQty: 60,
    fulfilledQty: 60,
    neededBy: "2026-12-22",
    createdAt: "2026-12-14",
    urgency: "medium",
    status: "fulfilled",
    notes: "Standard fleece blankets for daytime warming lounge.",
    timeline: [
      {
        id: "t-2043-3",
        timestamp: "Dec 19, 2026 · 06:45 PM",
        title: "Requirement fulfilled",
        detail: "Final 60/60 blankets confirmed received.",
      },
      {
        id: "t-2043-2",
        timestamp: "Dec 16, 2026 · 11:30 AM",
        title: "Donor reservation active",
        detail: "Local community drive committed full quantity.",
      },
      {
        id: "t-2043-1",
        timestamp: "Dec 14, 2026 · 09:00 AM",
        title: "Requirement created",
        detail: "Requested 60 blankets needed by Dec 22, 2026.",
      },
    ],
  },
  {
    id: "REQ-2044",
    itemType: "Jackets",
    requiredQty: 50,
    fulfilledQty: 0,
    neededBy: "2026-12-27",
    createdAt: "2026-12-19",
    urgency: "high",
    status: "open",
    notes: "Waterproof outer shells needed for families arriving in evening intake.",
    timeline: [
      {
        id: "t-2044-1",
        timestamp: "Dec 19, 2026 · 09:15 AM",
        title: "Requirement created",
        detail: "Published open request for 50 winter jackets.",
      },
    ],
  },
  {
    id: "REQ-2045",
    itemType: "Blankets",
    requiredQty: 40,
    fulfilledQty: 10,
    neededBy: "2026-12-26",
    createdAt: "2026-12-16",
    urgency: "medium",
    status: "partially_fulfilled",
    notes: "Extra reserve stock for emergency overflow beds.",
    timeline: [
      {
        id: "t-2045-2",
        timestamp: "Dec 18, 2026 · 03:05 PM",
        title: "Partial handover logged",
        detail: "10 blankets delivered by individual donor drop-off.",
      },
      {
        id: "t-2045-1",
        timestamp: "Dec 16, 2026 · 05:10 PM",
        title: "Requirement created",
        detail: "Requested 40 blankets needed by Dec 26, 2026.",
      },
    ],
  },
  {
    id: "REQ-2046",
    itemType: "Jackets",
    requiredQty: 30,
    fulfilledQty: 30,
    neededBy: "2026-12-21",
    createdAt: "2026-12-12",
    urgency: "low",
    status: "fulfilled",
    notes: "Youth and compact sizes for outreach kit distribution.",
    timeline: [
      {
        id: "t-2046-2",
        timestamp: "Dec 18, 2026 · 11:20 AM",
        title: "Fulfilment completed",
        detail: "All 30 jackets confirmed delivered and distributed.",
      },
      {
        id: "t-2046-1",
        timestamp: "Dec 12, 2026 · 01:00 PM",
        title: "Requirement created",
        detail: "Requested 30 jackets needed by Dec 21, 2026.",
      },
    ],
  },
  {
    id: "REQ-2047",
    itemType: "Blankets",
    requiredQty: 70,
    fulfilledQty: 0,
    neededBy: "2026-12-28",
    createdAt: "2026-12-20",
    urgency: "critical",
    status: "open",
    notes:
      "Immediate Cold-Night replenishment request to cover projected late-December drop.",
    timeline: [
      {
        id: "t-2047-1",
        timestamp: "Dec 20, 2026 · 07:45 AM",
        title: "Requirement created",
        detail: "Opened Critical request for 70 thermal blankets.",
      },
    ],
  },
  {
    id: "REQ-2048",
    itemType: "Jackets",
    requiredQty: 20,
    fulfilledQty: 0,
    neededBy: "2026-12-29",
    createdAt: "2026-12-15",
    urgency: "low",
    status: "open",
    notes: "Backup jackets for walk-in clinic visitors.",
    timeline: [
      {
        id: "t-2048-1",
        timestamp: "Dec 15, 2026 · 04:00 PM",
        title: "Requirement created",
        detail: "Requested 20 jackets needed by Dec 29, 2026.",
      },
    ],
  },
];
