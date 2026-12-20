import { useCallback, useEffect, useState } from "react";
import { Package } from "lucide-react";
import {
  Alert,
  Badge,
  Card,
  CardBody,
  EmptyState,
  Input,
  PageLoader,
  Select,
} from "../../../components";
import { inventoryApi } from "../../../api/inventoryApi";
import { StockBalanceBar } from "../components/StockBalanceBar";
import "../inventory.css";

export function AdminInventoryPage() {
  const [summary, setSummary] = useState(null);
  const [lots, setLots] = useState([]);
  const [itemFilter, setItemFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [summaryRes, lotsRes] = await Promise.all([
        inventoryApi.getSummary(),
        inventoryApi.listLots({ item_type: itemFilter || undefined, page_size: 100 }),
      ]);
      setSummary(summaryRes || null);
      setLots(lotsRes?.items || []);
    } catch (err) {
      setError(err.message || "Failed to load global inventory overview.");
    } finally {
      setLoading(false);
    }
  }, [itemFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filteredLots = lots.filter((lot) => {
    if (!search.trim()) return true;
    const term = search.trim().toLowerCase();
    return (
      lot.id.toLowerCase().includes(term) ||
      lot.donor_id.toLowerCase().includes(term) ||
      (lot.collection_point_name || "").toLowerCase().includes(term)
    );
  });

  if (loading) {
    return <PageLoader label="Loading global inventory..." />;
  }

  return (
    <div className="inv-page">
      <div className="inv-header">
        <div>
          <h1 className="inv-title">Global Inventory Overview</h1>
          <p className="inv-subtitle">
            Monitor all 7 custody states across every registered donation lot.
          </p>
        </div>
        {summary && (
          <Badge variant={summary.is_balanced ? "success" : "danger"}>
            {summary.is_balanced ? "All Lots Balanced" : "Balance Drift Detected"}
          </Badge>
        )}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {summary && (
        <div className="inv-stats-grid">
          <div className="inv-stat-card">
            <span className="inv-stat-label">Lots (Open / Closed)</span>
            <span className="inv-stat-value">
              {summary.open_lot_count} / {summary.closed_lot_count}
            </span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Total Registered</span>
            <span className="inv-stat-value inv-stat-value--forest">{summary.total_registered_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Available</span>
            <span className="inv-stat-value inv-stat-value--forest">{summary.available_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Reserved</span>
            <span className="inv-stat-value inv-stat-value--amber">{summary.reserved_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">In Transit</span>
            <span className="inv-stat-value">{summary.in_transit_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Delivered</span>
            <span className="inv-stat-value inv-stat-value--forest">{summary.delivered_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Unaccounted</span>
            <span className="inv-stat-value inv-stat-value--danger">{summary.unaccounted_qty}</span>
          </div>
          <div className="inv-stat-card">
            <span className="inv-stat-label">Withdrawn / Lost</span>
            <span className="inv-stat-value">
              {summary.withdrawn_qty} / {summary.lost_qty}
            </span>
          </div>
        </div>
      )}

      <div className="inv-filter-bar">
        <div className="inv-filter-item" style={{ flex: 1, minWidth: 240 }}>
          <Input
            label="Search lots"
            placeholder="Filter by lot ID, donor ID, or collection point..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="inv-filter-item">
          <Select
            label="Item type"
            value={itemFilter}
            onChange={(e) => setItemFilter(e.target.value)}
          >
            <option value="">All items</option>
            <option value="BLANKET">Blankets</option>
            <option value="JACKET">Jackets</option>
          </Select>
        </div>
      </div>

      {filteredLots.length === 0 ? (
        <Card>
          <EmptyState
            icon={Package}
            title="No matching inventory lots"
            description="Adjust your search filter or wait for donors to register winter stock."
          />
        </Card>
      ) : (
        <Card>
          <CardBody className="inv-table-wrap" style={{ padding: 0 }}>
            <table className="inv-table">
              <thead>
                <tr>
                  <th>Lot & Donor</th>
                  <th>Item</th>
                  <th>Collection Point</th>
                  <th style={{ minWidth: 290 }}>7-State Balance</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredLots.map((lot) => (
                  <tr key={lot.id}>
                    <td>
                      <div className="inv-mono">{lot.id}</div>
                      <div className="text-xs text-muted">{lot.donor_id}</div>
                    </td>
                    <td>
                      <strong>{lot.item_type}</strong>
                      <div className="text-xs text-muted">{lot.condition.replace("_", " ")}</div>
                    </td>
                    <td>{lot.collection_point_name || lot.collection_point_id}</td>
                    <td>
                      <StockBalanceBar lot={lot} showLegend={false} />
                    </td>
                    <td>
                      <Badge variant={lot.status === "OPEN" ? "info" : "neutral"}>
                        {lot.status}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
      )}
    </div>
  );
}
