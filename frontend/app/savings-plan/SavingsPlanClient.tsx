"use client";
import { useState, useEffect } from "react";
import { Sparkles, TrendingDown, RefreshCw, CheckCircle, AlertTriangle } from "lucide-react";
import { api } from "@/lib/api";
import { GlassCard } from "@/components/GlassCard";
import { formatPaise } from "@/lib/currency";
import type { SavingsPlan, RecommendationItem, BudgetRecapItem } from "@/lib/types";

// ── helpers ───────────────────────────────────────────────────────────────────

function formatDate(isoDate: string) {
  return new Date(isoDate).toLocaleDateString("en-IN", {
    year: "numeric", month: "short", day: "numeric",
  });
}

// ── recommendation card ───────────────────────────────────────────────────────

function RecommendationCard({ rec, rank }: { rec: RecommendationItem; rank: number }) {
  return (
    <div className="glass p-5 rounded-2xl flex gap-4">
      <div
        className="w-8 h-8 rounded-full shrink-0 flex items-center justify-center text-sm font-bold num"
        style={{ background: "rgba(183,155,255,.2)", color: "var(--purple)" }}
      >
        {rank}
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-start justify-between gap-2 flex-wrap mb-1">
          <p className="font-medium text-sm">{rec.action}</p>
          <span className="num font-semibold text-sm shrink-0" style={{ color: "var(--teal)" }}>
            +{formatPaise(rec.estimated_monthly_savings_paise)}/mo
          </span>
        </div>
        <p className="label-caps text-xs mb-1">{rec.category}</p>
        <p className="text-faint text-xs leading-relaxed">{rec.rationale}</p>
      </div>
    </div>
  );
}

// ── budget recap table ────────────────────────────────────────────────────────

function BudgetRecapTable({ items }: { items: BudgetRecapItem[] }) {
  if (!items.length) return null;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-white/10">
            <th className="text-left label-caps py-2 pr-4">Category</th>
            <th className="text-right label-caps py-2 px-2">Budget</th>
            <th className="text-right label-caps py-2 px-2">Actual</th>
            <th className="text-right label-caps py-2 px-2">Variance</th>
            <th className="text-left label-caps py-2 pl-4 hidden md:table-cell">Note</th>
          </tr>
        </thead>
        <tbody>
          {items.map((row) => {
            const over = row.variance_paise < 0;
            return (
              <tr key={row.category} className="border-b border-white/5 hover:bg-white/3 transition-colors">
                <td className="py-2.5 pr-4 text-muted">{row.category}</td>
                <td className="py-2.5 px-2 text-right num">{formatPaise(row.budgeted_paise)}</td>
                <td className="py-2.5 px-2 text-right num">{formatPaise(row.actual_paise)}</td>
                <td className="py-2.5 px-2 text-right num font-medium" style={{ color: over ? "var(--coral)" : "var(--teal)" }}>
                  {over ? "−" : "+"}{formatPaise(Math.abs(row.variance_paise))}
                </td>
                <td className="py-2.5 pl-4 text-faint text-xs hidden md:table-cell">{row.note}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ── budget line comparison ────────────────────────────────────────────────────

function BudgetLineTable({ items }: { items: SavingsPlan["suggested_monthly_budget"] }) {
  if (!items.length) return null;
  return (
    <div className="space-y-3">
      {items.map((row) => {
        const cut = row.current_spend_paise - row.suggested_budget_paise;
        const pct = row.current_spend_paise > 0 ? (cut / row.current_spend_paise) * 100 : 0;
        return (
          <div key={row.category}>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-muted">{row.category}</span>
              <span className="num" style={{ color: cut > 0 ? "var(--teal)" : "var(--text-2)" }}>
                {cut > 0 ? `−${pct.toFixed(0)}% · save ${formatPaise(cut)}/mo` : "No change suggested"}
              </span>
            </div>
            <div className="h-2 rounded-full overflow-hidden" style={{ background: "rgba(255,255,255,0.08)" }}>
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.min(100, (row.suggested_budget_paise / row.current_spend_paise) * 100)}%`,
                  background: "linear-gradient(90deg, #26e6c0, #b79bff)",
                }}
              />
            </div>
            <div className="flex justify-between text-xs mt-0.5">
              <span className="text-faint num">Current: {formatPaise(row.current_spend_paise)}</span>
              <span className="text-faint num">Target: {formatPaise(row.suggested_budget_paise)}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ── main component ─────────────────────────────────────────────────────────────

export function SavingsPlanClient() {
  const [plan, setPlan] = useState<SavingsPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await api.savingsPlan.latest();
      setPlan(res);
    } catch { /* ignore */ } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      const res = await api.savingsPlan.generate();
      setPlan(res.plan);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Plan generation failed";
      if (msg.includes("502") || msg.includes("rate")) {
        setError("OpenRouter rate limit reached (50 calls/day). Try again tomorrow.");
      } else {
        setError("Plan generation failed. Check that OPENROUTER_API_KEY is set.");
      }
    } finally {
      setGenerating(false);
    }
  };

  const totalSavingsFromRecs = plan
    ? plan.recommendations.reduce((s, r) => s + r.estimated_monthly_savings_paise, 0)
    : 0;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-end justify-between flex-wrap gap-3">
        <div>
          <p className="label-caps mb-1">AI-generated analysis</p>
          <h1 className="num text-3xl font-bold brand-gradient">Savings Plan</h1>
          {plan && (
            <p className="text-faint text-xs mt-1">
              Generated {formatDate(plan.generated_at)} · covers {plan.period_start} → {plan.period_end}
            </p>
          )}
        </div>
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="btn-tactile flex items-center gap-2 text-sm disabled:opacity-50"
          style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
        >
          {generating ? (
            <RefreshCw size={13} className="animate-spin" />
          ) : (
            <Sparkles size={13} />
          )}
          {generating ? "Generating…" : plan ? "Regenerate plan" : "Generate plan"}
        </button>
      </div>

      {/* Rate limit warning */}
      <div className="glass p-3 rounded-xl flex items-start gap-2 text-xs" style={{ border: "1px solid rgba(255,200,98,.2)" }}>
        <AlertTriangle size={12} className="shrink-0 mt-0.5" style={{ color: "var(--amber)" }} />
        <span className="text-faint">
          Each generation uses 1 of your 50 daily OpenRouter LLM calls. Results are cached — only regenerate when you have significant new data.
        </span>
      </div>

      {error && (
        <GlassCard className="p-4">
          <p className="text-sm" style={{ color: "var(--coral)" }}>{error}</p>
        </GlassCard>
      )}

      {loading ? (
        <GlassCard className="p-10 text-center">
          <div className="mx-auto w-8 h-8 border-2 border-purple-400/30 border-t-purple-400 rounded-full animate-spin" />
        </GlassCard>
      ) : !plan ? (
        <GlassCard className="p-10 text-center">
          <Sparkles size={32} className="mx-auto mb-4 opacity-30" />
          <p className="text-muted text-sm mb-6">
            No plan yet. Upload your bank statements and transactions first, then generate your personalized savings plan.
          </p>
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="btn-tactile mx-auto flex items-center gap-2 disabled:opacity-50"
            style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
          >
            <Sparkles size={13} />
            {generating ? "Generating…" : "Generate my savings plan"}
          </button>
        </GlassCard>
      ) : (
        <>
          {/* Hero KPIs */}
          <div className="grid grid-cols-3 gap-3">
            <div className="glass p-4 rounded-2xl text-center">
              <p className="label-caps mb-1">Projected savings</p>
              <p className="num text-xl font-bold" style={{ color: "var(--teal)" }}>
                {formatPaise(plan.projected_total_monthly_savings)}
              </p>
              <p className="text-faint text-xs mt-0.5">per month</p>
            </div>
            <div className="glass p-4 rounded-2xl text-center">
              <p className="label-caps mb-1">Total expenses</p>
              <p className="num text-xl font-bold" style={{ color: "var(--coral)" }}>
                {formatPaise(plan.total_expenses)}
              </p>
              <p className="text-faint text-xs mt-0.5">3-month period</p>
            </div>
            <div className="glass p-4 rounded-2xl text-center">
              <p className="label-caps mb-1">Recommendations</p>
              <p className="num text-xl font-bold" style={{ color: "var(--purple)" }}>
                {plan.recommendations.length}
              </p>
              <p className="text-faint text-xs mt-0.5">action items</p>
            </div>
          </div>

          {/* Summary narrative */}
          <GlassCard className="p-6">
            <div className="flex items-center gap-2 mb-3">
              <TrendingDown size={16} style={{ color: "var(--teal)" }} />
              <p className="label-caps">AI Summary</p>
            </div>
            <p className="text-sm leading-relaxed" style={{ color: "var(--text-1)" }}>
              {plan.summary_text}
            </p>
          </GlassCard>

          {/* Recommendations */}
          {plan.recommendations.length > 0 && (
            <GlassCard className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <CheckCircle size={16} style={{ color: "var(--purple)" }} />
                  <p className="label-caps">Action Plan</p>
                </div>
                <span className="num text-xs font-medium" style={{ color: "var(--teal)" }}>
                  {formatPaise(totalSavingsFromRecs)}/mo potential
                </span>
              </div>
              <div className="space-y-3">
                {plan.recommendations.map((rec, i) => (
                  <RecommendationCard key={i} rec={rec} rank={i + 1} />
                ))}
              </div>
            </GlassCard>
          )}

          {/* Suggested monthly budget */}
          {plan.suggested_monthly_budget.length > 0 && (
            <GlassCard className="p-6">
              <p className="label-caps mb-4">Suggested Monthly Budgets</p>
              <BudgetLineTable items={plan.suggested_monthly_budget} />
            </GlassCard>
          )}

          {/* Budget recap */}
          {plan.budget_recap.length > 0 && (
            <GlassCard className="p-6">
              <p className="label-caps mb-4">Budget Recap</p>
              <BudgetRecapTable items={plan.budget_recap} />
            </GlassCard>
          )}
        </>
      )}
    </div>
  );
}
