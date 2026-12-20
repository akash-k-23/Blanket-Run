import { formatDateTime } from "../../../utils/format";
import { Badge } from "../../../components";

export function HandoverTimeline({ entries = [] }) {
  if (!entries.length) {
    return (
      <p className="text-sm text-muted">
        No ledger entries recorded for this handover yet.
      </p>
    );
  }

  return (
    <div className="cl-timeline">
      {entries.map((entry) => {
        const deltas = Object.entries(entry.qty_deltas || {});
        return (
          <div key={entry.entry_id || entry.entry_number} className="cl-timeline-item">
            <div className="cl-timeline-head">
              <div className="cl-actions-row">
                <Badge variant="sage">#{entry.entry_number}</Badge>
                <strong>{entry.event_type}</strong>
                <Badge variant="neutral">{entry.actor_role}</Badge>
              </div>
              <span className="text-xs text-muted">
                {formatDateTime(entry.occurred_at || entry.created_at)}
              </span>
            </div>

            {deltas.length > 0 && (
              <div
                className="cl-actions-row"
                style={{ marginTop: "0.5rem" }}
              >
                {deltas.map(([state, delta]) => (
                  <Badge
                    key={state}
                    variant={delta > 0 ? "success" : "warning"}
                    dot={false}
                  >
                    {state}: {delta > 0 ? `+${delta}` : delta}
                  </Badge>
                ))}
              </div>
            )}

            {entry.metadata?.evidence_note && (
              <p className="text-sm" style={{ marginTop: "0.5rem", marginBottom: 0 }}>
                <strong>Evidence:</strong> {entry.metadata.evidence_note}
              </p>
            )}

            <div className="cl-mono text-muted" style={{ marginTop: "0.5rem" }}>
              hash: {String(entry.entry_hash || "").slice(0, 24)}…
            </div>
          </div>
        );
      })}
    </div>
  );
}
