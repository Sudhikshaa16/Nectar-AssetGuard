import { useEffect, useState } from "react";
import { Upload, Send, ShieldAlert } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AlertBanner, LoadingState } from "../components/LoadingState";
import { StatusPill } from "../components/StatusBadge";

export default function SensorMonitoringPage() {
  const { user } = useAuth();
  const canIngest = user?.role === "Admin" || user?.role === "Maintenance Manager";

  const [tab, setTab] = useState("readings");
  const [assets, setAssets] = useState([]);
  const [readings, setReadings] = useState([]);
  const [quarantined, setQuarantined] = useState([]);
  const [assetFilter, setAssetFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState({
    asset_id: "",
    temperature: "65.5",
    vibration: "3.2",
    pressure: "5.1",
    power_draw: "12.5",
    runtime_hours: "4500",
    // timestamp: new Date().toISOString().slice(0, 19) + "Z",
    timestamp: new Date().toISOString(),
  });

  const [csvFile, setCsvFile] = useState(null);
  const [csvReport, setCsvReport] = useState(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [aRes, rRes, qRes] = await Promise.all([
        api.get("/api/assets"),
        api.get("/api/sensors/readings", { params: { asset_id: assetFilter || undefined, limit: 60 } }),
        api.get("/api/sensors/quarantined", { params: { asset_id: assetFilter || undefined, limit: 60 } }),
      ]);
      setAssets(aRes.data);
      setReadings(rRes.data);
      setQuarantined(qRes.data);
      if (!form.asset_id && aRes.data.length > 0) {
        setForm((f) => ({ ...f, asset_id: aRes.data[0].asset_id }));
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load sensor telemetry.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [assetFilter]);

  const handleIngest = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      const res = await api.post("/api/sensors/readings", {
        ...form,
        temperature: Number(form.temperature),
        vibration: Number(form.vibration),
        pressure: Number(form.pressure),
        power_draw: Number(form.power_draw),
        runtime_hours: Number(form.runtime_hours),
      });
      setSuccess(
        `Reading accepted for ${form.asset_id}. Health: ${res.data.health_score}/100 (${res.data.health_band}).`
      );
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || err.response?.data?.validation_reason || "Reading rejected/quarantined.");
      loadData();
    }
  };

  const handleCsvUpload = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setError("");
    setSuccess("");
    setCsvReport(null);
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      const res = await api.post("/api/sensors/upload-csv", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setCsvReport(res.data);
      setSuccess(
        `CSV processed: ${res.data.accepted_count} accepted, ${res.data.rejected_count} rejected, ${res.data.duplicate_count} duplicates.`
      );
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "CSV upload failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Sensor Monitoring & Ingestion</h1>
          <p className="text-sm text-slate-500">
            Ingest REST/CSV telemetry, inspect abnormal readings, and review quarantined invalid records.
          </p>
        </div>
        <select value={assetFilter} onChange={(e) => setAssetFilter(e.target.value)} className="input-field sm:w-56">
          <option value="">All Assets</option>
          {assets.map((a) => (
            <option key={a.asset_id} value={a.asset_id}>{a.asset_id} — {a.name}</option>
          ))}
        </select>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />
      <AlertBanner type="success" message={success} onDismiss={() => setSuccess("")} />

      {canIngest && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form onSubmit={handleIngest} className="card p-5 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Ingest Sensor Reading (REST API)</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="col-span-2 sm:col-span-1">
                <label className="font-medium text-slate-700">Asset ID</label>
                <select className="input-field mt-1" value={form.asset_id} onChange={(e) => setForm({ ...form, asset_id: e.target.value })}>
                  {assets.map((a) => <option key={a.asset_id} value={a.asset_id}>{a.asset_id}</option>)}
                </select>
              </div>
              <div>
                <label className="font-medium text-slate-700">Temp (°C)</label>
                <input type="number" step="any" required className="input-field mt-1" value={form.temperature} onChange={(e) => setForm({ ...form, temperature: e.target.value })} />
              </div>
              <div>
                <label className="font-medium text-slate-700">Vibration (mm/s)</label>
                <input type="number" step="any" required className="input-field mt-1" value={form.vibration} onChange={(e) => setForm({ ...form, vibration: e.target.value })} />
              </div>
              <div>
                <label className="font-medium text-slate-700">Pressure (bar)</label>
                <input type="number" step="any" required className="input-field mt-1" value={form.pressure} onChange={(e) => setForm({ ...form, pressure: e.target.value })} />
              </div>
              <div>
                <label className="font-medium text-slate-700">Power (kW)</label>
                <input type="number" step="any" required className="input-field mt-1" value={form.power_draw} onChange={(e) => setForm({ ...form, power_draw: e.target.value })} />
              </div>
              <div>
                <label className="font-medium text-slate-700">Runtime (hrs)</label>
                <input type="number" step="any" required className="input-field mt-1" value={form.runtime_hours} onChange={(e) => setForm({ ...form, runtime_hours: e.target.value })} />
              </div>
              <div className="col-span-2 sm:col-span-3">
                <label className="font-medium text-slate-700">UTC Timestamp (ISO-8601)</label>
                <div className="flex gap-2 mt-1">
                  <input required className="input-field" value={form.timestamp} onChange={(e) => setForm({ ...form, timestamp: e.target.value })} />
                  <button
                    type="button"
                    onClick={() =>
                      setForm((prev) => ({
                        ...prev,
                        timestamp: new Date().toISOString(),
                      }))
                    }
                    className="btn-secondary text-xs shrink-0"
                  >
                     Now
                  </button>
                </div>
              </div>
            </div>
            <button type="submit" className="btn-primary">
              <Send className="w-4 h-4" /> Submit Reading
            </button>
          </form>

          <form onSubmit={handleCsvUpload} className="card p-5 space-y-3 flex flex-col justify-between">
            <div className="space-y-3">
              <h2 className="text-sm font-semibold text-slate-900">Batch CSV Telemetry Upload</h2>
              <p className="text-xs text-slate-500">
                Required columns: <code>asset_id, temperature, vibration, pressure, power_draw, runtime_hours, timestamp</code>.
                Invalid rows are quarantined with explicit reasons; never silently discarded.
              </p>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-slate-600 file:mr-3 file:py-2 file:px-3 file:rounded-md file:border file:border-slate-300 file:text-xs file:font-medium file:bg-slate-50 hover:file:bg-slate-100"
              />
            </div>

            {csvReport && (
              <div className="bg-slate-50 border border-slate-200 rounded p-3 text-xs space-y-2">
                <div className="flex gap-4 font-semibold">
                  <span>Total: {csvReport.total_rows}</span>
                  <span className="text-emerald-700">Accepted: {csvReport.accepted_count}</span>
                  <span className="text-red-700">Rejected: {csvReport.rejected_count}</span>
                  <span className="text-amber-700">Duplicates: {csvReport.duplicate_count}</span>
                </div>
                {csvReport.rejected_records?.length > 0 && (
                  <div className="max-h-28 overflow-y-auto space-y-1 text-[11px] text-red-700">
                    {csvReport.rejected_records.map((r, i) => (
                      <div key={i}>Row {r.row_number} ({r.asset_id || "N/A"}): {r.reason}</div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <button type="submit" disabled={!csvFile} className="btn-primary self-start">
              <Upload className="w-4 h-4" /> Upload & Validate CSV
            </button>
          </form>
        </div>
      )}

      {/* Readings vs Quarantined Tabs */}
      <div className="card overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex items-center gap-4">
          <button
            onClick={() => setTab("readings")}
            className={`text-sm font-medium pb-1 border-b-2 ${tab === "readings" ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500"}`}
          >
            Valid & Abnormal Readings ({readings.length})
          </button>
          <button
            onClick={() => setTab("quarantined")}
            className={`text-sm font-medium pb-1 border-b-2 flex items-center gap-1.5 ${tab === "quarantined" ? "border-red-600 text-red-700" : "border-transparent text-slate-500"}`}
          >
            <ShieldAlert className="w-4 h-4" /> Quarantined Invalid Readings ({quarantined.length})
          </button>
        </div>

        {loading ? (
          <LoadingState />
        ) : tab === "readings" ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Timestamp (UTC)</th>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Temp</th>
                  <th className="px-4 py-2.5">Vib</th>
                  <th className="px-4 py-2.5">Press</th>
                  <th className="px-4 py-2.5">Power</th>
                  <th className="px-4 py-2.5">Runtime</th>
                  <th className="px-4 py-2.5">Quality</th>
                  <th className="px-4 py-2.5">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {readings.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 tabular-nums">{new Date(r.timestamp).toLocaleString()}</td>
                    <td className="px-4 py-2.5 font-semibold">{r.asset_id}</td>
                    <td className="px-4 py-2.5 tabular-nums">{r.temperature}</td>
                    <td className="px-4 py-2.5 tabular-nums">{r.vibration}</td>
                    <td className="px-4 py-2.5 tabular-nums">{r.pressure}</td>
                    <td className="px-4 py-2.5 tabular-nums">{r.power_draw}</td>
                    <td className="px-4 py-2.5 tabular-nums">{r.runtime_hours}</td>
                    <td className="px-4 py-2.5">
                      <StatusPill status={r.quality_status === "abnormal" ? "Degraded" : "Operational"} />
                      {r.abnormal_flags?.length > 0 && (
                        <span className="ml-1.5 text-[11px] text-amber-700">{r.abnormal_flags.join(", ")}</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 uppercase text-slate-500">{r.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Captured At</th>
                  <th className="px-4 py-2.5">Asset ID</th>
                  <th className="px-4 py-2.5">Validation Reason</th>
                  <th className="px-4 py-2.5">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {quarantined.map((q) => (
                  <tr key={q.id} className="hover:bg-red-50/30">
                    <td className="px-4 py-2.5 tabular-nums">{new Date(q.created_at).toLocaleString()}</td>
                    <td className="px-4 py-2.5 font-semibold">{q.asset_id || "—"}</td>
                    <td className="px-4 py-2.5 text-red-700">{q.validation_reason}</td>
                    <td className="px-4 py-2.5 uppercase text-slate-500">{q.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
