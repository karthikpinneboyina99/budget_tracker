"use client";
import { useState, useEffect } from "react";
import { Plus, Target, Trash2, Check, X, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import { GlassCard } from "@/components/GlassCard";
import { ProgressRing } from "@/components/ProgressRing";
import { formatPaise } from "@/lib/currency";
import type { SavingsGoal } from "@/lib/types";

// ── goal card ─────────────────────────────────────────────────────────────────

function GoalCard({
  goal,
  onUpdate,
  onDelete,
}: {
  goal: SavingsGoal & { pct_complete: number; months_to_goal: number | null };
  onUpdate: (g: SavingsGoal & { pct_complete: number; months_to_goal: number | null }) => void;
  onDelete: () => void;
}) {
  const [editSaved, setEditSaved] = useState(false);
  const [savedVal, setSavedVal] = useState(String(goal.saved_so_far / 100));

  const isComplete = goal.status === "completed" || goal.saved_so_far >= goal.target_amount;
  const color = isComplete ? "var(--teal)" : goal.pct_complete >= 75 ? "var(--amber)" : "var(--purple)";

  const handleSave = async () => {
    const paise = Math.round(parseFloat(savedVal) * 100);
    if (isNaN(paise) || paise < 0 || paise > goal.target_amount) return;
    const updated = await api.goals.update(goal.id, { saved_so_far: paise });
    onUpdate(updated as typeof goal);
    setEditSaved(false);
  };

  return (
    <div className="glass p-5 rounded-2xl" style={{ opacity: isComplete ? 0.75 : 1 }}>
      <div className="flex items-start gap-4">
        <ProgressRing
          pct={goal.pct_complete}
          size={60}
          strokeWidth={5}
          color={color}
          pulse={goal.pct_complete >= 100}
        />
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-semibold text-sm">{goal.name}</p>
              {goal.goal_type === "seasonal_fund" && goal.linked_seasonal_label && (
                <span
                  className="text-xs px-2 py-0.5 rounded-full"
                  style={{ background: "rgba(255,200,98,.2)", color: "var(--amber)" }}
                >
                  {goal.linked_seasonal_label}
                </span>
              )}
            </div>
            <button
              onClick={onDelete}
              className="text-faint hover:text-red-400 transition-colors shrink-0"
            >
              <Trash2 size={13} />
            </button>
          </div>

          <div className="mt-3 grid grid-cols-3 gap-3">
            <div>
              <p className="label-caps mb-0.5">Target</p>
              <p className="num text-sm font-semibold">{formatPaise(goal.target_amount)}</p>
            </div>
            <div>
              <p className="label-caps mb-0.5">Saved</p>
              {editSaved ? (
                <div className="flex items-center gap-1">
                  <span className="text-xs text-faint">₹</span>
                  <input
                    autoFocus
                    type="number"
                    value={savedVal}
                    onChange={(e) => setSavedVal(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter") handleSave(); if (e.key === "Escape") setEditSaved(false); }}
                    className="w-20 bg-white/5 border border-white/20 rounded px-1.5 py-0.5 text-xs focus:outline-none"
                  />
                  <button onClick={handleSave} className="text-green-400"><Check size={11} /></button>
                  <button onClick={() => setEditSaved(false)} className="text-faint"><X size={11} /></button>
                </div>
              ) : (
                <button
                  onClick={() => setEditSaved(true)}
                  className="num text-sm font-semibold text-left hover:opacity-70"
                  style={{ color }}
                >
                  {formatPaise(goal.saved_so_far)}
                </button>
              )}
            </div>
            <div>
              <p className="label-caps mb-0.5">Monthly</p>
              <p className="num text-sm font-semibold">{formatPaise(goal.monthly_contribution)}</p>
            </div>
          </div>

          <div className="mt-2 flex items-center gap-4 text-xs text-faint">
            {goal.target_date && (
              <span>Due {goal.target_date}</span>
            )}
            {goal.months_to_goal && !isComplete && (
              <span style={{ color: "var(--teal)" }}>
                ~{goal.months_to_goal} months to go
              </span>
            )}
            {isComplete && (
              <span style={{ color: "var(--teal)" }}>Goal reached!</span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ── add form ──────────────────────────────────────────────────────────────────

function AddGoalForm({ onAdd }: { onAdd: (g: SavingsGoal & { pct_complete: number; months_to_goal: number | null }) => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [target, setTarget] = useState("");
  const [monthly, setMonthly] = useState("");
  const [savedSoFar, setSavedSoFar] = useState("0");
  const [targetDate, setTargetDate] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async () => {
    if (!name.trim() || !target) return;
    setSaving(true);
    try {
      const goal = await api.goals.create({
        name: name.trim(),
        target_amount: Math.round(parseFloat(target) * 100),
        monthly_contribution: monthly ? Math.round(parseFloat(monthly) * 100) : 0,
        saved_so_far: Math.round(parseFloat(savedSoFar || "0") * 100),
        target_date: targetDate || undefined,
      });
      onAdd(goal as SavingsGoal & { pct_complete: number; months_to_goal: number | null });
      setName(""); setTarget(""); setMonthly(""); setSavedSoFar("0"); setTargetDate("");
      setOpen(false);
    } catch { /* ignore */ } finally {
      setSaving(false);
    }
  };

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="glass p-4 rounded-2xl w-full flex items-center gap-3 text-sm text-muted hover:text-white transition-colors border border-dashed border-white/15 hover:border-white/30"
      >
        <Plus size={16} />
        Add savings goal
      </button>
    );
  }

  return (
    <div className="glass p-5 rounded-2xl space-y-3">
      <p className="label-caps mb-2">New goal</p>
      <input
        placeholder="Goal name (e.g. Emergency Fund)"
        value={name}
        onChange={(e) => setName(e.target.value)}
        className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50"
      />
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label-caps block mb-1">Target amount (₹)</label>
          <input
            type="number" placeholder="50000" value={target}
            onChange={(e) => setTarget(e.target.value)}
            className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50"
          />
        </div>
        <div>
          <label className="label-caps block mb-1">Monthly contribution (₹)</label>
          <input
            type="number" placeholder="5000" value={monthly}
            onChange={(e) => setMonthly(e.target.value)}
            className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50"
          />
        </div>
        <div>
          <label className="label-caps block mb-1">Already saved (₹)</label>
          <input
            type="number" placeholder="0" value={savedSoFar}
            onChange={(e) => setSavedSoFar(e.target.value)}
            className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50"
          />
        </div>
        <div>
          <label className="label-caps block mb-1">Target date</label>
          <input
            type="date" value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none focus:border-purple-400/50"
          />
        </div>
      </div>
      <div className="flex gap-2 pt-1">
        <button
          onClick={handleSubmit}
          disabled={saving || !name || !target}
          className="btn-tactile flex items-center gap-1.5 text-sm disabled:opacity-50"
          style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
        >
          <Check size={13} /> {saving ? "Saving…" : "Save goal"}
        </button>
        <button onClick={() => setOpen(false)} className="text-sm text-faint hover:text-white px-3 py-2">
          Cancel
        </button>
      </div>
    </div>
  );
}

// ── simple timeline ───────────────────────────────────────────────────────────

function GoalTimeline({ goals }: { goals: Array<SavingsGoal & { months_to_goal: number | null; pct_complete: number }> }) {
  const dated = goals.filter((g) => g.target_date && g.status === "active");
  if (!dated.length) return null;

  const today = new Date();
  const maxDate = new Date(Math.max(...dated.map((g) => new Date(g.target_date!).getTime())));
  const totalDays = Math.max(1, (maxDate.getTime() - today.getTime()) / 86400000);

  return (
    <GlassCard className="p-5">
      <div className="flex items-center gap-2 mb-4">
        <TrendingUp size={16} style={{ color: "var(--purple)" }} />
        <p className="label-caps">Goal timeline</p>
      </div>
      <div className="space-y-3">
        {dated.map((g) => {
          const end = new Date(g.target_date!);
          const width = Math.min(100, Math.max(5, ((end.getTime() - today.getTime()) / 86400000 / totalDays) * 100));
          const color = g.pct_complete >= 75 ? "var(--amber)" : "var(--purple)";
          return (
            <div key={g.id}>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-muted">{g.name}</span>
                <span className="num text-faint">{g.target_date}</span>
              </div>
              <div className="h-5 rounded-full overflow-hidden" style={{ background: "rgba(255,255,255,.07)" }}>
                <div
                  className="h-full rounded-full flex items-center pl-2"
                  style={{ width: `${width}%`, background: `${color}44`, border: `1px solid ${color}66` }}
                >
                  <span className="num text-xs font-medium" style={{ color }}>{g.pct_complete.toFixed(0)}%</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </GlassCard>
  );
}

// ── main ──────────────────────────────────────────────────────────────────────

type EnrichedGoal = SavingsGoal & { pct_complete: number; months_to_goal: number | null };

export function GoalsClient() {
  const [goals, setGoals] = useState<EnrichedGoal[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.goals.list().then((gs) => {
      setGoals(gs as EnrichedGoal[]);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  const handleDelete = async (id: number) => {
    await api.goals.delete(id);
    setGoals((gs) => gs.filter((g) => g.id !== id));
  };

  const totalTarget = goals.filter((g) => g.status === "active").reduce((s, g) => s + g.target_amount, 0);
  const totalSaved = goals.filter((g) => g.status === "active").reduce((s, g) => s + g.saved_so_far, 0);

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <p className="label-caps mb-1">Savings planning</p>
        <h1 className="num text-3xl font-bold brand-gradient">Goals</h1>
      </div>

      {goals.length > 0 && (
        <div className="grid grid-cols-2 gap-3">
          <div className="glass p-4 rounded-2xl">
            <p className="label-caps mb-1">Total target</p>
            <p className="num text-lg font-semibold" style={{ color: "var(--purple)" }}>{formatPaise(totalTarget)}</p>
          </div>
          <div className="glass p-4 rounded-2xl">
            <p className="label-caps mb-1">Total saved</p>
            <p className="num text-lg font-semibold" style={{ color: "var(--teal)" }}>{formatPaise(totalSaved)}</p>
          </div>
        </div>
      )}

      {loading ? (
        <GlassCard className="p-10 text-center">
          <div className="mx-auto w-8 h-8 border-2 border-purple-400/30 border-t-purple-400 rounded-full animate-spin" />
        </GlassCard>
      ) : (
        <>
          <GoalTimeline goals={goals} />
          <div className="space-y-3">
            {goals.length === 0 && (
              <GlassCard className="p-8 text-center">
                <Target size={32} className="mx-auto mb-3 opacity-30" />
                <p className="text-muted text-sm">No goals yet. Add your first savings goal below.</p>
              </GlassCard>
            )}
            {goals.map((g) => (
              <GoalCard
                key={g.id}
                goal={g}
                onUpdate={(updated) => setGoals((gs) => gs.map((x) => (x.id === updated.id ? updated : x)))}
                onDelete={() => handleDelete(g.id)}
              />
            ))}
            <AddGoalForm onAdd={(g) => setGoals((gs) => [...gs, g])} />
          </div>
        </>
      )}
    </div>
  );
}
