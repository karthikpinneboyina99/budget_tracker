"use client";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { formatPaise } from "@/lib/currency";
import type { CategoryTotal } from "@/lib/types";

const PALETTE = [
  "#b79bff", "#26e6c0", "#ff9a63", "#ffc862",
  "#ff5c6e", "#62b2ff", "#3ee08a", "#9b7fe0",
];

function fmtShort(paise: number): string {
  const inr = paise / 100;
  if (inr >= 100000) return `₹${(inr / 100000).toFixed(1)}L`;
  if (inr >= 1000)   return `₹${(inr / 1000).toFixed(0)}k`;
  return `₹${inr.toFixed(0)}`;
}

interface Props { data: CategoryTotal[]; title?: string; }

export function PieChartCard({ data, title = "Spend by Category" }: Props) {
  const expenses = data
    .filter((d) => d.total_paise < 0)
    .map((d) => ({ ...d, abs: Math.abs(d.total_paise) }))
    .sort((a, b) => b.abs - a.abs);

  const total = expenses.reduce((s, d) => s + d.abs, 0);

  if (!expenses.length) {
    return (
      <div style={{
        background: "#111827", border: "1px solid #1F2937", borderRadius: 16,
        padding: 24, display: "flex", alignItems: "center", justifyContent: "center", minHeight: 200,
      }}>
        <p style={{ fontSize: 13, color: "var(--text-3)" }}>No expense data yet</p>
      </div>
    );
  }

  // Build unified slice array (pie + legend use same list → colors always match)
  const MAX_SLICES = 7;
  const top  = expenses.slice(0, MAX_SLICES);
  const rest = expenses.slice(MAX_SLICES);
  const restTotal = rest.reduce((s, d) => s + d.abs, 0);

  const slices: { name: string; value: number }[] = top.map((d) => ({
    name: d.category_short_label ?? "Other",
    value: d.abs,
  }));
  // Never call the rollup "Other" — that name may already be in use above
  if (restTotal > 0) {
    slices.push({ name: `+${rest.length} more`, value: restTotal });
  }

  const chartData = slices; // alias kept for JSX below
  const listItems = slices;

  return (
    <div style={{
      background: "#111827",
      border: "1px solid #1F2937",
      borderRadius: 16,
      overflow: "hidden",
      display: "flex",
      flexDirection: "column",
    }}>
      {/* Card header */}
      <div style={{ padding: "20px 24px 16px", borderBottom: "1px solid #1a2234" }}>
        <p style={{ fontSize: 11, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 2 }}>
          {title}
        </p>
        <p style={{ fontSize: 22, fontWeight: 700, color: "var(--text-1)", letterSpacing: "-0.02em", fontVariantNumeric: "tabular-nums" }}>
          {formatPaise(total)}
          <span style={{ fontSize: 12, fontWeight: 400, color: "var(--text-3)", marginLeft: 8, letterSpacing: 0 }}>this period</span>
        </p>
      </div>

      {/* Body: donut left, legend right */}
      <div style={{ display: "flex", padding: "4px 0" }}>

        {/* Donut — fixed size, no overflow possible */}
        <div style={{ width: 200, height: 220, position: "relative", flexShrink: 0 }}>
          <ResponsiveContainer width="100%" height="100%">
            <PieChart margin={{ top: 10, right: 10, bottom: 10, left: 10 }}>
              <Pie
                data={chartData}
                cx="50%" cy="50%"
                innerRadius={60} outerRadius={85}
                paddingAngle={2}
                dataKey="value"
                strokeWidth={0}
              >
                {chartData.map((_, i) => (
                  <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
                ))}
              </Pie>
              <Tooltip
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const d = payload[0];
                  const pct = total > 0 ? ((d.value as number) / total * 100).toFixed(1) : "0";
                  return (
                    <div style={{ background: "#1E1E2E", border: "1px solid #2d2d44", borderRadius: 10, padding: "10px 14px", fontSize: 12 }}>
                      <p style={{ fontWeight: 600, color: "#e4e4f0", marginBottom: 4 }}>{d.name}</p>
                      <p style={{ color: d.payload?.fill ?? "#b79bff" }}>{formatPaise(d.value as number)}</p>
                      <p style={{ color: "var(--text-3)", marginTop: 2 }}>{pct}% of spend</p>
                    </div>
                  );
                }}
              />
            </PieChart>
          </ResponsiveContainer>

          {/* Center label — CSS overlay, pointer-events none */}
          <div style={{
            position: "absolute", top: "50%", left: "50%",
            transform: "translate(-50%, -50%)",
            textAlign: "center", pointerEvents: "none",
          }}>
            <p style={{ fontSize: 10, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 3 }}>spent</p>
            <p style={{ fontSize: 16, fontWeight: 700, color: "var(--text-1)", letterSpacing: "-0.02em", lineHeight: 1 }}>
              {fmtShort(total)}
            </p>
          </div>
        </div>

        {/* Divider */}
        <div style={{ width: 1, background: "#1a2234", margin: "16px 0" }} />

        {/* Category legend — custom, no Recharts Legend */}
        <div style={{ flex: 1, padding: "16px 20px", display: "flex", flexDirection: "column", justifyContent: "center", gap: 0 }}>
          {listItems.map((item, i) => {
            const color = PALETTE[i % PALETTE.length];
            const pct = total > 0 ? (item.value / total) * 100 : 0;
            return (
              <div key={`${item.name}-${i}`} style={{ display: "flex", alignItems: "center", gap: 10, padding: "7px 0", borderBottom: i < listItems.length - 1 ? "1px solid #1a2234" : "none" }}>
                {/* Color swatch */}
                <div style={{ width: 8, height: 8, borderRadius: 2, background: color, flexShrink: 0 }} />

                {/* Name */}
                <span style={{
                  flex: 1, fontSize: 12, color: "var(--text-2)",
                  overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
                }}>
                  {item.name}
                </span>

                {/* Pct badge */}
                <span style={{ fontSize: 11, color: "var(--text-3)", flexShrink: 0, minWidth: 32, textAlign: "right" }}>
                  {pct.toFixed(0)}%
                </span>

                {/* Amount */}
                <span style={{ fontSize: 12, fontWeight: 600, color, flexShrink: 0, minWidth: 64, textAlign: "right" }}>
                  {fmtShort(item.value)}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
