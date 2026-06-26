"use client";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { formatPaise } from "@/lib/currency";
import type { MonthlyTotals } from "@/lib/types";

interface Props { data: MonthlyTotals[]; title?: string; }

export function BarChartCard({ data, title = "Income vs Expenses" }: Props) {
  const cardStyle: React.CSSProperties = {
    background: "#111827", border: "1px solid #1F2937",
    borderRadius: 16, padding: "20px 20px 16px", display: "flex", flexDirection: "column", gap: 16,
  };

  if (!data.length) {
    return (
      <div style={cardStyle}>
        <p style={{ fontSize: 11, fontWeight: 600, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.07em" }}>{title}</p>
        <p style={{ fontSize: 13, color: "var(--text-3)", textAlign: "center", paddingTop: 32 }}>No data yet</p>
      </div>
    );
  }

  const chartData = data.map((m) => ({
    period: m.period,
    Income:   m.income_paise,
    Expenses: Math.abs(m.expenses_paise),
  }));

  const latest = chartData[chartData.length - 1];

  return (
    <div style={cardStyle}>
      {/* Header */}
      <div>
        <p style={{ fontSize: 11, fontWeight: 600, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 8 }}>
          {title}
        </p>
        {/* Legend dots */}
        <div style={{ display: "flex", gap: 16 }}>
          {[
            { label: "Income",   color: "#26e6c0", value: latest?.Income   },
            { label: "Expenses", color: "#ff9a63", value: latest?.Expenses },
          ].map(({ label, color, value }) => (
            <div key={label} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <div style={{ width: 8, height: 8, borderRadius: 2, background: color }} />
              <span style={{ fontSize: 11, color: "var(--text-3)" }}>{label}</span>
              {value !== undefined && (
                <span style={{ fontSize: 11, fontWeight: 600, color }}>{formatPaise(value)}</span>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Chart */}
      <ResponsiveContainer width="100%" height={180}>
        <BarChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }} barGap={3} barCategoryGap="28%">
          <CartesianGrid strokeDasharray="3 3" stroke="#1a2234" vertical={false} />
          <XAxis dataKey="period" tick={{ fill: "#4b5563", fontSize: 10 }} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(0)}k`} tick={{ fill: "#4b5563", fontSize: 10 }} axisLine={false} tickLine={false} width={44} />
          <Tooltip
            content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null;
              return (
                <div style={{ background: "#1E1E2E", border: "1px solid #2d2d44", borderRadius: 10, padding: "10px 14px", fontSize: 12 }}>
                  <p style={{ color: "#4b5563", marginBottom: 6 }}>{label}</p>
                  {payload.map((p) => (
                    <p key={p.name} style={{ color: p.fill as string, marginBottom: 2 }}>
                      {p.name}: {formatPaise(p.value as number)}
                    </p>
                  ))}
                </div>
              );
            }}
          />
          <Bar dataKey="Income"   fill="#26e6c0" radius={[4, 4, 0, 0]} maxBarSize={28} />
          <Bar dataKey="Expenses" fill="#ff9a63" radius={[4, 4, 0, 0]} maxBarSize={28} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
