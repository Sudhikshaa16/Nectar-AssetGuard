import { useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import api from "../api/client";
import { AlertBanner, LoadingState } from "../components/LoadingState";
import { StatusPill } from "../components/StatusBadge";

export default function UsersPage() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "Technician" });

  const loadUsers = async () => {
    setLoading(true);
    try {
      const res = await api.get("/api/users");
      setUsers(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load users.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/users", form);
      setSuccess(`User ${form.email} created.`);
      setForm({ full_name: "", email: "", password: "", role: "Technician" });
      loadUsers();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create user.");
    }
  };

  const toggleActive = async (u) => {
    setError("");
    try {
      await api.patch(`/api/users/${u.id}`, { is_active: !u.is_active });
      setSuccess(`Updated status for ${u.email}.`);
      loadUsers();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to update user.");
    }
  };

  const changeRole = async (u, role) => {
    setError("");
    try {
      await api.patch(`/api/users/${u.id}`, { role });
      setSuccess(`Role updated to ${role} for ${u.email}.`);
      loadUsers();
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to change role.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">User Management</h1>
        <p className="text-sm text-slate-500">Administer platform accounts, roles, and access status.</p>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />
      <AlertBanner type="success" message={success} onDismiss={() => setSuccess("")} />

      <form onSubmit={handleCreateUser} className="card p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
        <div>
          <label className="text-xs font-medium text-slate-700">Full Name</label>
          <input required className="input-field mt-1" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-700">Email</label>
          <input type="email" required className="input-field mt-1" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-700">Password</label>
          <input type="password" required minLength={6} className="input-field mt-1" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </div>
        <div>
          <label className="text-xs font-medium text-slate-700">Role</label>
          <select className="input-field mt-1" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            <option value="Technician">Technician</option>
            <option value="Maintenance Manager">Maintenance Manager</option>
            <option value="Admin">Admin</option>
          </select>
        </div>
        <button type="submit" className="btn-primary">
          <UserPlus className="w-4 h-4" /> Create User
        </button>
      </form>

      {loading ? (
        <LoadingState />
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-900">{u.full_name}</td>
                  <td className="px-4 py-3 text-slate-600">{u.email}</td>
                  <td className="px-4 py-3">
                    <select
                      value={u.role}
                      onChange={(e) => changeRole(u, e.target.value)}
                      className="input-field text-xs py-1 w-44"
                    >
                      <option value="Admin">Admin</option>
                      <option value="Maintenance Manager">Maintenance Manager</option>
                      <option value="Technician">Technician</option>
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <StatusPill status={u.is_active ? "Operational" : "Archived"} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button onClick={() => toggleActive(u)} className="btn-secondary text-xs">
                      {u.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
