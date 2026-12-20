import type {
  DemoActivityEntry,
  DemoActivityStatus,
} from "../../data/dashboardDemoData";
import { DashboardCard } from "../ui/DashboardCard";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";

export interface RecentActivityCardProps {
  entries: DemoActivityEntry[];
}

const activityToneMap: Record<DemoActivityStatus, BadgeTone> = {
  Delivered: "solid-forest",
  "In Transit": "forest",
  Pending: "amber-soft",
  Updated: "sage",
};

/**
 * Full-width Recent Activity card.
 * Renders a crisp clean table on tablet/desktop and stacked cards on mobile
 * so there is zero horizontal scrolling on small viewports.
 */
export function RecentActivityCard({ entries }: RecentActivityCardProps) {
  return (
    <DashboardCard
      padding="lg"
      title="Recent Activity"
      description="Latest requirement updates, shipments, and Cold-Night trigger checks."
      action={<StatusBadge tone="neutral">Demo Data</StatusBadge>}
    >
      {/* Desktop / Tablet Table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-shelter-sage text-[11px] font-semibold uppercase tracking-[0.08em] text-shelter-charcoal/55">
              <th className="pb-3 pr-4">Date &amp; Time</th>
              <th className="pb-3 pr-4">Activity</th>
              <th className="pb-3 pr-4">Requirement ID</th>
              <th className="pb-3 pr-4">Item</th>
              <th className="pb-3 pr-4">Quantity</th>
              <th className="pb-3 text-right">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-shelter-sage text-sm">
            {entries.map((entry) => (
              <tr
                key={entry.id}
                className="transition-colors duration-100 hover:bg-shelter-cream/60"
              >
                <td className="whitespace-nowrap py-3.5 pr-4 text-xs font-medium text-shelter-charcoal/70">
                  {entry.dateTime}
                </td>
                <td className="py-3.5 pr-4 font-medium text-shelter-charcoal">
                  {entry.activity}
                </td>
                <td className="whitespace-nowrap py-3.5 pr-4 font-mono text-xs font-semibold text-shelter-forest">
                  {entry.requirementId}
                </td>
                <td className="whitespace-nowrap py-3.5 pr-4 text-shelter-charcoal/80">
                  {entry.item}
                </td>
                <td className="whitespace-nowrap py-3.5 pr-4 tabular-nums text-shelter-charcoal/80">
                  {entry.quantity}
                </td>
                <td className="whitespace-nowrap py-3.5 text-right">
                  <StatusBadge tone={activityToneMap[entry.status]} dot>
                    {entry.status}
                  </StatusBadge>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile Stacked Cards */}
      <div className="space-y-3 md:hidden">
        {entries.map((entry) => (
          <article
            key={entry.id}
            className="rounded-xl border border-shelter-sage bg-shelter-cream/55 p-4"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-shelter-charcoal">
                  {entry.activity}
                </p>
                <p className="mt-0.5 text-[11px] font-medium text-shelter-charcoal/60">
                  {entry.dateTime}
                </p>
              </div>
              <StatusBadge tone={activityToneMap[entry.status]} dot>
                {entry.status}
              </StatusBadge>
            </div>

            <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-shelter-sage pt-3 text-xs">
              <div>
                <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
                  Req ID
                </dt>
                <dd className="mt-0.5 font-mono font-semibold text-shelter-forest">
                  {entry.requirementId}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
                  Item
                </dt>
                <dd className="mt-0.5 font-medium text-shelter-charcoal">
                  {entry.item}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] font-semibold uppercase tracking-wide text-shelter-charcoal/55">
                  Qty
                </dt>
                <dd className="mt-0.5 font-medium tabular-nums text-shelter-charcoal">
                  {entry.quantity}
                </dd>
              </div>
            </dl>
          </article>
        ))}
      </div>
    </DashboardCard>
  );
}
