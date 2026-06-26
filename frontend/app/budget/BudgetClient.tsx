"use client";
import { useState, useEffect } from "react";
import { Sparkles, Plus, Trash2, ChevronLeft, ChevronRight, Check, Pencil } from "lucide-react";
import { api } from "@/lib/api";
import { GlassCard } from "@/components/GlassCard";
import { ProgressRing } from "@/components/ProgressRing";
import { formatPaise } from "@/lib/currency";
import type { BudgetGoal, BudgetSuggestion, Category } from "@/lib/types";

// ── helpers ──────────────────────────────────────────────────────────────────

function prevMonth(period: string): string {
  const [y, m] = period.split("-").map(Number);
  const d = new Date(y, m - 2, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}
function nextMonth(period: string): string {
  const [y, m] = period.split("-").map(Number);
  const d = new Date(y, m, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}
function currentPeriod(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function statusColor(status: string): string {
  if (status === "over") return "var(--red)";
  if (status === "warning") return "var(--amber)";
  return "var(--teal)";
}

// ── AI Wizard ─────────────────────────────────────────────────────────────────

interface WizardProps {
  period: string;
  categories: Category[];
  onDone: () => void;
}

function AiWizard({ period, categories, onDone }: WizardProps) {
  const [phase, setPhase] = useState<"idle" | "loading" | "review" | "saving">("idle");
  const [suggestions, setSuggestions] = useState<BudgetSuggestion[]>([]);
  const [amounts, setAmounts] = useState<Record<number, string>>({});
  const [error, setError] = useState("");

  const catById = Object.fromEntries(categories.map((c) => [c.id, c]));

  const runSuggest = async () => {
    setPhase("loading");
    setError("");
    try {
      const res = await api.budget.suggest(3);
      setSuggestions(res);
      const initial: Record<number, string> = {};
      res.forEach((s, i) => {
        initial[i] = String(Math.round(s.suggested_monthly_budget / 100));
      });
      setAmounts(initial);
      setPhase("review");
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Unknown error";
      if (msg.includes("422")) {
        setError("Not enough spending history — add transactions first.");
      } else if (msg.includes("503")) {
        setError("AI is unavailable right now. Try again later.");
      } else {
        setError(msg);
      }
      setPhase("idle");
    }
  };

  const handleConfirm = async () => {
    setPhase("saving");
    for (let i = 0; i < suggestions.length; i++) {
      const s = suggestions[i];
      if (!s.category_id) continue;
      const paise = Math.round(Number(amounts[i] || 0) * 100);
      if (paise <= 0) continue;
      await api.budget.create({
        category_id: s.category_id,
        period,
        base_amount: paise,
      });
    }
    onDone();
  };

  if (phase === "idle") {
    return (
      <GlassCard className="p-10 text-center">
        <div
          className="mx-auto w-16 h-16 rounded-2xl flex items-center justify-center mb-5"
          style={{ background: "linear-gradient(135deg, rgba(183,155,255,.35), rgba(38,230,192,.25))" }}
        >
          <Sparkles size={28} style={{ color: "var(--purple)" }} />
        </div>
        <h2 className="num text-xl font-semibold mb-2">AI Budget Setup</h2>
        <p className="text-muted text-sm mb-6 max-w-sm mx-auto">
          SpendLens analyses your past 3 months of spending and suggests realistic budgets per category.
        </p>
        {error && <p className="text-red-400 text-sm mb-4">{error}</p>}
        <button
          onClick={runSuggest}
          className="btn-tactile inline-flex gap-2 items-center"
          style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
        >
          <Sparkles size={14} /> Analyse my spending
        </button>
      </GlassCard>
    );
  }

  if (phase === "loading") {
    return (
      <GlassCard className="p-10 text-center">
        <div className="mx-auto w-10 h-10 border-2 border-purple-400/40 border-t-purple-400 rounded-full animate-spin mb-4" />
        <p className="text-muted text-sm">Analysing your spending history…</p>
      </GlassCard>
    );
  }

  if (phase === "review") {
    return (
      <GlassCard className="p-6">
        <div className="flex items-center justify-between mb-5">
          <div>
            <p className="label-caps">AI Suggestions · {period}</p>
            <p className="text-muted text-xs mt-1">Edit any amount, then confirm to save all.</p>
          </div>
          <button
            onClick={handleConfirm}
            className="btn-tactile flex items-center gap-2 text-sm"
            style={{ background: "linear-gradient(135deg, rgba(62,224,138,.4), rgba(38,230,192,.3))" }}
          >
            <Check size={14} /> Save all budgets
          </button>
        </div>
        <div className="space-y-3">
          {suggestions.map((s, i) => {
            const cat = s.category_id ? catById[s.category_id] : null;
            return (
              <div key={i} className="glass-chip p-4 flex items-start gap-4" style={{ borderRadius: 14 }}>
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-sm">{cat?.short_label ?? s.category}</p>
                  <p className="text-faint text-xs mt-0.5 leading-relaxed">{s.rationale}</p>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="text-muted text-xs">₹</span>
                  <input
                    type="number"
                    min={0}
                    step={50}
                    value={amounts[i] ?? ""}
                    onChange={(e) => setAmounts((a) => ({ ...a, [i]: e.target.value }))}
                    className="w-24 bg-white/5 border border-white/15 rounded-lg px-2 py-1 text-sm text-right focus:outline-none focus:border-purple-400/50 num"
                  />
                </div>
              </div>
            );
          })}
        </div>
      </GlassCard>
    );
  }

  return (
    <GlassCard className="p-10 text-center">
      <div className="mx-auto w-10 h-10 border-2 border-green-400/40 border-t-green-400 rounded-full animate-spin mb-4" />
      <p className="text-muted text-sm">Saving budgets…</p>
    </GlassCard>
  );
}

// ── budget card ───────────────────────────────────────────────────────────────

function BudgetCard({ goal, onDelete, onUpdate }: {
  goal: BudgetGoal;
  onDelete: () => void;
  onUpdate: (paise: number) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [editVal, setEditVal] = useState(String(Math.round(goal.base_amount / 100)));

  const color = statusColor(goal.status);
  const ringPct = Math.min(goal.pct_used, 100);

  const handleSave = () => {
    const paise = Math.round(Number(editVal) * 100);
    if (paise > 0) onUpdate(paise);
    setEditing(false);
  };

  return (
    <div className="glass p-5 flex flex-col gap-4" style={{ borderRadius: 20 }}>
      {/* header */}
      <div className="flex items-start justify-between">
        <div>
          <p className="font-medium text-sm">{goal.category_short_label ?? "Unknown"}</p>
          {goal.rollover_in > 0 && (
            <p className="text-xs mt-0.5" style={{ color: "var(--teal)", opacity: 0.8 }}>
              +{formatPaise(goal.rollover_in)} rollover
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setEditing((e) => !e)} className="text-faint hover:text-white transition-colors">
            <Pencil size={13} />
          </button>
          <button onClick={onDelete} className="text-faint hover:text-red-400 transition-colors">
            <Trash2 size={13} />
          </button>
        </div>
      </div>

      {/* ring + amounts */}
      <div className="flex items-center gap-5">
        <ProgressRing
          pct={ringPct}
          color={color}
          size={72}
          strokeWidth={7}
          pulse={goal.status === "over"}
          label={`${goal.pct_used.toFixed(0)}%`}
        />
        <div className="flex-1 space-y-1.5">
          <div className="flex justify-between text-xs">
            <span className="text-muted">Spent</span>
            <span className="num font-medium" style={{ color }}>
              {formatPaise(goal.actual_spend_paise)}
            </span>
          </div>
          <div className="flex justify-between text-xs">
            <span className="text-muted">Budget</span>
            <span className="num">{formatPaise(goal.effective_amount)}</span>
          </div>
          <div className="flex justify-between text-xs">
            <span className="text-muted">Left</span>
            <span className="num" style={{ color: goal.status === "over" ? "var(--red)" : "var(--teal)" }}>
              {formatPaise(Math.max(0, goal.effective_amount - goal.actual_spend_paise))}
            </span>
          </div>
        </div>
      </div>

      {/* progress bar */}
      <div className="h-1.5 rounded-full bg-white/10 overflow-hidden">
        <div
          className="h-full rounded-full transition-all"
          style={{ width: `${Math.min(ringPct, 100)}%`, background: color, boxShadow: `0 0 8px ${color}88` }}
        />
      </div>

      {/* inline edit */}
      {editing && (
        <div className="flex items-center gap-2 pt-1 border-t border-white/10">
          <span className="text-muted text-xs">New budget ₹</span>
          <input
            type="number"
            min={1}
            step={100}
            value={editVal}
            onChange={(e) => setEditVal(e.target.value)}
            autoFocus
            className="flex-1 bg-white/5 border border-white/15 rounded-lg px-2 py-1 text-sm num focus:outline-none focus:border-purple-400/50"
          />
          <button
            onClick={handleSave}
            className="text-xs px-3 py-1 rounded-lg"
            style={{ background: "rgba(183,155,255,.25)", color: "var(--purple)" }}
          >
            Save
          </button>
        </div>
      )}
    </div>
  );
}

// ── add manual goal ───────────────────────────────────────────────────────────

function AddGoalRow({ period, categories, onAdded }: {
  period: string;
  categories: Category[];
  onAdded: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [catId, setCatId] = useState("");
  const [amount, setAmount] = useState("");

  const expenseCats = categories.filter((c) => c.type === "expense");

  const handleAdd = async () => {
    if (!catId || !amount) return;
    await api.budget.create({
      category_id: Number(catId),
      period,
      base_amount: Math.round(Number(amount) * 100),
    });
    setCatId(""); setAmount(""); setOpen(false);
    onAdded();
  };

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="glass p-4 flex items-center gap-3 w-full hover:bg-white/10 transition-colors text-left"
        style={{ borderRadius: 20, border: "1px dashed rgba(255,255,255,0.15)" }}
      >
        <Plus size={16} style={{ color: "var(--purple)" }} />
        <span className="text-muted text-sm">Add budget manually</span>
      </button>
    );
  }

  return (
    <div className="glass p-5 space-y-3" style={{ borderRadius: 20 }}>
      <p className="text-sm font-medium">New budget · {period}</p>
      <select
        value={catId}
        onChange={(e) => setCatId(e.target.value)}
        className="w-full bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm focus:outline-none"
      >
        <option value="">Select category…</option>
        {expenseCats.map((c) => (
          <option key={c.id} value={c.id}>{c.short_label}</option>
        ))}
      </select>
      <div className="flex items-center gap-2">
        <span className="text-muted text-sm">₹</span>
        <input
          type="number"
          min={1}
          step={100}
          placeholder="Monthly budget"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          className="flex-1 bg-white/5 border border-white/15 rounded-xl px-3 py-2 text-sm num focus:outline-none"
        />
      </div>
      <div className="flex gap-2">
        <button
          onClick={handleAdd}
          disabled={!catId || !amount}
          className="btn-tactile text-sm disabled:opacity-40"
          style={{ background: "rgba(183,155,255,.3)" }}
        >
          Add
        </button>
        <button onClick={() => setOpen(false)} className="text-muted text-sm px-3 hover:text-white transition-colors">
          Cancel
        </button>
      </div>
    </div>
  );
}

// ── main ──────────────────────────────────────────────────────────────────────

export function BudgetClient({ categories }: { categories: Category[] }) {
  const [period, setPeriod] = useState(currentPeriod);
  const [goals, setGoals] = useState<BudgetGoal[]>([]);
  const [loading, setLoading] = useState(true);
  const [showWizard, setShowWizard] = useState(false);
  const [toast, setToast] = useState<{ msg: string; type: "info" | "error" } | null>(null);

  const showToast = (msg: string, type: "info" | "error" = "info") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 4000);
  };

  const load = async (p: string) => {
    setLoading(true);
    try {
      const res = await api.budget.list(p);
      setGoals(res);
    } catch { /* ignore */ } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(period); }, [period]);

  const handleDelete = async (id: number) => {
    await api.budget.delete(id);
    setGoals((g) => g.filter((x) => x.id !== id));
  };

  const handleUpdate = async (id: number, paise: number) => {
    const updated = await api.budget.update(id, { base_amount: paise });
    setGoals((g) => g.map((x) => (x.id === id ? updated : x)));
  };

  const handleRollover = async () => {
    const from = prevMonth(period);
    const res = await api.budget.rollover(from, period);
    if (res.rolled_over_goals === 0) {
      showToast(`No budgets found in ${from} to roll over. Use "Set up with AI" instead.`, "info");
    } else {
      showToast(`Rolled over ${res.rolled_over_goals} budget${res.rolled_over_goals !== 1 ? "s" : ""} from ${from}.`);
      load(period);
    }
  };

  const totalBudget = goals.reduce((s, g) => s + g.effective_amount, 0);
  const totalSpent = goals.reduce((s, g) => s + g.actual_spend_paise, 0);
  const overCount = goals.filter((g) => g.status === "over").length;

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Toast */}
      {toast && (
        <div style={{
          position: "fixed", bottom: 24, left: "50%", transform: "translateX(-50%)",
          background: toast.type === "error" ? "rgba(255,92,110,0.15)" : "rgba(38,230,192,0.12)",
          border: `1px solid ${toast.type === "error" ? "rgba(255,92,110,0.35)" : "rgba(38,230,192,0.3)"}`,
          color: toast.type === "error" ? "#ff5c6e" : "#26e6c0",
          borderRadius: 12, padding: "12px 20px", fontSize: 13, fontWeight: 500,
          zIndex: 9999, backdropFilter: "blur(12px)", maxWidth: 420, textAlign: "center",
          boxShadow: "0 8px 32px rgba(0,0,0,0.4)",
        }}>
          {toast.msg}
        </div>
      )}

      {/* Header */}
      <div className="flex items-end justify-between flex-wrap gap-3">
        <div>
          <p className="label-caps mb-1">Monthly limits</p>
          <h1 className="num text-3xl font-bold brand-gradient">Budget Tracker</h1>
        </div>

        {/* Period nav */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => setPeriod(prevMonth)}
            className="glass-chip p-2 hover:opacity-70 transition-opacity"
            style={{ borderRadius: 8 }}
          >
            <ChevronLeft size={14} />
          </button>
          <span className="num text-sm font-medium px-2">{period}</span>
          <button
            onClick={() => setPeriod(nextMonth)}
            className="glass-chip p-2 hover:opacity-70 transition-opacity"
            style={{ borderRadius: 8 }}
          >
            <ChevronRight size={14} />
          </button>
        </div>
      </div>

      {/* Summary strip */}
      {goals.length > 0 && (
        <div className="grid grid-cols-3 gap-3">
          <div className="glass p-4" style={{ borderRadius: 16 }}>
            <p className="label-caps mb-1">Total Budget</p>
            <p className="num text-lg font-semibold" style={{ color: "var(--purple)" }}>
              {formatPaise(totalBudget)}
            </p>
          </div>
          <div className="glass p-4" style={{ borderRadius: 16 }}>
            <p className="label-caps mb-1">Total Spent</p>
            <p className="num text-lg font-semibold" style={{ color: totalSpent > totalBudget ? "var(--red)" : "var(--coral)" }}>
              {formatPaise(totalSpent)}
            </p>
          </div>
          <div className="glass p-4" style={{ borderRadius: 16 }}>
            <p className="label-caps mb-1">Over Limit</p>
            <p className="num text-lg font-semibold" style={{ color: overCount > 0 ? "var(--red)" : "var(--teal)" }}>
              {overCount} {overCount === 1 ? "category" : "categories"}
            </p>
          </div>
        </div>
      )}

      {/* AI wizard */}
      {showWizard ? (
        <AiWizard
          period={period}
          categories={categories}
          onDone={() => { setShowWizard(false); load(period); }}
        />
      ) : loading ? (
        <GlassCard className="p-10 text-center">
          <div className="mx-auto w-8 h-8 border-2 border-purple-400/30 border-t-purple-400 rounded-full animate-spin" />
        </GlassCard>
      ) : goals.length === 0 ? (
        <div style={{
          background: "linear-gradient(135deg, rgba(183,155,255,0.06) 0%, rgba(38,230,192,0.04) 100%), #111827",
          border: "1px solid rgba(183,155,255,0.18)",
          borderRadius: 20,
          padding: "48px 32px",
          textAlign: "center",
        }}>
          {/* Icon */}
          <div style={{
            width: 64, height: 64, borderRadius: 18, margin: "0 auto 20px",
            background: "linear-gradient(135deg, rgba(183,155,255,0.25), rgba(38,230,192,0.15))",
            border: "1px solid rgba(183,155,255,0.25)",
            display: "flex", alignItems: "center", justifyContent: "center",
          }}>
            <Sparkles size={28} style={{ color: "#b79bff" }} />
          </div>

          <h2 style={{ fontSize: 20, fontWeight: 700, color: "var(--text-1)", marginBottom: 8, letterSpacing: "-0.02em" }}>
            No budgets for {period}
          </h2>
          <p style={{ fontSize: 14, color: "var(--text-3)", maxWidth: 380, margin: "0 auto 32px", lineHeight: 1.65 }}>
            SpendLens analyses your past 3 months of transactions and suggests realistic limits for each category.
          </p>

          {/* Primary CTA */}
          <button
            onClick={() => setShowWizard(true)}
            style={{
              display: "inline-flex", alignItems: "center", gap: 8,
              padding: "12px 24px", borderRadius: 12, fontSize: 14, fontWeight: 600, cursor: "pointer",
              background: "linear-gradient(135deg, #b79bff, #7c5cbf)",
              color: "#fff", border: "none",
              boxShadow: "0 4px 20px rgba(183,155,255,0.35)",
              marginBottom: 16,
            }}
          >
            <Sparkles size={15} /> Set up with AI
          </button>

          <br />

          {/* Secondary CTA */}
          <button
            onClick={handleRollover}
            style={{
              display: "inline-flex", alignItems: "center", gap: 6,
              padding: "9px 18px", borderRadius: 10, fontSize: 13, fontWeight: 500, cursor: "pointer",
              background: "rgba(255,200,98,0.12)",
              color: "#ffc862", border: "1px solid rgba(255,200,98,0.25)",
            }}
          >
            Roll over from {prevMonth(period)}
          </button>
        </div>
      ) : (
        <>
          <div className="flex justify-between items-center">
            <p className="text-muted text-xs">{goals.length} budget{goals.length !== 1 ? "s" : ""} set</p>
            <button
              onClick={() => setShowWizard(true)}
              className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-xl border border-purple-400/30 hover:bg-purple-400/10 transition-colors"
              style={{ color: "var(--purple)" }}
            >
              <Sparkles size={11} /> Re-run AI
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {goals.map((g) => (
              <BudgetCard
                key={g.id}
                goal={g}
                onDelete={() => handleDelete(g.id)}
                onUpdate={(paise) => handleUpdate(g.id, paise)}
              />
            ))}
            <AddGoalRow
              period={period}
              categories={categories}
              onAdded={() => load(period)}
            />
          </div>
        </>
      )}

      {/* Add when goals exist */}
      {!showWizard && goals.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4" style={{ marginTop: 0 }}>
        </div>
      )}
    </div>
  );
}
