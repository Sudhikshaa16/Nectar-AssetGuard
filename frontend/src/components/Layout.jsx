import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  ClipboardList,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Server,
  Settings,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/assets", label: "Asset Register", icon: Server, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/sensors", label: "Sensor Monitoring", icon: Activity, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/predictions", label: "AI Predictions & XAI", icon: BrainCircuit, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/alerts", label: "Alert Management", icon: AlertTriangle, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/work-orders", label: "Work Orders", icon: ClipboardList, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/maintenance", label: "Maintenance History", icon: History, roles: ["Admin", "Maintenance Manager", "Technician"] },
  { to: "/users", label: "User Management", icon: Users, roles: ["Admin"] },
  { to: "/settings", label: "Settings & Thresholds", icon: Settings, roles: ["Admin", "Maintenance Manager"] },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const allowedNav = NAV_ITEMS.filter((item) => item.roles.includes(user?.role));

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-navy-900 text-slate-200 w-64">
      <div className="px-5 py-5 border-b border-slate-800 flex items-center gap-3">
        <div className="p-2 rounded-lg bg-emerald-500/15 text-emerald-400">
          <ShieldCheck className="w-6 h-6" />
        </div>
        <div>
          <p className="text-sm font-semibold text-white tracking-tight">Nectar AssetGuard</p>
          <p className="text-[11px] text-slate-400">Monitor. Predict. Prevent.</p>
        </div>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {allowedNav.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                isActive
                  ? "bg-slate-800 text-white border-l-2 border-emerald-400"
                  : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-slate-800 bg-navy-950/60">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
            <p className="text-[11px] text-emerald-400 font-medium">{user?.role}</p>
          </div>
          <button
            onClick={handleLogout}
            title="Logout"
            className="p-2 rounded-md text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block shrink-0">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileOpen(false)} />
          <div className="relative z-50 h-full">
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 lg:px-8 py-3 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-2 rounded-md text-slate-600 hover:bg-slate-100"
              onClick={() => setMobileOpen((v) => !v)}
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            <span className="text-sm font-medium text-slate-600">
              AI Asset Health Prediction Platform
            </span>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <span className="hidden sm:inline">Signed in as</span>
            <span className="font-semibold text-slate-800">{user?.email}</span>
            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
              {user?.role}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
