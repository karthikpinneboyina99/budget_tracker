interface KpiCardProps {
  label: string;
  value: string;
  subtext?: string;
  accent?: string;
}

export function KpiCard({ label, value, subtext, accent = "#b79bff" }: KpiCardProps) {
  return (
    <div style={{
      position: "relative",
      background: `linear-gradient(135deg, ${accent}0d 0%, transparent 55%), #111827`,
      border: "1px solid #1F2937",
      borderRadius: 14,
      padding: "20px 22px 18px",
      overflow: "hidden",
      minWidth: 0,
    }}>
      {/* Accent top bar */}
      <div style={{
        position: "absolute", top: 0, left: 0, right: 0, height: 2,
        background: `linear-gradient(90deg, ${accent}, ${accent}44)`,
        borderRadius: "14px 14px 0 0",
      }} />

      {/* Glow blob — decorative */}
      <div style={{
        position: "absolute", top: -20, right: -20,
        width: 80, height: 80, borderRadius: "50%",
        background: accent, opacity: 0.06, filter: "blur(20px)",
        pointerEvents: "none",
      }} />

      <p style={{
        fontSize: 10, fontWeight: 600, color: "var(--text-3)",
        textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 10,
      }}>
        {label}
      </p>

      <p style={{
        fontSize: 24, fontWeight: 700,
        color: accent,
        fontVariantNumeric: "tabular-nums",
        letterSpacing: "-0.03em",
        lineHeight: 1.1,
        textShadow: `0 0 24px ${accent}44`,
      }}>
        {value}
      </p>

      {subtext && (
        <p style={{ fontSize: 11, color: "var(--text-3)", marginTop: 8, letterSpacing: "0.01em" }}>
          {subtext}
        </p>
      )}
    </div>
  );
}
