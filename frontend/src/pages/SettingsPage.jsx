import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AlertBanner, LoadingState } from "../components/LoadingState";

export default function SettingsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";

  const [thresholds, setThresholds] = useState([]);
  const [sysConfig, setSysConfig] = useState({
    stale_interval_minutes: 60,
    prediction_horizon_hours: 24,
    health_good_min: 80,
    health_watch_min: 50,
    high_risk_threshold: 0.65,
  });
  const [typeFilter, setTypeFilter] = useState("Chiller");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadSettings = async () => {
    setLoading(true);
    try {
      const [tRes, sRes] = await Promise.all([
        api.get("/api/settings/thresholds"),
        api.get("/api/settings/system"),
      ]);
      setThresholds(tRes.data);
      setSysConfig(sRes.data.config);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load settings.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSaveSystem = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.put("/api/settings/system", {
        stale_interval_minutes: Number(sysConfig.stale_interval_minutes),
        prediction_horizon_hours: Number(sysConfig.prediction_horizon_hours),
        health_good_min: Number(sysConfig.health_good_min),
        health_watch_min: Number(sysConfig.health_watch_min),
        high_risk_threshold: Number(sysConfig.high_risk_threshold),
      });
      setSuccess("System settings updated.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save system settings.");
    }
  };

  const handleThresholdChange = (id, field, value) => {
    setThresholds((prev) =>
      prev.map((t) => (t.id === id ? { ...t, [field]: Number(value) } : t))
    );
  };

  const handleSaveThreshold = async (t) => {
    setError("");
    try {
      await api.put(`/api/settings/thresholds/${t.id}`, {
        normal_min: t.normal_min,
        normal_max: t.normal_max,
        warning_max: t.warning_max,
        critical_max: t.critical_max,
        valid_min: t.valid_min,
        valid_max: t.valid_max,
        weight: t.weight,
      });
      setSuccess(`Updated ${t.asset_type} ${t.parameter} thresholds.`);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to save threshold.");
    }
  };

  if (loading) return <LoadingState />;

  const assetTypes = [...new Set(thresholds.map((t) => t.asset_type))];
  const filteredThresholds = thresholds.filter((t) => t.asset_type === typeFilter);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Settings & Threshold Configuration</h1>
        <p className="text-sm text-slate-500">
          Configure stale-data intervals, health score bands, and sensor operating & physical validity bounds.
        </p>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />
      <AlertBanner type="success" message={success} onDismiss={() => setSuccess("")} />

      <form onSubmit={handleSaveSystem} className="card p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Global Telemetry & Health Parameters</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
          <div>
            <label className="font-medium text-slate-700">Stale Interval (mins)</label>
            <input type="number" disabled={!isAdmin} className="input-field mt-1" value={sysConfig.stale_interval_minutes} onChange={(e) => setSysConfig({ ...sysConfig, stale_interval_minutes: e.target.value })} />
          </div>
          <div>
            <label className="font-medium text-slate-700">Prediction Horizon (hrs)</label>
            <input type="number" disabled={!isAdmin} className="input-field mt-1" value={sysConfig.prediction_horizon_hours} onChange={(e) => setSysConfig({ ...sysConfig, prediction_horizon_hours: e.target.value })} />
          </div>
          <div>
            <label className="font-medium text-slate-700">Good Band Min (0-100)</label>
            <input type="number" disabled={!isAdmin} className="input-field mt-1" value={sysConfig.health_good_min} onChange={(e) => setSysConfig({ ...sysConfig, health_good_min: e.target.value })} />
          </div>
          <div>
            <label className="font-medium text-slate-700">Watch Band Min (0-100)</label>
            <input type="number" disabled={!isAdmin} className="input-field mt-1" value={sysConfig.health_watch_min} onChange={(e) => setSysConfig({ ...sysConfig, health_watch_min: e.target.value })} />
          </div>
          <div>
            <label className="font-medium text-slate-700">High Risk Cutoff (0-1)</label>
            <input type="number" step="0.05" disabled={!isAdmin} className="input-field mt-1" value={sysConfig.high_risk_threshold} onChange={(e) => setSysConfig({ ...sysConfig, high_risk_threshold: e.target.value })} />
          </div>
        </div>
        {isAdmin && (
          <button type="submit" className="btn-primary">
            <Save className="w-4 h-4" /> Save System Settings
          </button>
        )}
      </form>

      <div className="card overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-slate-900">Asset-Type Sensor Thresholds & Physical Limits</h2>
          <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="input-field w-52">
            {assetTypes.map((at) => <option key={at} value={at}>{at}</option>)}
          </select>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-3 py-2.5">Parameter</th>
                <th className="px-3 py-2.5">Normal Min</th>
                <th className="px-3 py-2.5">Normal Max</th>
                <th className="px-3 py-2.5">Warning Max</th>
                <th className="px-3 py-2.5">Critical Max</th>
                <th className="px-3 py-2.5">Valid Min</th>
                <th className="px-3 py-2.5">Valid Max</th>
                <th className="px-3 py-2.5">Weight</th>
                {isAdmin && <th className="px-3 py-2.5 text-right">Save</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filteredThresholds.map((t) => (
                <tr key={t.id}>
                  <td className="px-3 py-2.5 font-semibold">{t.parameter} ({t.unit})</td>
                  {["normal_min", "normal_max", "warning_max", "critical_max", "valid_min", "valid_max", "weight"].map((field) => (
                    <td key={field} className="px-2 py-2">
                      <input
                        type="number"
                        step="any"
                        disabled={!isAdmin}
                        value={t[field]}
                        onChange={(e) => handleThresholdChange(t.id, field, e.target.value)}
                        className="input-field py-1 px-2 text-xs w-20"
                      />
                    </td>
                  ))}
                  {isAdmin && (
                    <td className="px-3 py-2 text-right">
                      <button onClick={() => handleSaveThreshold(t)} className="btn-secondary text-xs py-1">
                        Save
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
