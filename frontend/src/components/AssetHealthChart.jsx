import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function HealthDistributionChart({ data }) {
  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="band" tick={{ fontSize: 12, fill: "#475569" }} />
          <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#475569" }} />
          <Tooltip
            contentStyle={{ fontSize: "12px", borderRadius: "6px", borderColor: "#cbd5e1" }}
          />
          <Bar dataKey="count" name="Assets" radius={[4, 4, 0, 0]}>
            {data.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={entry.color || "#334155"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SensorTrendChart({ readings }) {
  const formatted = (readings || []).map((r) => ({
    ...r,
    timeLabel: new Date(r.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  }));

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={formatted} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="timeLabel" tick={{ fontSize: 11, fill: "#475569" }} />
          <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
          <Tooltip
            contentStyle={{ fontSize: "12px", borderRadius: "6px", borderColor: "#cbd5e1" }}
          />
          <Legend wrapperStyle={{ fontSize: "12px" }} />
          <Line type="monotone" dataKey="temperature" name="Temp (°C)" stroke="#dc2626" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="vibration" name="Vibration (mm/s)" stroke="#d97706" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="pressure" name="Pressure (bar)" stroke="#2563eb" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="power_draw" name="Power (kW)" stroke="#0f172a" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
