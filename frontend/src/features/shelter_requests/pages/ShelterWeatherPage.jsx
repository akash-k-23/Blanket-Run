import { useCallback, useEffect, useState } from "react";
import { CloudSnow, RefreshCw } from "lucide-react";
import { Alert, Badge, Button, Card, CardBody, PageLoader } from "../../../components";
import { shelterRequestsApi } from "../../../api/shelterRequestsApi";

export function ShelterWeatherPage() {
  const [current, setCurrent] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [currRes, foreRes, histRes] = await Promise.all([
        shelterRequestsApi.getMyCurrentWeather(),
        shelterRequestsApi.getMyForecast(7),
        shelterRequestsApi.getMyWeatherHistory(12),
      ]);
      setCurrent(currRes?.data || null);
      setForecast(foreRes?.data || null);
      setHistory(histRes?.data?.records || []);
    } catch (err) {
      setError(err.message || "Unable to fetch live weather data for your shelter.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <PageLoader label="Fetching live Open-Meteo weather..." />;

  const weather = current?.weather?.current;
  const meta = current?.weather?.metadata;
  const ctx = current?.context;
  const days = forecast?.forecast?.days || [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <h1 style={{ fontFamily: "var(--font-display)", fontSize: "var(--text-2xl)", color: "var(--color-forest)", fontWeight: 700 }}>
            Live Cold-Night Weather
          </h1>
          <p className="text-sm text-muted" style={{ marginTop: "0.25rem" }}>
            {ctx?.shelter_name || "Your shelter"} · {ctx?.city || ""} ({ctx?.coordinates?.latitude}, {ctx?.coordinates?.longitude})
          </p>
        </div>
        <Button variant="secondary" onClick={load}>
          <RefreshCw size={15} aria-hidden="true" />
          Refresh weather
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {meta?.is_stale && (
        <Alert variant="warning">
          Weather data is marked stale. Last known temperature and urgency are preserved.
        </Alert>
      )}

      {weather && (
        <Card>
          <CardBody style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
              <CloudSnow size={36} style={{ color: "var(--color-forest)" }} />
              <div>
                <div style={{ fontSize: "2rem", fontWeight: 700, fontFamily: "var(--font-display)" }}>
                  {weather.temperature_c}°C
                </div>
                <div className="text-sm text-muted">
                  Feels like {weather.feels_like_c ?? "—"}°C · {weather.condition || "Observed"} · Wind {weather.wind_kph ?? "—"} km/h
                </div>
              </div>
            </div>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
              <Badge variant={weather.temperature_c <= 4 ? "danger" : weather.temperature_c <= 8 ? "warning" : "info"}>
                {weather.temperature_c <= 4 ? "Critical Cold" : weather.temperature_c <= 8 ? "High Cold Risk" : "Normal"}
              </Badge>
              <Badge variant="neutral" dot={false}>
                Source: {meta?.source || "open_meteo"}
              </Badge>
            </div>
          </CardBody>
        </Card>
      )}

      {days.length > 0 && (
        <Card>
          <CardBody>
            <h2 className="card-title" style={{ marginBottom: "0.75rem" }}>7-Day Overnight Forecast</h2>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(135px, 1fr))", gap: "0.65rem" }}>
              {days.map((d) => (
                <div
                  key={d.date}
                  style={{
                    border: "1px solid var(--color-border)",
                    borderRadius: "var(--radius-md)",
                    padding: "0.65rem",
                    background: "var(--color-surface-subtle)",
                    fontSize: "var(--text-sm)",
                  }}
                >
                  <div className="text-xs text-muted">{d.date}</div>
                  <div style={{ fontWeight: 700, marginTop: "0.2rem" }}>
                    Low: {d.min_temp_c}°C
                  </div>
                  <div className="text-xs text-muted">High: {d.max_temp_c}°C</div>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      )}

      <Card>
        <CardBody>
          <h2 className="card-title" style={{ marginBottom: "0.75rem" }}>Recent Stored Observations</h2>
          {history.length === 0 ? (
            <p className="text-sm text-muted">No stored weather records yet.</p>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="inv-table">
                <thead>
                  <tr>
                    <th>Observed At</th>
                    <th>Temp (°C)</th>
                    <th>Forecast Low (°C)</th>
                    <th>Source</th>
                    <th>Stale</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((rec, idx) => (
                    <tr key={rec.id || idx}>
                      <td className="text-xs">{new Date(rec.fetched_at).toLocaleString()}</td>
                      <td>{rec.temperature_c ?? "—"}</td>
                      <td>{rec.min_forecast_temp_c ?? "—"}</td>
                      <td>{rec.source}</td>
                      <td>{rec.is_stale ? "Yes" : "No"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
