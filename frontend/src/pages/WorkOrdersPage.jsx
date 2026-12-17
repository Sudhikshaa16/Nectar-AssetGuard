import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AlertBanner, EmptyState, LoadingState } from "../components/LoadingState";
import { SeverityBadge, StatusPill } from "../components/StatusBadge";

export default function WorkOrdersPage() {
  const { user } = useAuth();
  const canManage = user?.role === "Admin" || user?.role === "Maintenance Manager";
  const isTech = user?.role === "Technician";

  const [workOrders, setWorkOrders] = useState([]);
  const [assets, setAssets] = useState([]);
  const [technicians, setTechnicians] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState({
    asset_id: "",
    title: "",
    description: "",
    priority: "Medium",
    assigned_to_id: "",
  });

  const [activeWo, setActiveWo] = useState(null);
  const [woNotes, setWoNotes] = useState({ inspection_notes: "", repair_actions: "", maintenance_type: "Corrective" });

  const loadData = async () => {
    setLoading(true);
    try {
      const reqs = [
        api.get("/api/work-orders", { params: { status: statusFilter || undefined } }),
        api.get("/api/assets"),
      ];
      if (canManage) reqs.push(api.get("/api/users/technicians"));
      const [wRes, aRes, tRes] = await Promise.all(reqs);
      setWorkOrders(wRes.data);
      setAssets(aRes.data);
      if (tRes) setTechnicians(tRes.data);
      if (!createForm.asset_id && aRes.data.length > 0) {
        setCreateForm((f) => ({ ...f, asset_id: aRes.data[0].asset_id }));
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load work orders.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/work-orders", {
        ...createForm,
        assigned_to_id: createForm.assigned_to_id ? Number(createForm.assigned_to_id) : null,
      });
      setSuccess("Work order created.");
      setShowCreate(false);
      setCreateForm((f) => ({ ...f, title: "", description: "", assigned_to_id: "" }));
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create work order.");
    }
  };

  const handleAssign = async (woId, techId) => {
    if (!techId) return;
    setError("");
    try {
      await api.patch(`/api/work-orders/${woId}/assign`, { assigned_to_id: Number(techId) });
      setSuccess("Technician assigned.");
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Assignment failed.");
    }
  };

  const handleStatusChange = async (wo, targetStatus) => {
    setError("");
    try {
      await api.patch(`/api/work-orders/${wo.id}`, {
        status: targetStatus,
        inspection_notes: woNotes.inspection_notes || wo.inspection_notes,
        repair_actions: woNotes.repair_actions || wo.repair_actions,
        maintenance_type: woNotes.maintenance_type,
      });
      setSuccess(`Work order ${wo.work_order_code} marked ${targetStatus}.`);
      setActiveWo(null);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to update work order.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Work Order Management</h1>
          <p className="text-sm text-slate-500">
            {isTech
              ? "Your assigned maintenance tasks, inspection notes, and repair completions."
              : "Assign technicians, monitor progress, and track maintenance execution."}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field w-40">
            <option value="">All Statuses</option>
            <option value="Open">Open</option>
            <option value="Assigned">Assigned</option>
            <option value="In Progress">In Progress</option>
            <option value="Completed">Completed</option>
            <option value="Cancelled">Cancelled</option>
          </select>
          {canManage && (
            <button onClick={() => setShowCreate(true)} className="btn-primary shrink-0">
              <Plus className="w-4 h-4" /> New Work Order
            </button>
          )}
        </div>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />
      <AlertBanner type="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState />
      ) : workOrders.length === 0 ? (
        <EmptyState title="No work orders" description={isTech ? "No work orders are currently assigned to you." : "Create a work order manually or from an alert."} />
      ) : (
        <div className="space-y-3">
          {workOrders.map((wo) => (
            <div key={wo.id} className="card p-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-semibold text-slate-900">{wo.work_order_code}</span>
                  <SeverityBadge level={wo.priority} />
                  <StatusPill status={wo.status} />
                  <Link to={`/assets/${wo.asset_id}`} className="text-xs font-medium text-blue-700 hover:underline">
                    {wo.asset_id} ({wo.asset_name})
                  </Link>
                </div>
                <p className="text-sm font-medium text-slate-800">{wo.title}</p>
                <p className="text-xs text-slate-600">{wo.description}</p>
                <p className="text-[11px] text-slate-400">
                  Assigned to: <strong>{wo.assigned_to_name || "Unassigned"}</strong> · Created by {wo.created_by_name} on{" "}
                  {new Date(wo.created_at).toLocaleDateString()}
                  {wo.completed_at && ` · Completed ${new Date(wo.completed_at).toLocaleString()}`}
                </p>
                {(wo.inspection_notes || wo.repair_actions) && (
                  <div className="mt-2 p-2.5 bg-slate-50 rounded border border-slate-200 text-xs text-slate-700 space-y-0.5">
                    {wo.inspection_notes && <div><strong>Inspection:</strong> {wo.inspection_notes}</div>}
                    {wo.repair_actions && <div><strong>Repair Actions:</strong> {wo.repair_actions}</div>}
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {canManage && !["Completed", "Cancelled"].includes(wo.status) && (
                  <select
                    defaultValue={wo.assigned_to_id || ""}
                    onChange={(e) => handleAssign(wo.id, e.target.value)}
                    className="input-field text-xs w-44"
                  >
                    <option value="">Assign technician...</option>
                    {technicians.map((t) => (
                      <option key={t.id} value={t.id}>{t.full_name}</option>
                    ))}
                  </select>
                )}

                {(wo.status === "Assigned" || wo.status === "Open") && (!isTech || wo.assigned_to_id === user?.id) && (
                  <button
                    onClick={() => handleStatusChange(wo, "In Progress")}
                    className="btn-secondary text-xs"
                  >
                    Start Work
                  </button>
                )}

                {["Assigned", "In Progress", "Open"].includes(wo.status) && (!isTech || wo.assigned_to_id === user?.id) && (
                  <button
                    onClick={() => {
                      setActiveWo(wo);
                      setWoNotes({
                        inspection_notes: wo.inspection_notes || "",
                        repair_actions: wo.repair_actions || "",
                        maintenance_type: "Corrective",
                      });
                    }}
                    className="btn-primary text-xs"
                  >
                    Record & Complete
                  </button>
                )}

                {canManage && !["Completed", "Cancelled"].includes(wo.status) && (
                  <button
                    onClick={() => handleStatusChange(wo, "Cancelled")}
                    className="px-2.5 py-1.5 text-xs rounded border border-slate-200 text-slate-500 hover:text-red-600"
                  >
                    Cancel
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Work Order Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">Create Work Order</h2>
            <form onSubmit={handleCreate} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-slate-700">Asset *</label>
                  <select required className="input-field mt-1" value={createForm.asset_id} onChange={(e) => setCreateForm({ ...createForm, asset_id: e.target.value })}>
                    {assets.map((a) => <option key={a.asset_id} value={a.asset_id}>{a.asset_id} — {a.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-700">Priority</label>
                  <select className="input-field mt-1" value={createForm.priority} onChange={(e) => setCreateForm({ ...createForm, priority: e.target.value })}>
                    <option value="Critical">Critical</option>
                    <option value="High">High</option>
                    <option value="Medium">Medium</option>
                    <option value="Low">Low</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Title *</label>
                <input required className="input-field mt-1" placeholder="Inspect cooling water flow & pump bearing" value={createForm.title} onChange={(e) => setCreateForm({ ...createForm, title: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Description *</label>
                <textarea required rows={3} className="input-field mt-1" value={createForm.description} onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Assign Technician</label>
                <select className="input-field mt-1" value={createForm.assigned_to_id} onChange={(e) => setCreateForm({ ...createForm, assigned_to_id: e.target.value })}>
                  <option value="">Unassigned</option>
                  {technicians.map((t) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Create Work Order</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Complete Work Order Modal */}
      {activeWo && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">Complete {activeWo.work_order_code}</h2>
            <p className="text-xs text-slate-500">
              Completing this work order logs a Maintenance Record. Asset health score will update only when new valid sensor readings arrive.
            </p>
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-700">Maintenance Type</label>
                <select className="input-field mt-1" value={woNotes.maintenance_type} onChange={(e) => setWoNotes({ ...woNotes, maintenance_type: e.target.value })}>
                  <option value="Corrective">Corrective</option>
                  <option value="Preventive">Preventive</option>
                  <option value="Inspection">Inspection</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Inspection Notes *</label>
                <textarea rows={2} className="input-field mt-1" placeholder="Observed vibration and seal wear..." value={woNotes.inspection_notes} onChange={(e) => setWoNotes({ ...woNotes, inspection_notes: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Repair Actions Taken *</label>
                <textarea rows={2} className="input-field mt-1" placeholder="Replaced bearing, re-aligned shaft coupling..." value={woNotes.repair_actions} onChange={(e) => setWoNotes({ ...woNotes, repair_actions: e.target.value })} />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setActiveWo(null)} className="btn-secondary">Cancel</button>
                <button type="button" onClick={() => handleStatusChange(activeWo, "Completed")} className="btn-primary">
                  Mark Completed & Log Maintenance
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
