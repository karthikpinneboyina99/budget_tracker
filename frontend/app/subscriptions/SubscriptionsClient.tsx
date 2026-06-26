"use client";
import { useState, useEffect, useRef } from "react";
import {
  RefreshCw, ChevronDown, ChevronUp, Pencil, X, Check,
  AlertTriangle, Ban, EyeOff, Zap, TrendingUp,
} from "lucide-react";
import { api } from "@/lib/api";
import { GlassCard } from "@/components/GlassCard";
import { formatPaise } from "@/lib/currency";
import type { RecurringGroup } from "@/lib/types";

type OverlapCluster = {
  cluster: string;
  group_count: number;
  groups: { id: number; label: string; average_amount_paise: number; frequency: string }[];
  combined_monthly_paise: number;
};

type PriceHistory = {
  drift_pct: number;
  price_drift_detected: boolean;
  message: string;
};

// ── overlap banner ─────────────────────────────────────────────────────────────

function OverlapBanner({ clusters }: { clusters: OverlapCluster[] }) {
  if (!clusters.length) return null;
  return (
    <div className="glass p-4 rounded-2xl" style={{ border: "1px solid rgba(255,200,98,.3)", background: "rgba(255,200,98,.07)" }}>
      <div className="flex items-start gap-3">
        <AlertTriangle size={16} className="shrink-0 mt-0.5" style={{ color: "var(--amber)" }} />
        <div>
          <p className="text-sm font-semibold mb-1" style={{ color: "var(--amber)" }}>Subscription overlaps detected</p>
          {clusters.map((c) => (
            <p key={c.cluster} className="text-xs text-faint">
              {c.cluster}: {c.groups.map((g) => g.label).join(" + ")} · {formatPaise(c.combined_monthly_paise)}/mo combined
            </p>
          ))}
        </div>
      </div>
    </div>
  );
}

// ── helpers ───────────────────────────────────────────────────────────────────

const FREQ_META: Record<string, { label: string; color: string }> = {
  weekly:    { label: "Weekly",    color: "var(--teal)" },
  monthly:   { label: "Monthly",   color: "var(--purple)" },
  yearly:    { label: "Yearly",    color: "var(--amber)" },
  irregular: { label: "Irregular", color: "var(--coral)" },
};

const STATUS_META: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  active:           { label: "Active",           color: "var(--teal)",   icon: <Zap size={11} /> },
  cancel_candidate: { label: "Review",           color: "var(--amber)",  icon: <AlertTriangle size={11} /> },
  cancelled:        { label: "Cancelled",        color: "var(--red)",    icon: <Ban size={11} /> },
  ignored:          { label: "Ignored",          color: "rgba(255,255,255,0.3)", icon: <EyeOff size={11} /> },
};

function annualCost(group: RecurringGroup): number {
  const mult = group.frequency === "weekly" ? 52
    : group.frequency === "monthly" ? 12
    : group.frequency === "yearly" ? 1
    : 6;
  return group.average_amount * mult;
}

// ── subscription card ─────────────────────────────────────────────────────────

function GroupCard({ group, onUpdate, onDelete, priceHistory }: {
  group: RecurringGroup;
  onUpdate: (updated: RecurringGroup) => void;
  onDelete: () => void;
  priceHistory?: PriceHistory;
}) {
  const [expanded, setExpanded] = useState(false);
  const [editingLabel, setEditingLabel] = useState(false);
  const [labelVal, setLabelVal] = useState(group.label ?? "");

  const freq = FREQ_META[group.frequency] ?? FREQ_META.irregular;
  const statusMeta = STATUS_META[group.status] ?? STATUS_META.active;

  const handleLabelSave = async () => {
    const updated = await api.recurring.update(group.id, { label: labelVal.trim() || undefined });
    onUpdate(updated);
    setEditingLabel(false);
  };

  const handleStatus = async (status: string) => {
    const updated = await api.recurring.update(group.id, { status });
    onUpdate(updated);
  };

  const isIgnored = group.status === "ignored" || group.status === "cancelled";

  return (
    <div
      className="glass flex flex-col gap-0"
      style={{ borderRadius: 20, opacity: isIgnored ? 0.55 : 1, transition: "opacity .2s" }}
    >
      {/* Main row */}
      <div className="p-5 flex items-start gap-4">
        {/* Avatar */}
        <div
          className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0 text-lg font-bold select-none"
          style={{ background: `${freq.color}22`, color: freq.color, border: `1px solid ${freq.color}44` }}
        >
          {(group.label ?? group.merchant_normalized_name)[0]?.toUpperCase() ?? "?"}
        </div>

        {/* Name + meta */}
        <div className="flex-1 min-w-0">
          {editingLabel ? (
            <div className="flex items-center gap-2 mb-1">
              <input
                autoFocus
                value={labelVal}
                onChange={(e) => setLabelVal(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter") handleLabelSave(); if (e.key === "Escape") setEditingLabel(false); }}
                className="flex-1 bg-white/5 border border-white/20 rounded-lg px-2 py-0.5 text-sm focus:outline-none focus:border-purple-400/50"
              />
              <button onClick={handleLabelSave} className="text-green-400 hover:opacity-70"><Check size={14} /></button>
              <button onClick={() => setEditingLabel(false)} className="text-faint hover:opacity-70"><X size={14} /></button>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 mb-0.5">
              <p className="font-medium text-sm truncate">{group.label ?? group.merchant_normalized_name}</p>
              <button onClick={() => setEditingLabel(true)} className="text-faint hover:text-white transition-colors">
                <Pencil size={11} />
              </button>
            </div>
          )}
          {priceHistory?.price_drift_detected && (
            <div className="flex items-center gap-1 mb-1">
              <span
                className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full"
                style={{ background: "rgba(255,200,98,.2)", color: "var(--amber)", border: "1px solid rgba(255,200,98,.3)" }}
              >
                <TrendingUp size={10} /> +{priceHistory.drift_pct}% price increase
              </span>
            </div>
          )}
          <div className="flex items-center flex-wrap gap-2">
            {/* Frequency badge */}
            <span
              className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium"
              style={{ background: `${freq.color}22`, color: freq.color, border: `1px solid ${freq.color}44` }}
            >
              {freq.label}
            </span>
            {/* Status badge */}
            <span
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium"
              style={{ background: `${statusMeta.color}22`, color: statusMeta.color, border: `1px solid ${statusMeta.color}44` }}
            >
              {statusMeta.icon} {statusMeta.label}
            </span>
            <span className="text-faint text-xs">{group.transaction_count} payments</span>
          </div>
        </div>

        {/* Amounts */}
        <div className="text-right shrink-0">
          <p className="num font-semibold" style={{ color: freq.color }}>
            {formatPaise(group.average_amount)}<span className="text-faint text-xs">/{group.frequency === "yearly" ? "yr" : group.frequency === "weekly" ? "wk" : "mo"}</span>
          </p>
          <p className="text-faint text-xs num mt-0.5">
            {formatPaise(annualCost(group))}/yr est.
          </p>
        </div>

        {/* Expand toggle */}
        <button onClick={() => setExpanded((e) => !e)} className="text-faint hover:text-white transition-colors ml-1 mt-0.5">
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </button>
      </div>

      {/* Expanded section */}
      {expanded && (
        <div className="border-t border-white/10 px-5 pb-5 pt-4 space-y-4">
          {/* Date range */}
          <p className="text-faint text-xs">
            First seen <span className="text-muted">{group.first_seen_date}</span>
            {" · "}
            Last seen <span className="text-muted">{group.last_seen_date}</span>
          </p>

          {/* Recent transactions */}
          {group.recent_transactions.length > 0 && (
            <div className="space-y-1.5">
              <p className="label-caps text-xs">Recent payments</p>
              {group.recent_transactions.map((tx) => (
                <div key={tx.id} className="flex justify-between text-xs">
                  <span className="text-muted truncate max-w-[60%]">{tx.date} · {tx.description}</span>
                  <span className="num" style={{ color: "var(--coral)" }}>−{formatPaise(Math.abs(tx.amount))}</span>
                </div>
              ))}
            </div>
          )}

          {/* Action buttons */}
          <div className="flex flex-wrap gap-2 pt-1">
            {group.status !== "cancel_candidate" && (
              <button
                onClick={() => handleStatus("cancel_candidate")}
                className="text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 hover:opacity-80 transition-opacity"
                style={{ background: "rgba(255,200,98,.2)", color: "var(--amber)" }}
              >
                <AlertTriangle size={11} /> Flag for review
              </button>
            )}
            {group.status !== "cancelled" && (
              <button
                onClick={() => handleStatus("cancelled")}
                className="text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 hover:opacity-80 transition-opacity"
                style={{ background: "rgba(255,92,110,.2)", color: "var(--red)" }}
              >
                <Ban size={11} /> Mark cancelled
              </button>
            )}
            {group.status !== "ignored" && (
              <button
                onClick={() => handleStatus("ignored")}
                className="text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 hover:opacity-80 transition-opacity"
                style={{ background: "rgba(255,255,255,.08)", color: "rgba(255,255,255,.4)" }}
              >
                <EyeOff size={11} /> Ignore
              </button>
            )}
            {group.status !== "active" && (
              <button
                onClick={() => handleStatus("active")}
                className="text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 hover:opacity-80 transition-opacity"
                style={{ background: "rgba(38,230,192,.2)", color: "var(--teal)" }}
              >
                <Zap size={11} /> Mark active
              </button>
            )}
            <button
              onClick={onDelete}
              className="text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 hover:opacity-80 transition-opacity ml-auto"
              style={{ background: "rgba(255,255,255,.05)", color: "var(--red)" }}
            >
              <X size={11} /> Remove group
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── main component ────────────────────────────────────────────────────────────

export function SubscriptionsClient() {
  const [groups, setGroups] = useState<RecurringGroup[]>([]);
  const [overlaps, setOverlaps] = useState<OverlapCluster[]>([]);
  const [priceHistories, setPriceHistories] = useState<Record<number, PriceHistory>>({});
  const [loading, setLoading] = useState(true);
  const [detecting, setDetecting] = useState(false);
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = async () => {
    try {
      const [res, ov] = await Promise.all([
        api.recurring.list(),
        api.recurring_ext.overlaps().catch(() => []),
      ]);
      setGroups(res);
      setOverlaps(ov as OverlapCluster[]);
      // Fetch price history for active groups
      const activeGroups = res.filter((g) => g.status === "active");
      const histories = await Promise.all(
        activeGroups.map((g) =>
          api.recurring_ext.priceHistory(g.id).catch(() => null)
        )
      );
      const map: Record<number, PriceHistory> = {};
      activeGroups.forEach((g, i) => {
        if (histories[i]) map[g.id] = histories[i] as PriceHistory;
      });
      setPriceHistories(map);
    } catch { /* ignore */ } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleDetect = async () => {
    setDetecting(true);
    try {
      await api.recurring.detect(false);
      // Poll until backend finishes (background task)
      await new Promise((resolve) => setTimeout(resolve, 1500));
      await load();
    } catch { /* ignore */ } finally {
      setDetecting(false);
    }
  };

  const handleUpdate = (updated: RecurringGroup) => {
    setGroups((gs) => gs.map((g) => (g.id === updated.id ? updated : g)));
  };

  const handleDelete = async (id: number) => {
    await api.recurring.delete(id);
    setGroups((gs) => gs.filter((g) => g.id !== id));
  };

  const filtered = filterStatus === "all"
    ? groups
    : groups.filter((g) => g.status === filterStatus);

  // Summary stats
  const active = groups.filter((g) => g.status === "active");
  const totalMonthly = active
    .filter((g) => g.frequency === "monthly")
    .reduce((s, g) => s + g.average_amount, 0);
  const totalAnnual = active.reduce((s, g) => s + annualCost(g), 0);
  const flagged = groups.filter((g) => g.status === "cancel_candidate").length;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-end justify-between flex-wrap gap-3">
        <div>
          <p className="label-caps mb-1">Detected recurring charges</p>
          <h1 className="num text-3xl font-bold brand-gradient">Subscriptions</h1>
        </div>
        <button
          onClick={handleDetect}
          disabled={detecting}
          className="btn-tactile flex items-center gap-2 text-sm disabled:opacity-50"
          style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
        >
          <RefreshCw size={13} className={detecting ? "animate-spin" : ""} />
          {detecting ? "Detecting…" : "Re-detect"}
        </button>
      </div>

      {/* Overlap banner */}
      {overlaps.length > 0 && <OverlapBanner clusters={overlaps} />}

      {/* Summary strip */}
      {groups.length > 0 && (
        <div className="grid grid-cols-3 gap-3">
          <div className="glass p-4" style={{ borderRadius: 16 }}>
            <p className="label-caps mb-1">Monthly subscriptions</p>
            <p className="num text-lg font-semibold" style={{ color: "var(--purple)" }}>
              {formatPaise(totalMonthly)}
            </p>
          </div>
          <div className="glass p-4" style={{ borderRadius: 16 }}>
            <p className="label-caps mb-1">Annual commitment</p>
            <p className="num text-lg font-semibold" style={{ color: "var(--coral)" }}>
              {formatPaise(totalAnnual)}
            </p>
          </div>
          <div className="glass p-4" style={{ borderRadius: 16 }}>
            <p className="label-caps mb-1">Flagged for review</p>
            <p className="num text-lg font-semibold" style={{ color: flagged > 0 ? "var(--amber)" : "var(--teal)" }}>
              {flagged}
            </p>
          </div>
        </div>
      )}

      {/* Filter tabs */}
      {groups.length > 0 && (
        <div className="flex gap-2 flex-wrap">
          {["all", "active", "cancel_candidate", "cancelled", "ignored"].map((s) => (
            <button
              key={s}
              onClick={() => setFilterStatus(s)}
              className="text-xs px-3 py-1.5 rounded-xl transition-colors"
              style={{
                background: filterStatus === s ? "rgba(183,155,255,.25)" : "rgba(255,255,255,.06)",
                color: filterStatus === s ? "var(--purple)" : "var(--text-2)",
                border: filterStatus === s ? "1px solid rgba(183,155,255,.4)" : "1px solid transparent",
              }}
            >
              {s === "all" ? `All (${groups.length})` : s === "cancel_candidate" ? "Review" : s.charAt(0).toUpperCase() + s.slice(1)}
            </button>
          ))}
        </div>
      )}

      {/* Content */}
      {loading ? (
        <GlassCard className="p-10 text-center">
          <div className="mx-auto w-8 h-8 border-2 border-purple-400/30 border-t-purple-400 rounded-full animate-spin" />
        </GlassCard>
      ) : groups.length === 0 ? (
        <GlassCard className="p-10 text-center">
          <p className="text-muted text-sm mb-6">
            No recurring patterns detected yet. Upload bank statements first, then run detection.
          </p>
          <button
            onClick={handleDetect}
            disabled={detecting}
            className="btn-tactile flex items-center gap-2 mx-auto"
            style={{ background: "linear-gradient(135deg, rgba(183,155,255,.4), rgba(38,230,192,.3))" }}
          >
            <RefreshCw size={13} className={detecting ? "animate-spin" : ""} />
            {detecting ? "Detecting…" : "Detect recurring charges"}
          </button>
        </GlassCard>
      ) : filtered.length === 0 ? (
        <GlassCard className="p-8 text-center">
          <p className="text-muted text-sm">No groups with status "{filterStatus}".</p>
        </GlassCard>
      ) : (
        <div className="space-y-3">
          {filtered.map((g) => (
            <GroupCard
              key={g.id}
              group={g}
              onUpdate={handleUpdate}
              onDelete={() => handleDelete(g.id)}
              priceHistory={priceHistories[g.id]}
            />
          ))}
        </div>
      )}
    </div>
  );
}
