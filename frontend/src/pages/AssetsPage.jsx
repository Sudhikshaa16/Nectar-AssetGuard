import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Archive, Building2, Plus, Search } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { AlertBanner, EmptyState, LoadingState } from "../components/LoadingState";
import { HealthBandBadge, StatusPill } from "../components/StatusBadge";

const ASSET_TYPES = ["Chiller", "Water Pump", "Generator", "Air Handling Unit", "Elevator"];

export default function AssetsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";

  const [assets, setAssets] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [bandFilter, setBandFilter] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);

  const [showAssetModal, setShowAssetModal] = useState(false);
  const [showBldgModal, setShowBldgModal] = useState(false);
  const [assetForm, setAssetForm] = useState({
    asset_id: "",
    name: "",
    asset_type: "Water Pump",
    building_id: "",
    location: "",
    manufacturer: "",
    model: "",
    installation_date: new Date().toISOString().slice(0, 10),
    operational_status: "Operational",
  });
  const [bldgForm, setBldgForm] = useState({ code: "", name: "", address: "", floors: 1 });

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [aRes, bRes] = await Promise.all([
        api.get("/api/assets", {
          params: {
            search: search || undefined,
            asset_type: typeFilter || undefined,
            health_band: bandFilter || undefined,
            include_archived: includeArchived,
          },
        }),
        api.get("/api/buildings"),
      ]);
      setAssets(aRes.data);
      setBuildings(bRes.data);
      if (!assetForm.building_id && bRes.data.length > 0) {
        setAssetForm((f) => ({ ...f, building_id: bRes.data[0].id }));
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load assets.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, [typeFilter, bandFilter, includeArchived]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    fetchAll();
  };

  const handleCreateAsset = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/assets", { ...assetForm, building_id: Number(assetForm.building_id) });
      setSuccess(`Asset ${assetForm.asset_id.toUpperCase()} registered.`);
      setShowAssetModal(false);
      setAssetForm((f) => ({ ...f, asset_id: "", name: "", location: "", manufacturer: "", model: "" }));
      fetchAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create asset.");
    }
  };

  const handleCreateBuilding = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/buildings", { ...bldgForm, floors: Number(bldgForm.floors) });
      setSuccess(`Building ${bldgForm.name} added.`);
      setShowBldgModal(false);
      setBldgForm({ code: "", name: "", address: "", floors: 1 });
      fetchAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create building.");
    }
  };

  const handleArchive = async (assetId) => {
    if (!window.confirm(`Archive asset ${assetId}? Historical readings and maintenance logs will be preserved.`)) return;
    try {
      await api.post(`/api/assets/${assetId}/archive`);
      setSuccess(`Asset ${assetId} archived.`);
      fetchAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not archive asset.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Asset Register</h1>
          <p className="text-sm text-slate-500">Registered facility equipment, health status, and lifecycle records.</p>
        </div>
        {isAdmin && (
          <div className="flex items-center gap-2">
            <button onClick={() => setShowBldgModal(true)} className="btn-secondary">
              <Building2 className="w-4 h-4" /> Add Building
            </button>
            <button onClick={() => setShowAssetModal(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Register Asset
            </button>
          </div>
        )}
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />
      <AlertBanner type="success" message={success} onDismiss={() => setSuccess("")} />

      {/* Filter Bar */}
      <form onSubmit={handleSearchSubmit} className="card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-center">
        <div className="relative lg:col-span-2">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by ID, name, location, manufacturer..."
            className="input-field pl-9"
          />
        </div>
        <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="input-field">
          <option value="">All Asset Types</option>
          {ASSET_TYPES.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <select value={bandFilter} onChange={(e) => setBandFilter(e.target.value)} className="input-field">
          <option value="">All Health Bands</option>
          <option value="Good">Good</option>
          <option value="Watch">Watch</option>
          <option value="Critical">Critical</option>
          <option value="Insufficient Data">Insufficient Data</option>
        </select>
        <div className="flex items-center justify-between gap-2">
          <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(e) => setIncludeArchived(e.target.checked)}
              className="rounded border-slate-300"
            />
            Archived
          </label>
          <button type="submit" className="btn-secondary">Filter</button>
        </div>
      </form>

      {loading ? (
        <LoadingState />
      ) : assets.length === 0 ? (
        <EmptyState title="No assets match your filters" description="Try clearing search filters or register a new asset." />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Asset ID</th>
                  <th className="px-4 py-3">Name & Model</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Building / Location</th>
                  <th className="px-4 py-3">Health Score</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {assets.map((a) => (
                  <tr key={a.asset_id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      <Link to={`/assets/${a.asset_id}`} className="hover:underline text-slate-900">
                        {a.asset_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-800">{a.name}</div>
                      <div className="text-xs text-slate-500">{a.manufacturer} · {a.model}</div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{a.asset_type}</td>
                    <td className="px-4 py-3">
                      <div className="text-slate-800">{a.building_name}</div>
                      <div className="text-xs text-slate-500">{a.location}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold tabular-nums">
                          {a.current_health_score !== null && a.current_health_score !== undefined ? `${a.current_health_score}` : "—"}
                        </span>
                        <HealthBandBadge band={a.health_band} />
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusPill status={a.operational_status} />
                    </td>
                    <td className="px-4 py-3 text-right space-x-2">
                      <Link to={`/assets/${a.asset_id}`} className="text-xs font-medium text-slate-700 hover:underline">
                        Details
                      </Link>
                      {isAdmin && !a.is_archived && (
                        <button
                          onClick={() => handleArchive(a.asset_id)}
                          className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-red-600"
                          title="Archive Asset"
                        >
                          <Archive className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Register Asset Modal */}
      {showAssetModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">Register New Asset</h2>
            <form onSubmit={handleCreateAsset} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium text-slate-700">Asset ID *</label>
                <input required className="input-field mt-1" placeholder="PUMP-003" value={assetForm.asset_id} onChange={(e) => setAssetForm({ ...assetForm, asset_id: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Asset Type *</label>
                <select className="input-field mt-1" value={assetForm.asset_type} onChange={(e) => setAssetForm({ ...assetForm, asset_type: e.target.value })}>
                  {ASSET_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-medium text-slate-700">Asset Name *</label>
                <input required className="input-field mt-1" placeholder="Secondary Chilled Water Pump" value={assetForm.name} onChange={(e) => setAssetForm({ ...assetForm, name: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Building *</label>
                <select required className="input-field mt-1" value={assetForm.building_id} onChange={(e) => setAssetForm({ ...assetForm, building_id: e.target.value })}>
                  {buildings.map((b) => <option key={b.id} value={b.id}>{b.name} ({b.code})</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Location *</label>
                <input required className="input-field mt-1" placeholder="Basement Bay 3" value={assetForm.location} onChange={(e) => setAssetForm({ ...assetForm, location: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Manufacturer *</label>
                <input required className="input-field mt-1" placeholder="Grundfos" value={assetForm.manufacturer} onChange={(e) => setAssetForm({ ...assetForm, manufacturer: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Model *</label>
                <input required className="input-field mt-1" placeholder="CRN-95" value={assetForm.model} onChange={(e) => setAssetForm({ ...assetForm, model: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Installation Date *</label>
                <input type="date" required className="input-field mt-1" value={assetForm.installation_date} onChange={(e) => setAssetForm({ ...assetForm, installation_date: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Operational Status</label>
                <select className="input-field mt-1" value={assetForm.operational_status} onChange={(e) => setAssetForm({ ...assetForm, operational_status: e.target.value })}>
                  <option value="Operational">Operational</option>
                  <option value="Degraded">Degraded</option>
                  <option value="Under Maintenance">Under Maintenance</option>
                  <option value="Out of Service">Out of Service</option>
                </select>
              </div>
              <div className="sm:col-span-2 flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowAssetModal(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Create Asset</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Building Modal */}
      {showBldgModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full p-6 space-y-4">
            <h2 className="text-lg font-semibold text-slate-900">Register Building</h2>
            <form onSubmit={handleCreateBuilding} className="space-y-3">
              <div>
                <label className="text-xs font-medium text-slate-700">Building Code *</label>
                <input required className="input-field mt-1" placeholder="SOUTH-C" value={bldgForm.code} onChange={(e) => setBldgForm({ ...bldgForm, code: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Building Name *</label>
                <input required className="input-field mt-1" placeholder="South Annex" value={bldgForm.name} onChange={(e) => setBldgForm({ ...bldgForm, name: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Address</label>
                <input className="input-field mt-1" value={bldgForm.address} onChange={(e) => setBldgForm({ ...bldgForm, address: e.target.value })} />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-700">Floors</label>
                <input type="number" min={1} className="input-field mt-1" value={bldgForm.floors} onChange={(e) => setBldgForm({ ...bldgForm, floors: e.target.value })} />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowBldgModal(false)} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">Save Building</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
