export default function StatCard({ title, value, subtitle, accent = "slate", icon: Icon }) {
  const accentMap = {
    slate: "text-slate-700 bg-slate-100",
    green: "text-emerald-700 bg-emerald-50",
    amber: "text-amber-700 bg-amber-50",
    red: "text-red-700 bg-red-50",
    blue: "text-blue-700 bg-blue-50",
  };
  return (
    <div className="card p-4 flex items-start justify-between gap-3">
      <div>
        <p className="text-xs font-medium uppercase tracking-wider text-slate-500">{title}</p>
        <p className="mt-1.5 text-2xl font-semibold text-slate-900 tabular-nums">{value}</p>
        {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
      </div>
      {Icon && (
        <div className={`p-2.5 rounded-lg ${accentMap[accent] || accentMap.slate}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  );
}
