import { Badge } from "../../../components";

const SEGMENTS = [
  { key: "available_qty", label: "Available", short: "A", cls: "available" },
  { key: "reserved_qty", label: "Reserved", short: "R", cls: "reserved" },
  { key: "in_transit_qty", label: "In transit", short: "T", cls: "in_transit" },
  { key: "delivered_qty", label: "Delivered", short: "D", cls: "delivered" },
  { key: "unaccounted_qty", label: "Unaccounted", short: "U", cls: "unaccounted" },
  { key: "withdrawn_qty", label: "Withdrawn", short: "W", cls: "withdrawn" },
  { key: "lost_qty", label: "Lost", short: "L", cls: "lost" },
];

export function StockBalanceBar({ lot, showLegend = true }) {
  const total = Math.max(0, Number(lot.total_registered_qty || 0));
  const sum = SEGMENTS.reduce((acc, seg) => acc + Number(lot[seg.key] || 0), 0);
  const balanced = lot.is_balanced !== undefined ? lot.is_balanced : sum === total;

  return (
    <div className="balance-widget">
      <div className="balance-header">
        <span className="balance-equation">
          {total} = {SEGMENTS.map((s) => `${s.short}:${lot[s.key] || 0}`).join(" + ")}
        </span>
        <Badge variant={balanced ? "success" : "danger"} dot={false}>
          {balanced ? "Balanced" : `Drift (${sum} != ${total})`}
        </Badge>
      </div>

      <div className="balance-track" role="img" aria-label={`7-state breakdown for ${total} units`}>
        {total > 0 &&
          SEGMENTS.map((seg) => {
            const value = Number(lot[seg.key] || 0);
            if (value <= 0) return null;
            const widthPct = (value / total) * 100;
            return (
              <span
                key={seg.key}
                className={`balance-seg balance-seg--${seg.cls}`}
                style={{ width: `${widthPct}%` }}
                title={`${seg.label}: ${value}`}
              />
            );
          })}
      </div>

      {showLegend && (
        <div className="balance-legend">
          {SEGMENTS.map((seg) => {
            const value = Number(lot[seg.key] || 0);
            if (value === 0 && total > 0 && ["unaccounted_qty", "lost_qty"].includes(seg.key)) {
              return null;
            }
            return (
              <span key={seg.key} className="balance-legend-item">
                <span className={`balance-dot balance-seg--${seg.cls}`} aria-hidden="true" />
                <span>
                  {seg.label}: <strong>{value}</strong>
                </span>
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}
