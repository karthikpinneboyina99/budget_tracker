"use client";
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { formatPaise } from "@/lib/currency";
import type { MonthlyTotals } from "@/lib/types";

interface Props { data: MonthlyTotals[]; title?: string; }

export function AreaChartCard({ data, title = "Monthly Spend Trend" }: Props) {
  const cardStyle: React.CSSProperties = {
    background: "#111827", border: "1px solid #1F2937",
    borderRadius: 16, padding: "20px 20px 16px", display: "flex", flexDirection: "column", gap: 16,
  };

  if (!data.length) {
    return (
      <div style={cardStyle}>
        <p style={{ fontSize: 11, fontWeight: 600, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.07em" }}>{title}</p>
        <p style={{ fontSize: 13, color: "var(--text-3)", textAlign: "center", paddingTop: 32 }}>No trend data yet</p>
      </div>
    );
  }

  const chartData = data.map((m) => ({ period: m.period, Spend: Math.abs(m.expenses_paise) }));
  const maxSpend  = Math.max(...chartData.map((d) => d.Spend), 1);
  const lastTwo   = chartData.slice(-2);
  const trend     = lastTwo.length === 2 ? lastTwo[1].Spend - lastTwo[0].Spend : 0;
  const trendPct  = lastTwo.length === 2 && lastTwo[0].Spend > 0
    ? ((trend / lastTwo[0].Spend) * 100).toFixed(0)
    : null;

  return (
    <div style={cardStyle}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
        <div>
          <p style={{ fontSize: 11, fontWeight: 600, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 4 }}>
            {title}
          </p>
          <p style={{ fontSize: 20, fontWeight: 700, color: "var(--text-1)", letterSpacing: "-0.02em", fontVariantNumeric: "tabular-nums" }}>
            {formatPaise(maxSpend)}
            <span style={{ fontSize: 11, fontWeight: 400, color: "var(--text-3)", marginLeft: 6 }}>peak month</span>
          </p>
        </div>
        {trendPct !== null && (
          <div style={{
            fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 20,
            background: trend > 0 ? "rgba(255,92,110,0.12)" : "rgba(38,230,192,0.12)",
            color: trend > 0 ? "#ff5c6e" : "#26e6c0",
            border: `1px solid ${trend > 0 ? "rgba(255,92,110,0.25)" : "rgba(38,230,192,0.25)"}`,
          }}>
            {trend > 0 ? "↑" : "↓"} {Math.abs(Number(trendPct))}%
          </div>
        )}
      </div>

      {/* Chart */}
      <ResponsiveContainer width="100%" height={180}>
        <AreaChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="tealGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%"  stopColor="#26e6c0" stopOpacity={0.3} />
              <stop offset="100%" stopColor="#26e6c0" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1a2234" vertical={false} />
          <XAxis dataKey="period" tick={{ fill: "#4b5563", fontSize: 10 }} axisLine={false} tickLine={false} />
          <YAxis
            tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(0)}k`}
            tick={{ fill: "#4b5563", fontSize: 10 }} axisLine={false} tickLine={false} width={44}
          />
          <Tooltip
            content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null;
              return (
                <div style={{ background: "#1E1E2E", border: "1px solid #2d2d44", borderRadius: 10, padding: "10px 14px", fontSize: 12 }}>
                  <p style={{ color: "#4b5563", marginBottom: 4 }}>{label}</p>
                  <p style={{ color: "#26e6c0", fontWeight: 600 }}>{formatPaise(payload[0].value as number)}</p>
                </div>
              );
            }}
          />
          <Area type="monotone" dataKey="Spend" stroke="#26e6c0" strokeWidth={2}
            fill="url(#tealGrad)"
            dot={false}
            activeDot={{ r: 4, fill: "#26e6c0", stroke: "#111827", strokeWidth: 2 }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
