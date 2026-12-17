import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Check, RotateCcw, Wrench } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AlertBanner, EmptyState, LoadingState } from "../components/LoadingState";
import { SeverityBadge, StatusPill } from "../components/StatusBadge";

export default function AlertsPage() {
  const { user } = useAuth();
  const canManage = user?.role === "Admin" || user?.role === "Maintenance Manager";

  const [alerts, setAlerts] = useState([]);
  const [technicians, setTechnicians] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [woModalAlert, setWoModalAlert] = useState(null);
  const [selectedTechId, setSelectedTechId] = useState("");

  const fetchAlerts = async () => {
    setLoading(true);
    try {
      const reqs = [api.get("/api/alerts", { params: { status: statusFilter || undefined } })];
      if (canManage) reqs.push(api.get("/api/users/technicians"));
      const [aRes, tRes] = await Promise.all(reqs);
      setAlerts(aRes.data);
      if (tRes) setTechnicians(tRes.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load alerts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [statusFilter]);

  const updateAlertStatus = async (alertId, status) => {
    setError("");
    setSuccess("");
    try {
      await api.patch(`/api/alerts/${alertId}/status`, { status });
      setSuccess(`Alert #${alertId} updated to ${status}.`);
      fetchAlerts();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update alert status.");
    }
  };

  const handleCreateWo = async (e) => {
    e.preventDefault();
    if (!woModalAlert) return;
    setError("");
    try {
      const res = await api.post(`/api/alerts/${woModalAlert.id}/work-order`, null, {
        params: selectedTechId ? { assigned_to_id: Number(selectedTechId) } : {},
      });
      setSuccess(`Created work order ${res.data.work_order_code} for alert #${woModalAlert.id}.`);
      setWoModalAlert(null);
      setSelectedTechId("");
      fetchAlerts();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create work order.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Alert Management</h1>
          <p className="text-sm text-slate-500">
            Deduplicated anomaly, health, risk, and stale-data alerts grouped by issue key.
          </p>
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field sm:w-48">
          <option value="">All Statuses</option>
          <option value="Open">Open</option>
          <option value="Acknowledged">Acknowledged</option>
          <option value="Reopened">Reopened</option>
          <option value="Resolved">Resolved</option>
        </select>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />
      <AlertBanner type="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState />
      ) : alerts.length === 0 ? (
        <EmptyState title="No alerts found" description="No equipment alerts match the current filter." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Asset</th>
                  <th className="px-4 py-3">Issue & Description</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Occurrences</th>
                  <th className="px-4 py-3">Latest Detected</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Work Order</th>
                  {canManage && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {alerts.map((al) => (
                  <tr key={al.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold">
                      <Link to={`/assets/${al.asset_id}`} className="text-slate-900 hover:underline">
                        {al.asset_id}
                      </Link>
                      <div className="text-[11px] font-normal text-slate-500">{al.alert_category}</div>
                    </td>
                    <td className="px-4 py-3 max-w-xs">
                      <div className="font-medium text-slate-800">{al.issue_key}</div>
                      <div className="text-slate-600 mt-0.5">{al.description}</div>
                    </td>
                    <td className="px-4 py-3"><SeverityBadge level={al.severity} /></td>
                    <td className="px-4 py-3 font-semibold tabular-nums">×{al.occurrence_count}</td>
                    <td className="px-4 py-3 text-slate-500 tabular-nums">
                      <div>{new Date(al.latest_detected_at).toLocaleString()}</div>
                      <div className="text-[10px]">First: {new Date(al.first_detected_at).toLocaleTimeString()}</div>
                    </td>
                    <td className="px-4 py-3"><StatusPill status={al.status} /></td>
                    <td className="px-4 py-3 font-medium text-slate-700">{al.work_order_code || "—"}</td>
                    {canManage && (
                      <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                        {al.status === "Open" && (
                          <button
                            onClick={() => updateAlertStatus(al.id, "Acknowledged")}
                            className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-100 text-slate-700"
                            title="Acknowledge"
                          >
                            Ack
                          </button>
                        )}
                        {al.status !== "Resolved" ? (
                          <button
                            onClick={() => updateAlertStatus(al.id, "Resolved")}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                            title="Resolve"
                          >
                            <Check className="w-3 h-3" /> Resolve
                          </button>
                        ) : (
                          <button
                            onClick={() => updateAlertStatus(al.id, "Reopened")}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100"
                          >
                            <RotateCcw className="w-3 h-3" /> Reopen
                          </button>
                        )}
                        {!al.work_order_id && al.status !== "Resolved" && (
                          <button
                            onClick={() => setWoModalAlert(al)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-slate-900 text-white hover:bg-slate-800"
                          >
                            <Wrench className="w-3 h-3" /> Create WO
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {woModalAlert && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6 space-y-4">
            <h2 className="text-base font-semibold text-slate-900">
              Create Work Order from Alert #{woModalAlert.id}
            </h2>
            <p className="text-xs text-slate-600">{woModalAlert.description}</p>
            <form onSubmit={handleCreateWo} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-700">Assign Technician (Optional)</label>
                <select
                  className="input-field mt-1"
                  value={selectedTechId}
                  onChange={(e) => setSelectedTechId(e.target.value)}
                >
                  <option value="">Leave Unassigned (Open)</option>
                  {technicians.map((t) => (
                    <option key={t.id} value={t.id}>{t.full_name} ({t.email})</option>
                  ))}
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setWoModalAlert(null)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Create Work Order</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
