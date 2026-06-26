"use client";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine } from "recharts";
import { GlassCard } from "@/components/GlassCard";
import { DarkTooltip } from "@/components/charts/DarkTooltip";
import type { MonthlyTotals } from "@/lib/types";

interface Props { data: MonthlyTotals[]; title?: string; }

export function LineChartCard({ data, title = "Savings Rate" }: Props) {
  const withRate = data.filter((m) => m.savings_rate !== null);

  if (!withRate.length) {
    return (
      <GlassCard className="p-6">
        <p className="label-caps mb-1">{title}</p>
        <p className="text-muted text-sm mt-8 text-center">No income data yet</p>
      </GlassCard>
    );
  }

  const chartData = withRate.map((m) => ({ period: m.period, rate: m.savings_rate }));

  return (
    <GlassCard className="p-6">
      <p className="label-caps mb-4">{title}</p>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2A2A3E" />
          <XAxis dataKey="period" tick={{ fill: "var(--text-2)", fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} domain={[0, 1]} tick={{ fill: "var(--text-2)", fontSize: 10 }} axisLine={false} tickLine={false} width={40} />
          <Tooltip content={<DarkTooltip unit="percent" />} />
          <ReferenceLine y={0.2} stroke="rgba(255,92,110,0.3)" strokeDasharray="4 4" />
          <Line type="monotone" dataKey="rate" stroke="#ffc862" strokeWidth={2} dot={{ fill: "#ffc862", r: 3, strokeWidth: 0 }} activeDot={{ r: 5 }} />
        </LineChart>
      </ResponsiveContainer>
    </GlassCard>
  );
}
