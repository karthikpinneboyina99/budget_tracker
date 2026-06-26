"use client";
import Link from "next/link";
import { Upload, TrendingUp, TrendingDown } from "lucide-react";
import { KpiCard } from "@/components/KpiCard";
import { PieChartCard } from "@/components/charts/PieChartCard";
import { AreaChartCard } from "@/components/charts/AreaChartCard";
import { BarChartCard } from "@/components/charts/BarChartCard";
import { LineChartCard } from "@/components/charts/LineChartCard";
import { formatPaise } from "@/lib/currency";
import type { DashboardSummary, DashboardTrends, CategoryTotal, PersonStat, PeopleStats } from "@/lib/types";

interface Props {
  summary: DashboardSummary | null;
  trends: DashboardTrends | null;
  people: PeopleStats | null;
}

// Break the "Other" DB bucket into named people slices
function buildEnrichedCategories(by_category: CategoryTotal[], people: PersonStat[]): CategoryTotal[] {
  const cats = by_category.filter((d) => d.total_paise < 0 && d.category_short_label !== "Other");

  const recurringPeople = people.filter((p) => p.is_recurring && !p.is_known_merchant);
  const personCats: CategoryTotal[] = recurringPeople.map((p) => ({
    category_id: null,
    category_slug: `person_${p.name.toLowerCase().replace(/\s+/g, "_")}`,
    category_short_label: p.name,
    category_name: p.name,
    category_type: "expense",
    total_paise: p.total_paise,
  }));

  const otherCat = by_category.find((d) => d.category_short_label === "Other");
  const peopleSpend = recurringPeople.reduce((s, p) => s + p.total_paise, 0);
  const trueOtherPaise = otherCat ? otherCat.total_paise - peopleSpend : 0;

  const result = [...cats, ...personCats];
  if (otherCat && trueOtherPaise < 0 && Math.abs(trueOtherPaise) > 10000) {
    result.push({ ...otherCat, total_paise: trueOtherPaise });
  }
  return result;
}

function EmptyState() {
  return (
    <div style={{
      display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
      minHeight: 420, textAlign: "center", gap: 20,
    }}>
      <div style={{
        width: 72, height: 72, borderRadius: 20,
        background: "linear-gradient(135deg, rgba(183,155,255,0.15), rgba(183,155,255,0.04))",
        border: "1px solid rgba(183,155,255,0.2)",
        display: "flex", alignItems: "center", justifyContent: "center",
      }}>
        <Upload size={28} style={{ color: "#b79bff" }} />
      </div>
      <div>
        <h2 style={{ fontSize: 20, fontWeight: 700, color: "var(--text-1)", marginBottom: 8, letterSpacing: "-0.02em" }}>
          No data yet
        </h2>
        <p style={{ fontSize: 14, color: "var(--text-3)", maxWidth: 320, lineHeight: 1.6 }}>
          Upload a bank statement or CSV to get your full financial picture.
        </p>
      </div>
      <Link href="/upload" style={{
        display: "inline-flex", alignItems: "center", gap: 8,
        padding: "10px 20px", borderRadius: 10, fontSize: 13, fontWeight: 600,
        background: "linear-gradient(135deg, #b79bff, #8b5cf6)",
        color: "#fff", textDecoration: "none",
        boxShadow: "0 4px 20px rgba(183,155,255,0.3)",
      }}>
        <Upload size={14} /> Upload your first file
      </Link>
    </div>
  );
}

// Pill showing month-over-month shift for net (from trends data)
function NetTrendPill({ trends }: { trends: DashboardTrends | null }) {
  if (!trends || trends.months.length < 2) return null;
  const [prev, curr] = trends.months.slice(-2);
  if (!prev || !curr || prev.expenses_paise === 0) return null;
  const prevExp = Math.abs(prev.expenses_paise);
  const currExp = Math.abs(curr.expenses_paise);
  const delta   = ((currExp - prevExp) / prevExp) * 100;
  const up      = delta > 0;
  return (
    <div style={{
      display: "inline-flex", alignItems: "center", gap: 4,
      fontSize: 11, fontWeight: 600, padding: "3px 9px", borderRadius: 20,
      background: up ? "rgba(255,92,110,0.1)" : "rgba(38,230,192,0.1)",
      color: up ? "#ff5c6e" : "#26e6c0",
      border: `1px solid ${up ? "rgba(255,92,110,0.2)" : "rgba(38,230,192,0.2)"}`,
    }}>
      {up ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
      {Math.abs(delta).toFixed(0)}% vs last month
    </div>
  );
}

export function DashboardClient({ summary, trends, people }: Props) {
  const hasData = summary && summary.transaction_count > 0;

  if (!hasData) {
    return (
      <div style={{ maxWidth: 960, margin: "0 auto", padding: "8px 0" }}>
        <PageHeader period={null} />
        <EmptyState />
      </div>
    );
  }

  const enriched = buildEnrichedCategories(summary.by_category, people?.people ?? []);
  const savingsPct = summary.savings_rate !== null
    ? `${(summary.savings_rate * 100).toFixed(1)}%`
    : "—";
  const netPositive = summary.net_paise >= 0;

  return (
    <div style={{ maxWidth: 960, margin: "0 auto", padding: "8px 0" }}>
      {/* ── Page header ── */}
      <PageHeader period={summary.period} trends={trends} />

      {/* ── KPI row ── */}
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(4, 1fr)",
        gap: 12,
        marginBottom: 20,
      }}>
        <KpiCard
          label="Income"
          value={formatPaise(summary.total_income_paise)}
          subtext={`${summary.transaction_count} transactions`}
          accent="#26e6c0"
        />
        <KpiCard
          label="Expenses"
          value={formatPaise(Math.abs(summary.total_expenses_paise))}
          subtext="total outflow"
          accent="#ff9a63"
        />
        <KpiCard
          label="Net Cash Flow"
          value={formatPaise(Math.abs(summary.net_paise))}
          subtext={netPositive ? "surplus ↑" : "deficit ↓"}
          accent={netPositive ? "#3ee08a" : "#ff5c6e"}
        />
        <KpiCard
          label="Savings Rate"
          value={savingsPct}
          subtext="of income saved"
          accent="#b79bff"
        />
      </div>

      {/* ── Main insight row: Spend breakdown + Monthly trend ── */}
      <div style={{ display: "grid", gridTemplateColumns: "3fr 2fr", gap: 16, marginBottom: 16 }}>
        <PieChartCard data={enriched} title="Spend by Category" />
        <AreaChartCard data={trends?.months ?? []} title="Monthly Spend Trend" />
      </div>

      {/* ── Charts row ── */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <BarChartCard data={trends?.months ?? []} title="Income vs Expenses" />
        <LineChartCard data={trends?.months ?? []} title="Savings Rate" />
      </div>
    </div>
  );
}

// ── Sub-components ───────────────────────────────────────────────────────────

function PageHeader({ period, trends }: { period: string | null; trends?: DashboardTrends | null }) {
  return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 28 }}>
      <div>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
          <p style={{ fontSize: 11, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.08em" }}>
            Personal Finance
          </p>
          {period && (
            <span style={{
              fontSize: 11, padding: "2px 8px", borderRadius: 6,
              background: "rgba(183,155,255,0.1)", color: "#b79bff",
              border: "1px solid rgba(183,155,255,0.2)", fontWeight: 500,
            }}>
              {period}
            </span>
          )}
        </div>
        <h1 style={{ fontSize: 26, fontWeight: 700, letterSpacing: "-0.025em", color: "var(--text-1)" }}>
          SpendLens
        </h1>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        {trends && <NetTrendPill trends={trends} />}
        <Link
          href="/upload"
          style={{
            display: "inline-flex", alignItems: "center", gap: 6,
            padding: "8px 14px", borderRadius: 9, fontSize: 12, fontWeight: 500,
            background: "rgba(255,255,255,0.04)",
            border: "1px solid rgba(255,255,255,0.08)",
            color: "var(--text-2)", textDecoration: "none",
            transition: "background 0.15s",
          }}
          onMouseEnter={(e) => (e.currentTarget.style.background = "rgba(255,255,255,0.07)")}
          onMouseLeave={(e) => (e.currentTarget.style.background = "rgba(255,255,255,0.04)")}
        >
          <Upload size={12} /> Upload
        </Link>
      </div>
    </div>
  );
}
