"use client";
import { formatPaise } from "@/lib/currency";

const STYLE: React.CSSProperties = {
  background: "#1E1E2E",
  border: "1px solid #333",
  borderRadius: 8,
  padding: "8px 12px",
  fontSize: 12,
  color: "#fff",
  boxShadow: "0 4px 16px rgba(0,0,0,0.5)",
  lineHeight: 1.6,
};

interface Entry {
  name: string;
  value: number;
  color?: string;
}

interface Props {
  active?: boolean;
  payload?: Entry[];
  label?: string;
  unit?: "paise" | "percent" | "count" | "raw";
  formatValue?: (v: number) => string;
}

function fmt(v: number, unit: Props["unit"], custom?: (v: number) => string): string {
  if (custom) return custom(v);
  if (unit === "paise")   return formatPaise(Math.abs(v));
  if (unit === "percent") return `${(v * 100).toFixed(1)}%`;
  if (unit === "count")   return v.toLocaleString("en-IN");
  return String(v);
}

export function DarkTooltip({ active, payload, label, unit = "paise", formatValue }: Props) {
  if (!active || !payload?.length) return null;
  return (
    <div style={STYLE}>
      {label && (
        <p style={{ fontWeight: 600, marginBottom: 4, color: "#e4e4f0" }}>{label}</p>
      )}
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color ?? "#a1a1aa" }}>
          {p.name !== "value" && p.name ? `${p.name}: ` : ""}
          {fmt(p.value, unit, formatValue)}
        </p>
      ))}
    </div>
  );
}
