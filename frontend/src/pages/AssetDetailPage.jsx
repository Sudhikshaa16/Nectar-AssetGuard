import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, BrainCircuit, Clock, Sparkles, TrendingDown, TrendingUp } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { SensorTrendChart } from "../components/AssetHealthChart";
import { AlertBanner, LoadingState } from "../components/LoadingState";
import { HealthBandBadge, SeverityBadge, StatusPill } from "../components/StatusBadge";

export default function AssetDetailPage() {
  const { assetId } = useParams();
  const { user } = useAuth();
  const canRun = user?.role === "Admin" || user?.role === "Maintenance Manager";

  const [detail, setDetail] = useState(null);
  const [recommendation, setRecommendation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [recLoading, setRecLoading] = useState(false);
  const [error, setError] = useState("");

  const fetchDetail = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get(`/api/assets/${assetId}`);
      setDetail(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load asset details.");
    } finally {
      setLoading(false);
    }
  };

  const fetchRecommendation = async () => {
    setRecLoading(true);
    try {
      const res = await api.get(`/api/predictions/${assetId}/recommendation`);
      setRecommendation(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to generate maintenance recommendation.");
    } finally {
      setRecLoading(false);
    }
  };

  const handleRunPrediction = async () => {
    try {
      await api.post(`/api/predictions/run/${assetId}`);
      await fetchDetail();
      await fetchRecommendation();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to run assessment.");
    }
  };

  useEffect(() => {
    fetchDetail();
    fetchRecommendation();
  }, [assetId]);

  if (loading) return <LoadingState message={`Loading telemetry and AI diagnostics for ${assetId}...`} />;
  if (!detail) return <AlertBanner type="error" message={error || "Asset not found."} />;

  const { asset, staleness, sensor_readings, predictions, alerts, work_orders, maintenance_records } = detail;
  const latestPred = predictions?.[0];
  const expl = latestPred?.explanation || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <Link to="/assets" className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900 mb-1">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Asset Register
          </Link>
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-semibold text-slate-900">{asset.asset_id} — {asset.name}</h1>
            <HealthBandBadge band={asset.health_band} />
            <StatusPill status={asset.operational_status} />
          </div>
          <p className="text-sm text-slate-500 mt-1">
            {asset.asset_type} · {asset.building_name} ({asset.location}) · {asset.manufacturer} {asset.model}
          </p>
        </div>
        {canRun && !asset.is_archived && (
          <button onClick={handleRunPrediction} className="btn-primary self-start">
            <BrainCircuit className="w-4 h-4" /> Re-evaluate Health & ML
          </button>
        )}
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />

      {staleness?.is_stale && (
        <div className="bg-amber-50 border border-amber-300 text-amber-900 rounded-lg px-4 py-3 text-sm flex items-start gap-2.5">
          <Clock className="w-4 h-4 mt-0.5 shrink-0 text-amber-700" />
          <div>
            <p className="font-semibold">Stale Telemetry Warning</p>
            <p className="text-xs mt-0.5">{staleness.message}</p>
          </div>
        </div>
      )}

      {/* Key Metric Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card p-4">
          <p className="text-xs font-medium uppercase text-slate-500">Current Health Score</p>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-semibold text-slate-900 tabular-nums">
              {asset.current_health_score !== null ? `${asset.current_health_score}/100` : "Insufficient Data"}
            </span>
            {asset.previous_health_score !== null && (
              <span className="text-xs text-slate-500">prev: {asset.previous_health_score}</span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500 flex items-center gap-1">
            {asset.health_trend === "Declining" ? (
              <TrendingDown className="w-3.5 h-3.5 text-red-600" />
            ) : (
              <TrendingUp className="w-3.5 h-3.5 text-emerald-600" />
            )}
            Trend: {asset.health_trend || "Unknown"}
          </p>
        </div>

        <div className="card p-4">
          <p className="text-xs font-medium uppercase text-slate-500">Failure Risk ({latestPred?.prediction_horizon_hours || 24}h)</p>
          <p className="mt-1 text-2xl font-semibold text-slate-900 tabular-nums">
            {latestPred?.status === "ok" && latestPred.failure_probability !== null
              ? `${(latestPred.failure_probability * 100).toFixed(1)}%`
              : latestPred?.prediction_result || "Not Evaluated"}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {latestPred?.status === "ok"
              ? `${latestPred.prediction_result} · Model estimate`
              : latestPred?.status_message || "Awaiting valid current telemetry"}
          </p>
        </div>

        <div className="card p-4">
          <p className="text-xs font-medium uppercase text-slate-500">Estimated RUL</p>
          <p className="mt-1 text-2xl font-semibold text-slate-900 tabular-nums">
            {latestPred?.rul_hours !== null && latestPred?.rul_hours !== undefined
              ? `${latestPred.rul_hours} hrs`
              : "Unavailable"}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {latestPred?.rul_lower_hours !== null && latestPred?.rul_lower_hours !== undefined
              ? `80% interval: ${latestPred.rul_lower_hours}–${latestPred.rul_upper_hours} hrs`
              : latestPred?.rul_uncertainty_note || "Requires current sensor history"}
          </p>
        </div>

        <div className="card p-4">
          <p className="text-xs font-medium uppercase text-slate-500">Asset Metadata</p>
          <p className="mt-1 text-sm font-medium text-slate-800">Installed: {asset.installation_date}</p>
          <p className="mt-1 text-xs text-slate-500">Last Maintenance: {asset.last_maintenance_date || "None recorded"}</p>
          <p className="text-xs text-slate-500">Readings Stored: {sensor_readings.length}</p>
        </div>
      </div>

      {/* Telemetry Chart + SHAP Explanation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-1">Sensor Telemetry History</h2>
          <p className="text-xs text-slate-500 mb-4">Valid readings chronologically ordered</p>
          {sensor_readings.length > 0 ? (
            <SensorTrendChart readings={sensor_readings} />
          ) : (
            <p className="text-sm text-slate-500 py-10 text-center">No valid sensor readings ingested yet.</p>
          )}
        </div>

        <div className="card p-5 space-y-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Individual Prediction Explanation (SHAP)</h2>
            <p className="text-xs text-slate-500">{expl.explanation_method || "Requires valid prediction"}</p>
          </div>
          {expl.top_contributors?.length > 0 ? (
            <div className="space-y-2.5">
              {expl.top_contributors.slice(0, 6).map((c) => (
                <div key={c.feature} className="text-xs border border-slate-100 rounded p-2.5 bg-slate-50">
                  <div className="flex justify-between font-medium text-slate-800">
                    <span>{c.display_name}</span>
                    <span className={c.direction === "increases_risk" ? "text-red-600" : c.direction === "decreases_risk" ? "text-emerald-600" : "text-slate-500"}>
                      {c.contribution >= 0 ? `+${c.contribution}` : c.contribution} ({c.direction.replace("_", " ")})
                    </span>
                  </div>
                  <div className="flex justify-between text-[11px] text-slate-500 mt-1">
                    <span>Value: <strong>{c.current_value}</strong></span>
                    <span>Normal: {c.normal_range}</span>
                  </div>
                </div>
              ))}
              <p className="text-[11px] text-slate-400 italic">{expl.disclaimer}</p>
            </div>
          ) : (
            <p className="text-sm text-slate-500 py-8 text-center">
              {latestPred?.status_message || "Explanations available once sufficient current readings exist."}
            </p>
          )}
        </div>
      </div>

      {/* AI Maintenance Recommendation (Gemini / Deterministic Fallback) */}
      <div className="card p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-slate-700" />
            <h2 className="text-sm font-semibold text-slate-900">Maintenance Advisory Recommendation</h2>
            {recommendation && (
              <span className={`px-2 py-0.5 rounded text-[11px] font-medium ${recommendation.is_fallback ? "bg-slate-100 text-slate-700" : "bg-blue-50 text-blue-700"}`}>
                {recommendation.is_fallback ? "Rule-Based Fallback" : "Gemini AI"}
              </span>
            )}
          </div>
          <button onClick={fetchRecommendation} disabled={recLoading} className="btn-secondary text-xs">
            {recLoading ? "Generating..." : "Refresh Guidance"}
          </button>
        </div>

        {recommendation && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
            <div className="md:col-span-2 space-y-2">
              <p className="text-slate-800">{recommendation.summary_of_condition}</p>
              <div>
                <p className="text-xs font-semibold uppercase text-slate-500">Recommended Inspection Steps</p>
                <ul className="list-disc pl-5 mt-1 space-y-1 text-xs text-slate-700">
                  {recommendation.recommended_inspection_steps.map((s, idx) => <li key={idx}>{s}</li>)}
                </ul>
              </div>
            </div>
            <div className="bg-slate-50 border border-slate-200 rounded-md p-3.5 space-y-2 text-xs">
              <div>
                <span className="text-slate-500">Suggested Priority: </span>
                <SeverityBadge level={recommendation.suggested_maintenance_priority} />
              </div>
              <div>
                <p className="font-semibold text-slate-700">Next Action</p>
                <p className="text-slate-600 mt-0.5">{recommendation.suggested_next_action}</p>
              </div>
              <div>
                <p className="font-semibold text-slate-700">Abnormal Signals</p>
                <ul className="mt-0.5 space-y-0.5 text-slate-600">
                  {recommendation.contributing_abnormal_readings.map((line, i) => <li key={i}>• {line}</li>)}
                </ul>
              </div>
            </div>
            <p className="md:col-span-3 text-[11px] text-slate-400">{recommendation.disclaimer}</p>
          </div>
        )}
      </div>

      {/* History Grid: Alerts, Work Orders, Maintenance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Associated Alerts ({alerts.length})</h2>
          {alerts.length === 0 ? (
            <p className="text-xs text-slate-500">No alerts recorded for this asset.</p>
          ) : (
            <div className="space-y-2">
              {alerts.slice(0, 6).map((al) => (
                <div key={al.id} className="p-3 border border-slate-200 rounded text-xs flex justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <SeverityBadge level={al.severity} />
                      <StatusPill status={al.status} />
                      <span className="text-slate-500">×{al.occurrence_count}</span>
                    </div>
                    <p className="text-slate-700 mt-1">{al.description}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Maintenance & Work Order History</h2>
          {maintenance_records.length === 0 && work_orders.length === 0 ? (
            <p className="text-xs text-slate-500">No work orders or maintenance records yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {work_orders.slice(0, 4).map((w) => (
                <div key={`wo-${w.id}`} className="p-3 border border-slate-200 rounded flex justify-between">
                  <div>
                    <span className="font-semibold text-slate-800">{w.work_order_code}</span> · {w.title}
                    <div className="text-slate-500 mt-0.5">Assignee: {w.assigned_to_name || "Unassigned"}</div>
                  </div>
                  <StatusPill status={w.status} />
                </div>
              ))}
              {maintenance_records.slice(0, 4).map((m) => (
                <div key={`mr-${m.id}`} className="p-3 bg-slate-50 border border-slate-200 rounded">
                  <div className="flex justify-between font-medium text-slate-800">
                    <span>{m.summary}</span>
                    <span className="text-slate-500">{new Date(m.performed_at).toLocaleDateString()}</span>
                  </div>
                  <p className="text-slate-600 mt-1">{m.repair_actions || m.inspection_notes}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
