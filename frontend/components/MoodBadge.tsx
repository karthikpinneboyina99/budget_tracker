const MOOD_META: Record<string, { emoji: string; label: string; color: string }> = {
  happy:     { emoji: "😊", label: "Happy",     color: "#3ee08a" },
  stressed:  { emoji: "😤", label: "Stressed",  color: "#ff5c6e" },
  bored:     { emoji: "😑", label: "Bored",     color: "#ffc862" },
  necessary: { emoji: "✅", label: "Necessary", color: "#62b2ff" },
  regret:    { emoji: "😬", label: "Regret",    color: "#ff9a63" },
};

interface Props {
  mood: string;
  className?: string;
}

export function MoodBadge({ mood, className = "" }: Props) {
  const meta = MOOD_META[mood];
  if (!meta) return null;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${className}`}
      style={{
        background: `${meta.color}22`,
        color: meta.color,
        border: `1px solid ${meta.color}44`,
      }}
      title={meta.label}
    >
      {meta.emoji} {meta.label}
    </span>
  );
}

export const MOOD_OPTIONS = Object.entries(MOOD_META).map(([value, m]) => ({
  value,
  label: `${m.emoji} ${m.label}`,
}));
