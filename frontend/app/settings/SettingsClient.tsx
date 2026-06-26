"use client";
import { useState, useEffect } from "react";
import { Check, Download, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { GlassCard } from "@/components/GlassCard";
import { formatPaise } from "@/lib/currency";

interface Settings {
  id: number;
  current_balance_override: number | null;
  current_balance_as_of: string | null;
  safety_buffer_amount: number;
  home_meal_cost_estimate: number;
  roundup_unit: number;
  rollover_cap_multiplier: number;
  discretionary_category_ids: number[];
  mood_prompt_threshold_multiplier: number;
  updated_at: string;
}

function FieldRow({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-3 border-b border-white/08">
      <div className="flex-1">
        <p className="text-sm font-medium">{label}</p>
        {hint && <p className="text-faint text-xs mt-0.5">{hint}</p>}
      </div>
      <div className="shrink-0 w-44">{children}</div>
    </div>
  );
}

export function SettingsClient() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  // Local form state
  const [safetyBuffer, setSafetyBuffer] = useState("2000");
  const [homeMeal, setHomeMeal] = useState("70");
  const [roundupUnit, setRoundupUnit] = useState("50");
  const [rolloverCap, setRolloverCap] = useState("1.0");
  const [moodThreshold, setMoodThreshold] = useState("2.0");

  useEffect(() => {
    api.settings.get().then((res) => {
      const s = res as Settings;
      setSettings(s);
      setSafetyBuffer(String(s.safety_buffer_amount / 100));
      setHomeMeal(String(s.home_meal_cost_estimate / 100));
      setRoundupUnit(String(s.roundup_unit));
      setRolloverCap(String(s.rollover_cap_multiplier));
      setMoodThreshold(String(s.mood_prompt_threshold_multiplier));
    }).catch(() => {});
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await api.settings.update({
        safety_buffer_amount: Math.round(parseFloat(safetyBuffer) * 100),
        home_meal_cost_estimate: Math.round(parseFloat(homeMeal) * 100),
        roundup_unit: parseInt(roundupUnit),
        rollover_cap_multiplier: parseFloat(rolloverCap),
        mood_prompt_threshold_multiplier: parseFloat(moodThreshold),
      });
      setSettings(updated as Settings);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch { /* ignore */ } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div>
        <p className="label-caps mb-1">Preferences</p>
        <h1 className="num text-3xl font-bold brand-gradient">Settings</h1>
        {settings && (
          <p className="text-faint text-xs mt-1">Last updated {new Date(settings.updated_at).toLocaleDateString("en-IN")}</p>
        )}
      </div>

      <GlassCard className="p-6 divide-y divide-white/8">
        <p className="label-caps pb-3">Budget & Rollover</p>

        <FieldRow label="Rollover cap multiplier" hint="Max rollover = base_amount × this. Default 1.0 (can carry over up to 100% of budget).">
          <input
            type="number" step="0.1" min="0" max="3"
            value={rolloverCap}
            onChange={(e) => setRolloverCap(e.target.value)}
            className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50 num"
          />
        </FieldRow>

        <FieldRow label="Safety buffer" hint="Cash-flow forecast shows amber warning when projected balance falls below this.">
          <div className="relative">
            <span className="absolute left-3 top-2 text-faint text-sm">₹</span>
            <input
              type="number" value={safetyBuffer}
              onChange={(e) => setSafetyBuffer(e.target.value)}
              className="w-full bg-white/5 border border-white/15 rounded-xl pl-7 pr-3 py-2 text-sm focus:outline-none focus:border-purple-400/50 num"
            />
          </div>
        </FieldRow>
      </GlassCard>

      <GlassCard className="p-6 divide-y divide-white/8">
        <p className="label-caps pb-3">Insights & Analytics</p>

        <FieldRow label="Home-cooked meal estimate" hint="Used in the cost-per-meal comparison on the Insights page.">
          <div className="relative">
            <span className="absolute left-3 top-2 text-faint text-sm">₹</span>
            <input
              type="number" value={homeMeal}
              onChange={(e) => setHomeMeal(e.target.value)}
              className="w-full bg-white/5 border border-white/15 rounded-xl pl-7 pr-3 py-2 text-sm focus:outline-none focus:border-purple-400/50 num"
            />
          </div>
        </FieldRow>

        <FieldRow label="Round-up unit" hint="Hypothetical round-up savings are calculated to the nearest this many rupees.">
          <div className="relative">
            <span className="absolute left-3 top-2 text-faint text-sm">₹</span>
            <input
              type="number" value={roundupUnit}
              onChange={(e) => setRoundupUnit(e.target.value)}
              className="w-full bg-white/5 border border-white/15 rounded-xl pl-7 pr-3 py-2 text-sm focus:outline-none focus:border-purple-400/50 num"
            />
          </div>
        </FieldRow>

        <FieldRow label="Mood prompt threshold" hint="Show the mood-tagging prompt only when a transaction is this many × the category average.">
          <div className="flex items-center gap-2">
            <input
              type="number" step="0.5" min="1" max="10"
              value={moodThreshold}
              onChange={(e) => setMoodThreshold(e.target.value)}
              className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50 num"
            />
            <span className="text-faint text-xs shrink-0">× avg</span>
          </div>
        </FieldRow>
      </GlassCard>

      <GlassCard className="p-6">
        <p className="label-caps mb-4">Data Export</p>
        <div className="flex gap-3 flex-wrap">
          <a
            href="http://localhost:8000/api/v1/export/transactions"
            download="spendlens_transactions.csv"
            className="btn-tactile flex items-center gap-2 text-sm"
            style={{ background: "rgba(38,230,192,.2)", color: "var(--teal)" }}
          >
            <Download size={13} /> Export transactions CSV
          </a>
          <a
            href="http://localhost:8000/api/v1/export/backup"
            download="spendlens_backup.db"
            className="btn-tactile flex items-center gap-2 text-sm"
            style={{ background: "rgba(183,155,255,.15)", color: "var(--purple)" }}
          >
            <Download size={13} /> Download database backup
          </a>
        </div>
      </GlassCard>

      <div className="flex justify-end">
        <button
          onClick={handleSave}
          disabled={saving}
          className="btn-tactile flex items-center gap-2 disabled:opacity-50"
          style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
        >
          {saving ? <RefreshCw size={13} className="animate-spin" /> : <Check size={13} />}
          {saved ? "Saved!" : saving ? "Saving…" : "Save settings"}
        </button>
      </div>
    </div>
  );
}
