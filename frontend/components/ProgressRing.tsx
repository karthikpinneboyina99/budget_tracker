interface ProgressRingProps {
  pct: number;
  color: string;
  size?: number;
  strokeWidth?: number;
  pulse?: boolean;
  label?: string;
}

export function ProgressRing({
  pct,
  color,
  size = 68,
  strokeWidth = 7,
  pulse = false,
  label,
}: ProgressRingProps) {
  const r = (size - strokeWidth) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - Math.min(pct, 100) / 100);
  const cx = size / 2;
  const cy = size / 2;

  return (
    <div className="text-center">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle
          cx={cx} cy={cy} r={r}
          fill="none"
          stroke="rgba(255,255,255,0.09)"
          strokeWidth={strokeWidth}
        />
        <circle
          cx={cx} cy={cy} r={r}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          transform={`rotate(-90 ${cx} ${cy})`}
          style={{ filter: `drop-shadow(0 0 10px ${color}88)` }}
          className={pulse ? "pulse-glow" : undefined}
        />
      </svg>
      {label && (
        <div className="text-faint mt-1" style={{ fontSize: 11 }}>{label}</div>
      )}
    </div>
  );
}
