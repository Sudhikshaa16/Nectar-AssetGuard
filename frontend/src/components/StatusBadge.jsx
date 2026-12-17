export function HealthBandBadge({ band }) {
  const styles = {
    Good: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Watch: "bg-amber-50 text-amber-700 border-amber-200",
    Critical: "bg-red-50 text-red-700 border-red-200",
    "Insufficient Data": "bg-slate-100 text-slate-600 border-slate-200",
  };
  const dot = {
    Good: "bg-emerald-500",
    Watch: "bg-amber-500",
    Critical: "bg-red-500",
    "Insufficient Data": "bg-slate-400",
  };
  const label = band || "Insufficient Data";
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        styles[label] || styles["Insufficient Data"]
      }`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dot[label] || dot["Insufficient Data"]}`} />
      {label}
    </span>
  );
}

export function SeverityBadge({ level }) {
  const styles = {
    Critical: "bg-red-50 text-red-700 border-red-200",
    High: "bg-orange-50 text-orange-700 border-orange-200",
    Medium: "bg-amber-50 text-amber-700 border-amber-200",
    Low: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${
        styles[level] || styles.Low
      }`}
    >
      {level}
    </span>
  );
}

export function StatusPill({ status }) {
  const styles = {
    Open: "bg-red-50 text-red-700 border-red-200",
    Reopened: "bg-red-50 text-red-700 border-red-200",
    Acknowledged: "bg-amber-50 text-amber-700 border-amber-200",
    Assigned: "bg-blue-50 text-blue-700 border-blue-200",
    "In Progress": "bg-indigo-50 text-indigo-700 border-indigo-200",
    Completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Cancelled: "bg-slate-100 text-slate-600 border-slate-200",
    Operational: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Degraded: "bg-amber-50 text-amber-700 border-amber-200",
    "Under Maintenance": "bg-blue-50 text-blue-700 border-blue-200",
    "Out of Service": "bg-red-50 text-red-700 border-red-200",
    Archived: "bg-slate-100 text-slate-500 border-slate-200",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-medium border ${
        styles[status] || "bg-slate-100 text-slate-700 border-slate-200"
      }`}
    >
      {status}
    </span>
  );
}
