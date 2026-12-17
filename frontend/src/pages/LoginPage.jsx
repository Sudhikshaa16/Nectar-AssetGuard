import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AlertBanner } from "../components/LoadingState";

const DEMO_ACCOUNTS = [
  { label: "Admin", email: "admin@assetguard.demo", pass: "Admin@1234" },
  { label: "Manager", email: "manager@assetguard.demo", pass: "Manager@1234" },
  { label: "Technician", email: "technician@assetguard.demo", pass: "Tech@1234" },
];

export default function LoginPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("Technician");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(fullName, email, password, role);
      }
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Authentication failed. Check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (acc) => {
    setMode("login");
    setEmail(acc.email);
    setPassword(acc.pass);
    setError("");
  };

  return (
    <div className="min-h-screen bg-navy-900 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-xl shadow-xl border border-slate-200 overflow-hidden">
        <div className="bg-navy-950 px-6 py-6 text-white flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-emerald-500/20 text-emerald-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight">Nectar AssetGuard</h1>
            <p className="text-xs text-slate-400">AI Asset Health Prediction · Monitor. Predict. Prevent.</p>
          </div>
        </div>

        <div className="p-6 space-y-5">
          <div className="flex rounded-md bg-slate-100 p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => { setMode("login"); setError(""); }}
              className={`flex-1 py-1.5 rounded ${mode === "login" ? "bg-white shadow-sm text-slate-900" : "text-slate-600"}`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => { setMode("register"); setError(""); }}
              className={`flex-1 py-1.5 rounded ${mode === "register" ? "bg-white shadow-sm text-slate-900" : "text-slate-600"}`}
            >
              Create Account
            </button>
          </div>

          <AlertBanner type="error" message={error} onDismiss={() => setError("")} />

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="input-field"
                  placeholder="Jordan Lee"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Work Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-field"
                placeholder="name@assetguard.demo"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input-field"
                placeholder="••••••••"
              />
            </div>

            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Role</label>
                <select value={role} onChange={(e) => setRole(e.target.value)} className="input-field">
                  <option value="Technician">Technician</option>
                  <option value="Maintenance Manager">Maintenance Manager</option>
                  <option value="Admin">Admin</option>
                </select>
              </div>
            )}

            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              {submitting ? "Authenticating..." : mode === "login" ? "Sign In" : "Register & Sign In"}
            </button>
          </form>

          <div className="pt-4 border-t border-slate-200">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Demo Accounts (Click to Fill)
            </p>
            <div className="grid grid-cols-3 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => fillDemo(acc)}
                  className="px-2 py-1.5 text-xs font-medium rounded border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 transition-colors"
                >
                  {acc.label}
                </button>
              ))}
            </div>
            <p className="mt-2 text-[11px] text-slate-400">
              Admin: Admin@1234 · Manager: Manager@1234 · Tech: Tech@1234
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
