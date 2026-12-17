import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AlertBanner, EmptyState, LoadingState } from "../components/LoadingState";
import { StatusPill } from "../components/StatusBadge";

export default function MaintenanceHistoryPage() {
  const { user } = useAuth();
  const canViewAudit = user?.role === "Admin" || user?.role === "Maintenance Manager";

  const [tab, setTab] = useState("maintenance");
  const [records, setRecords] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const reqs = [api.get("/api/maintenance")];
        if (canViewAudit) reqs.push(api.get("/api/audit-logs"));
        const [mRes, aRes] = await Promise.all(reqs);
        setRecords(mRes.data);
        if (aRes) setAuditLogs(aRes.data);
      } catch (err) {
        setError(err.response?.data?.detail || "Failed to load maintenance history.");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Maintenance History & Audit Trail</h1>
        <p className="text-sm text-slate-500">Permanent record of completed inspections, repairs, and system actions.</p>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />

      <div className="card overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex gap-6">
          <button
            onClick={() => setTab("maintenance")}
            className={`text-sm font-medium pb-1 border-b-2 ${tab === "maintenance" ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500"}`}
          >
            Maintenance Records ({records.length})
          </button>
          {canViewAudit && (
            <button
              onClick={() => setTab("audit")}
              className={`text-sm font-medium pb-1 border-b-2 ${tab === "audit" ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500"}`}
            >
              Audit Logs ({auditLogs.length})
            </button>
          )}
        </div>

        {loading ? (
          <LoadingState />
        ) : tab === "maintenance" ? (
          records.length === 0 ? (
            <EmptyState title="No maintenance records yet" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Asset</th>
                    <th className="px-4 py-3">Work Order</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Summary & Notes</th>
                    <th className="px-4 py-3">Performed By</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {records.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3 tabular-nums">{new Date(r.performed_at).toLocaleString()}</td>
                      <td className="px-4 py-3 font-semibold">
                        <Link to={`/assets/${r.asset_id}`} className="hover:underline">{r.asset_id}</Link>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{r.work_order_code || "Manual"}</td>
                      <td className="px-4 py-3"><StatusPill status={r.maintenance_type} /></td>
                      <td className="px-4 py-3 max-w-md">
                        <div className="font-medium text-slate-800">{r.summary}</div>
                        {r.inspection_notes && <div className="text-slate-500">Inspection: {r.inspection_notes}</div>}
                        {r.repair_actions && <div className="text-slate-600">Action: {r.repair_actions}</div>}
                      </td>
                      <td className="px-4 py-3 text-slate-700">{r.performed_by_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Timestamp</th>
                  <th className="px-4 py-2.5">User</th>
                  <th className="px-4 py-2.5">Action</th>
                  <th className="px-4 py-2.5">Entity</th>
                  <th className="px-4 py-2.5">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {auditLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 tabular-nums">{new Date(log.created_at).toLocaleString()}</td>
                    <td className="px-4 py-2.5">{log.user_email || "system"}</td>
                    <td className="px-4 py-2.5 font-semibold text-slate-800">{log.action}</td>
                    <td className="px-4 py-2.5">{log.entity_type} ({log.entity_id})</td>
                    <td className="px-4 py-2.5 text-slate-600">{log.details}</td>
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
