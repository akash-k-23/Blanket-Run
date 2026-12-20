/**
 * Demonstration data ONLY for Phase 5 – Priority Feed.
 * All read/unread interactions run against local React state.
 * Replace with Member 3 priority & alert API feeds in the integration phase.
 */

export type PriorityCategory =
  | "Shelter Request"
  | "Incoming Donation"
  | "Weather Alert"
  | "Inventory Update";

export type PriorityUrgency = "critical" | "high" | "medium" | "low";

export interface PriorityFeedItem {
  id: string;
  title: string;
  shortDescription: string;
  fullDescription: string;
  category: PriorityCategory;
  urgency: PriorityUrgency;
  createdAt: string; // ISO string for deterministic sorting
  dateLabel: string;
  isRead: boolean;
  relatedRequirementId?: string;
  relatedDonationId?: string;
  targetRoute: "/shelters/requirements" | "/shelters/cold-night" | "/shelters";
  targetLabel: string;
}

export const PRIORITY_URGENCY_RANK: Record<PriorityUrgency, number> = {
  critical: 4,
  high: 3,
  medium: 2,
  low: 1,
};

export const INITIAL_PRIORITY_FEED: PriorityFeedItem[] = [
  {
    id: "PF-1001",
    title: "Critical blanket requirement",
    shortDescription:
      "A nearby shelter has reported an urgent blanket requirement.",
    fullDescription:
      "Northside Shelter Zone has an urgent deficit of 70 heavy thermal wool blankets for overnight beds ahead of tonight's cold-weather forecast. Prioritize donor reservations and dispatch coordination for this request.",
    category: "Shelter Request",
    urgency: "critical",
    createdAt: "2026-12-20T08:45:00",
    dateLabel: "Dec 20, 2026 · 08:45 AM",
    isRead: false,
    relatedRequirementId: "REQ-2041",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1002",
    title: "Cold temperature warning",
    shortDescription: "Low overnight temperatures are expected.",
    fullDescription:
      "Forecast lows around 4°C are expected in the shelter zone tonight with wind chill making outdoor conditions feel closer to 3°C. Review open blanket and jacket requests and stage additional reserve items prior to evening intake.",
    category: "Weather Alert",
    urgency: "critical",
    createdAt: "2026-12-20T08:30:00",
    dateLabel: "Dec 20, 2026 · 08:30 AM",
    isRead: false,
    targetRoute: "/shelters/cold-night",
    targetLabel: "Open Cold-Night Monitor",
  },
  {
    id: "PF-1005",
    title: "Emergency overflow blankets needed",
    shortDescription:
      "Overflow warming wing opened for projected late-December drop.",
    fullDescription:
      "Additional capacity has been opened for overnight guests, raising immediate demand for 70 clean thermal blankets. Early confirmation from verified donors will prevent shortages before Dec 28.",
    category: "Shelter Request",
    urgency: "critical",
    createdAt: "2026-12-20T07:45:00",
    dateLabel: "Dec 20, 2026 · 07:45 AM",
    isRead: false,
    relatedRequirementId: "REQ-2047",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1003",
    title: "Donation reservation confirmed",
    shortDescription:
      "Verified donor reserved insulated jackets for shelter dispatch.",
    fullDescription:
      "A verified community donor confirmed reservation of 30 insulated adult winter jackets matched against active shelter demand. Prepare intake desk staff to acknowledge physical handover once dispatched.",
    category: "Incoming Donation",
    urgency: "high",
    createdAt: "2026-12-20T07:10:00",
    dateLabel: "Dec 20, 2026 · 07:10 AM",
    isRead: false,
    relatedRequirementId: "REQ-2042",
    relatedDonationId: "DON-5108",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1006",
    title: "High cold-night wind advisory",
    shortDescription:
      "Steady wind chill expected to persist through Tuesday evening.",
    fullDescription:
      "Cool daytime highs between 10°C and 12°C combined with 12 km/h winds may increase guest reliance on wind-resistant outer jackets. Monitor updated forecast timestamps inside the Cold-Night Monitor.",
    category: "Weather Alert",
    urgency: "high",
    createdAt: "2026-12-20T06:15:00",
    dateLabel: "Dec 20, 2026 · 06:15 AM",
    isRead: false,
    targetRoute: "/shelters/cold-night",
    targetLabel: "Open Cold-Night Monitor",
  },
  {
    id: "PF-1007",
    title: "Family winter jackets requested",
    shortDescription:
      "Waterproof outer shells prioritized for evening family intake.",
    fullDescription:
      "Shelter intake teams flagged 50 remaining waterproof adult and youth outer shells needed by Dec 27. This request currently has no fulfilled units logged yet.",
    category: "Shelter Request",
    urgency: "high",
    createdAt: "2026-12-19T19:20:00",
    dateLabel: "Dec 19, 2026 · 07:20 PM",
    isRead: false,
    relatedRequirementId: "REQ-2044",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1008",
    title: "Outgoing donor batch in transit",
    shortDescription:
      "Dispatched blanket shipment scheduled to arrive this afternoon.",
    fullDescription:
      "Donation batch DON-5104 containing 30 thermal blankets has moved to in-transit status. Shelter verification staff should keep handover confirmation ready upon delivery.",
    category: "Incoming Donation",
    urgency: "high",
    createdAt: "2026-12-19T16:40:00",
    dateLabel: "Dec 19, 2026 · 04:40 PM",
    isRead: true,
    relatedRequirementId: "REQ-2041",
    relatedDonationId: "DON-5104",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1009",
    title: "Thermal blanket stock below threshold",
    shortDescription:
      "On-hand reserve count dipped under recommended cold-night buffer.",
    fullDescription:
      "Demonstration inventory alert: available reserve wool blankets fell below the shelter's seasonal target following overnight intake. Review Dashboard fulfilment progress to balance upcoming demand.",
    category: "Inventory Update",
    urgency: "high",
    createdAt: "2026-12-19T14:15:00",
    dateLabel: "Dec 19, 2026 · 02:15 PM",
    isRead: false,
    targetRoute: "/shelters",
    targetLabel: "Open Dashboard",
  },
  {
    id: "PF-1004",
    title: "Jacket stock updated",
    shortDescription:
      "Regional jacket availability count refreshed after intake audit.",
    fullDescription:
      "A routine demonstration inventory update logged 20 freshly inspected insulated jackets ready for allocation across open adult winter requirements.",
    category: "Inventory Update",
    urgency: "medium",
    createdAt: "2026-12-19T11:50:00",
    dateLabel: "Dec 19, 2026 · 11:50 AM",
    isRead: true,
    targetRoute: "/shelters",
    targetLabel: "Open Dashboard",
  },
  {
    id: "PF-1010",
    title: "Overnight cooling notice",
    shortDescription:
      "Clear intervals after midnight may accelerate temperature drop.",
    fullDescription:
      "Mild evening conditions may give way to sharper cooling after 12:00 AM around exposed outdoor entrances. Keep monitoring weather freshness ahead of late intake.",
    category: "Weather Alert",
    urgency: "medium",
    createdAt: "2026-12-19T09:45:00",
    dateLabel: "Dec 19, 2026 · 09:45 AM",
    isRead: true,
    targetRoute: "/shelters/cold-night",
    targetLabel: "Open Cold-Night Monitor",
  },
  {
    id: "PF-1011",
    title: "Partial blanket batch received",
    shortDescription:
      "10 fleece blankets delivered by individual community donor.",
    fullDescription:
      "Donation DON-5099 was logged at reception and partially satisfied requirement REQ-2045. Thirty additional blankets remain open for fulfilment.",
    category: "Incoming Donation",
    urgency: "medium",
    createdAt: "2026-12-18T17:10:00",
    dateLabel: "Dec 18, 2026 · 05:10 PM",
    isRead: true,
    relatedRequirementId: "REQ-2045",
    relatedDonationId: "DON-5099",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1012",
    title: "Reserve wool blanket request",
    shortDescription:
      "Overflow reserve request logged for upcoming holiday intake.",
    fullDescription:
      "Forty reserve blankets were requested for the warming lounge and emergency beds needed by Dec 26. Ten units have already been delivered.",
    category: "Shelter Request",
    urgency: "medium",
    createdAt: "2026-12-18T13:25:00",
    dateLabel: "Dec 18, 2026 · 01:25 PM",
    isRead: true,
    relatedRequirementId: "REQ-2045",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1013",
    title: "Youth jacket allocation completed",
    shortDescription:
      "Full batch of 30 compact winter jackets confirmed delivered.",
    fullDescription:
      "Donation DON-5092 completed requirement REQ-2046 with all 30 youth-sized jackets checked in, verified, and staged for outreach kit distribution.",
    category: "Incoming Donation",
    urgency: "low",
    createdAt: "2026-12-18T11:20:00",
    dateLabel: "Dec 18, 2026 · 11:20 AM",
    isRead: true,
    relatedRequirementId: "REQ-2046",
    relatedDonationId: "DON-5092",
    targetRoute: "/shelters/requirements",
    targetLabel: "View Requirement",
  },
  {
    id: "PF-1014",
    title: "Routine inventory count synced",
    shortDescription:
      "Weekly shelter supply summary reconciled cleanly with no discrepancies.",
    fullDescription:
      "Demonstration reconciliation check confirmed that logged blanket and jacket receipts match shelter storage counts. Next routine audit scheduled for next Monday.",
    category: "Inventory Update",
    urgency: "low",
    createdAt: "2026-12-17T15:00:00",
    dateLabel: "Dec 17, 2026 · 03:00 PM",
    isRead: true,
    targetRoute: "/shelters",
    targetLabel: "Open Dashboard",
  },
];
