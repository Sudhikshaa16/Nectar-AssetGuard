import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Eye,
  HeartPulse,
  Server,
  ShieldAlert,
} from "lucide-react";
import api from "../api/client";
import StatCard from "../components/StatCard";
import { HealthDistributionChart, SensorTrendChart } from "../components/AssetHealthChart";
import { AlertBanner, EmptyState, LoadingState } from "../components/LoadingState";
import { HealthBandBadge, StatusPill } from "../components/StatusBadge";

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [assets, setAssets] = useState([]);
  const [selectedAsset, setSelectedAsset] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async (trendAssetId = "") => {
    setLoading(true);
    setError("");
    try {
      const [sumRes, assetRes] = await Promise.all([
        api.get("/api/dashboard/summary", {
          params: trendAssetId ? { trend_asset_id: trendAssetId } : {},
        }),
        api.get("/api/assets"),
      ]);
      setSummary(sumRes.data);
      setAssets(assetRes.data);
      if (!trendAssetId && sumRes.data.trend_asset_id) {
        setSelectedAsset(sumRes.data.trend_asset_id);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load dashboard telemetry.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleAssetChange = (aid) => {
    setSelectedAsset(aid);
    loadDashboard(aid);
  };

  if (loading && !summary) return <LoadingState message="Loading live asset health metrics..." />;

  const kpis = summary?.kpis || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Operations Overview</h1>
          <p className="text-sm text-slate-500">
            Real-time fleet health, predictive risk estimates, and active maintenance workload.
          </p>
        </div>
        <button onClick={() => loadDashboard(selectedAsset)} className="btn-secondary self-start">
          Refresh Metrics
        </button>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Total Active Assets" value={kpis.total_assets ?? 0} subtitle={`${kpis.insufficient_data_assets ?? 0} awaiting baseline`} icon={Server} />
        <StatCard title="Good Health (80-100)" value={kpis.good_assets ?? 0} accent="green" icon={CheckCircle2} />
        <StatCard title="Watch Band (50-79)" value={kpis.watch_assets ?? 0} accent="amber" icon={Eye} />
        <StatCard title="Critical Health (0-49)" value={kpis.critical_assets ?? 0} accent="red" icon={ShieldAlert} />
        <StatCard
          title="Average Health Score"
          value={kpis.average_health_score !== null && kpis.average_health_score !== undefined ? `${kpis.average_health_score}/100` : "N/A"}
          subtitle="Sensor-weighted fleet average"
          accent="blue"
          icon={HeartPulse}
        />
        <StatCard title="High-Risk Predictions" value={kpis.high_risk_predictions ?? 0} subtitle="24h model risk >= 65%" accent="red" icon={Activity} />
        <StatCard title="Active Alerts" value={kpis.active_alerts ?? 0} subtitle="Open / Acknowledged / Reopened" accent="amber" icon={AlertTriangle} />
        <StatCard title="Open Work Orders" value={kpis.open_work_orders ?? 0} subtitle="Assigned & In Progress" accent="blue" icon={ClipboardList} />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-1">Asset Health Distribution</h2>
          <p className="text-xs text-slate-500 mb-4">Current fleet breakdown by health band</p>
          <HealthDistributionChart data={summary?.health_distribution || []} />
        </div>

        <div className="card p-5 lg:col-span-2">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Sensor Telemetry Trend</h2>
              <p className="text-xs text-slate-500">Recent valid sensor readings for selected equipment</p>
            </div>
            <select
              value={selectedAsset}
              onChange={(e) => handleAssetChange(e.target.value)}
              className="input-field sm:w-56"
            >
              {assets.map((a) => (
                <option key={a.asset_id} value={a.asset_id}>
                  {a.asset_id} — {a.name}
                </option>
              ))}
            </select>
          </div>
          {summary?.sensor_trend?.length > 0 ? (
            <SensorTrendChart readings={summary.sensor_trend} />
          ) : (
            <EmptyState title="No sensor history" description="Ingest readings or run the sensor simulator to plot telemetry." />
          )}
        </div>
      </div>

      {/* Bottom Tables */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Upcoming Predicted Failures</h2>
              <p className="text-xs text-slate-500">Model probability estimates (&gt;= 35% within 24h horizon)</p>
            </div>
            <Link to="/predictions" className="text-xs font-medium text-slate-700 hover:underline">
              View all →
            </Link>
          </div>
          {summary?.upcoming_predicted_failures?.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Asset</th>
                    <th className="px-4 py-2.5">Health</th>
                    <th className="px-4 py-2.5">Est. Risk</th>
                    <th className="px-4 py-2.5">Est. RUL</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {summary.upcoming_predicted_failures.map((item) => (
                    <tr key={item.asset_id} className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <Link to={`/assets/${item.asset_id}`} className="font-medium text-slate-900 hover:underline">
                          {item.asset_id}
                        </Link>
                        <div className="text-xs text-slate-500">{item.asset_type}</div>
                      </td>
                      <td className="px-4 py-3">
                        <HealthBandBadge band={item.health_band} />
                      </td>
                      <td className="px-4 py-3 font-semibold text-red-700 tabular-nums">
                        {(item.failure_probability * 100).toFixed(1)}%
                      </td>
                      <td className="px-4 py-3 text-slate-700 tabular-nums">
                        {item.rul_hours !== null ? `${item.rul_hours} hrs` : "N/A"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="p-6 text-sm text-slate-500">No elevated failure risks currently flagged.</div>
          )}
        </div>

        <div className="card overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Recent Maintenance Activities</h2>
              <p className="text-xs text-slate-500">Completed preventive & corrective logs</p>
            </div>
            <Link to="/maintenance" className="text-xs font-medium text-slate-700 hover:underline">
              History →
            </Link>
          </div>
          {summary?.recent_maintenance_activities?.length > 0 ? (
            <div className="divide-y divide-slate-200">
              {summary.recent_maintenance_activities.map((m) => (
                <div key={m.id} className="px-5 py-3 flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Link to={`/assets/${m.asset_id}`} className="text-sm font-medium text-slate-900 hover:underline">
                        {m.asset_id}
                      </Link>
                      <StatusPill status={m.maintenance_type} />
                    </div>
                    <p className="text-xs text-slate-600 mt-0.5">{m.summary}</p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      By {m.performed_by_name || "Technician"} · {new Date(m.performed_at).toLocaleString()}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="p-6 text-sm text-slate-500">No maintenance records logged yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}
