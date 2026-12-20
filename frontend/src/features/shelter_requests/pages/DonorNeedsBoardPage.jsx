import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Flame } from "lucide-react";
import { Alert, Badge, Button, Card, CardBody, EmptyState, PageLoader } from "../../../components";
import { shelterRequestsApi } from "../../../api/shelterRequestsApi";
import { ReserveStockModal } from "../../inventory/components/ReserveStockModal";

const URGENCY_BADGE = {
  critical: "danger",
  high: "warning",
  moderate: "info",
  low: "success",
};

export function DonorNeedsBoardPage() {
  const [shelters, setShelters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reserveTarget, setReserveTarget] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await shelterRequestsApi.getPriorityFeed();
      setShelters(res?.data?.items || []);
    } catch (err) {
      setError(err.message || "Could not load shelter priority feed.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <PageLoader label="Loading urgent shelter needs..." />;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div>
        <h1 style={{ fontFamily: "var(--font-display)", fontSize: "var(--text-2xl)", color: "var(--color-forest)", fontWeight: 700 }}>
          Urgent Shelter Needs Board
        </h1>
        <p className="text-sm text-muted" style={{ marginTop: "0.25rem" }}>
          Verified shelters sorted by live Cold-Night Trigger urgency so the coldest shelters receive blankets first.
        </p>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {shelters.length === 0 ? (
        <Card>
          <EmptyState
            icon={Flame}
            title="No open shelter requirements yet"
            description="When verified shelters post blanket or jacket requests, they appear here sorted by weather urgency."
          />
        </Card>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(340px, 1fr))", gap: "1rem" }}>
          {shelters.map((item) => (
            <Card key={item.shelter_id}>
              <CardBody style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem" }}>
                  <div>
                    <h2 className="card-title">{item.shelter_id}</h2>
                    <div className="text-xs text-muted">
                      {item.min_forecast_temp_c !== null && item.min_forecast_temp_c !== undefined
                        ? `Forecast low: ${item.min_forecast_temp_c}°C`
                        : "Weather forecast pending"}
                    </div>
                  </div>
                  <Badge variant={URGENCY_BADGE[item.urgency_level] || "neutral"}>
                    {String(item.urgency_level || "low").toUpperCase()} ({Math.round(item.urgency_score || 0)})
                  </Badge>
                </div>

                {item.is_cold_night_triggered && (
                  <Alert variant="warning">Cold-Night Trigger active at this shelter.</Alert>
                )}
                {item.is_weather_stale && (
                  <Alert variant="info">Weather data is stale; preserving last known urgency.</Alert>
                )}

                <div className="text-sm text-muted">
                  Remaining need:{" "}
                  <strong style={{ color: "var(--color-charcoal)" }}>
                    {item.total_quantity_remaining}
                  </strong>{" "}
                  unit(s) across {item.active_requirements_count} open request(s)
                </div>

                <Button
                  variant="primary"
                  size="sm"
                  onClick={() =>
                    setReserveTarget({
                      shelterId: item.shelter_id,
                      shelterName: item.shelter_id,
                      shelterRequestId: "",
                      itemType: "",
                      suggestedQty: item.total_quantity_remaining || 1,
                    })
                  }
                >
                  <ArrowUpRight size={14} aria-hidden="true" />
                  Reserve stock
                </Button>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      <ReserveStockModal
        open={Boolean(reserveTarget)}
        shelterId={reserveTarget?.shelterId || ""}
        shelterName={reserveTarget?.shelterName || ""}
        shelterRequestId={reserveTarget?.shelterRequestId || ""}
        itemType={reserveTarget?.itemType || ""}
        suggestedQty={reserveTarget?.suggestedQty || ""}
        onClose={() => setReserveTarget(null)}
        onReserved={async (res) => {
          setNotice(`Reserved ${res.reserved_qty} ${res.item_type.toLowerCase()}(s) for ${reserveTarget?.shelterName}.`);
          await load();
        }}
      />
    </div>
  );
}
