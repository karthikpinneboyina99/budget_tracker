"use client";
import { useState, useEffect } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
  LineChart, Line, Legend, Cell,
} from "recharts";
import { TrendingUp, TrendingDown, Utensils, Calendar, Heart, Zap, Clock, AlertTriangle } from "lucide-react";
import { api } from "@/lib/api";
import { formatPaise } from "@/lib/currency";
import type {
  RestaurantsResponse, LifestyleCreepResponse, SeasonalSpikesResponse,
  TimingResponse, NoSpendStreakResponse, RoundupSavingsResponse,
  MoodSpendResponse, CostPerMealResponse, HistogramResponse, PersonStat,
} from "@/lib/types";

type CashflowForecast = {
  has_balance_data: boolean;
  starting_balance_paise?: number;
  avg_daily_net_paise?: number;
  projection: { date: string; projected_balance_paise: number }[];
  tight_date?: string | null;
  critical_date?: string | null;
  safety_buffer_paise?: number;
  message?: string;
};

// ── shared tooltip ─────────────────────────────────────────────────────────────

function GlassTooltip({ active, payload, label, unit = "paise" }: {
  active?: boolean;
  payload?: Array<{ name: string; value: number; color: string }>;
  label?: string;
  unit?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: "#1E1E2E", border: "1px solid #333", borderRadius: 8, padding: "8px 12px", fontSize: 12, color: "#fff", boxShadow: "0 4px 16px rgba(0,0,0,0.5)" }}>
      {label && <p style={{ fontWeight: 600, marginBottom: 4, color: "#e4e4f0" }}>{label}</p>}
      {payload.map((p) => (
        <p key={p.name} style={{ color: p.color ?? "#a1a1aa" }}>
          {p.name}: {unit === "paise" ? formatPaise(Math.abs(p.value)) : p.value}
        </p>
      ))}
    </div>
  );
}

// ── insight card wrapper ────────────────────────────────────────────────────────

function InsightCard({ children, accent = "var(--accent)" }: { children: React.ReactNode; accent?: string }) {
  return (
    <div style={{
      background: "#111827",
      border: "1px solid #1F2937",
      borderLeft: `4px solid ${accent}`,
      borderRadius: 12,
      padding: 24,
    }}>
      {children}
    </div>
  );
}

// ── section header ─────────────────────────────────────────────────────────────

function SectionHeader({ icon: Icon, title, subtitle, iconColor = "var(--purple)" }: {
  icon: React.ComponentType<{ size?: number; className?: string }>;
  title: string;
  subtitle?: string;
  iconColor?: string;
}) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 16 }}>
      <div style={{
        width: 36, height: 36, borderRadius: 10,
        background: "rgba(255,255,255,0.04)", border: "1px solid #1F2937",
        display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
        color: iconColor,
      }}>
        <Icon size={16} />
      </div>
      <div>
        <h2 style={{ fontSize: 15, fontWeight: 600, lineHeight: 1.3 }}>{title}</h2>
        {subtitle && <p style={{ fontSize: 12, color: "var(--text-3)", marginTop: 1 }}>{subtitle}</p>}
      </div>
    </div>
  );
}

// ── restaurants section ────────────────────────────────────────────────────────

const REST_PALETTE = [
  "#ff9a63", // coral
  "#b79bff", // purple
  "#26e6c0", // teal
  "#ffc862", // amber
  "#ff5c6e", // red
  "#62b2ff", // blue
  "#3ee08a", // green
];

function RestaurantsSection({ data }: { data: RestaurantsResponse }) {
  const bySpend = [...data.restaurants]
    .sort((a, b) => b.total_spend_paise - a.total_spend_paise)
    .slice(0, 8);

  if (data.total_orders === 0) {
    return (
      <div>
        <SectionHeader icon={Utensils} title="Restaurant & Food Analytics" subtitle="Food delivery spending breakdown" iconColor="#ff9a63" />
        <div style={{ textAlign: "center", padding: "24px 0" }}>
          <p style={{ fontSize: 13, color: "var(--text-3)" }}>
            No food delivery data yet. Transactions categorized as food delivery will appear here automatically.
          </p>
        </div>
      </div>
    );
  }

  const maxSpend = Math.max(...bySpend.map((r) => r.total_spend_paise), 1);
  const avgPerOrder = Math.round(data.total_spend_paise / data.total_orders);

  // Build monthly trend data across all platforms
  const monthSet = new Set<string>();
  data.restaurants.forEach((r) => r.monthly_spend.forEach((m) => monthSet.add(m.period)));
  const months = [...monthSet].sort();
  const trendData = months.map((period) => {
    const point: Record<string, number | string> = { period };
    data.restaurants.forEach((r) => {
      const m = r.monthly_spend.find((x) => x.period === period);
      point[r.name] = m ? m.spend_paise : 0;
    });
    return point;
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <SectionHeader
        icon={Utensils}
        title="Restaurant & Food Analytics"
        subtitle={`${data.total_orders} orders · ${formatPaise(data.total_spend_paise)} total · avg ${formatPaise(avgPerOrder)}/order`}
        iconColor="#ff9a63"
      />

      {/* KPI strip */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
        {[
          { label: "Total Spend",    value: formatPaise(data.total_spend_paise),  color: "#ff9a63" },
          { label: "Total Orders",   value: String(data.total_orders),             color: "#b79bff" },
          { label: "Avg per Order",  value: formatPaise(avgPerOrder),              color: "#26e6c0" },
        ].map(({ label, value, color }) => (
          <div key={label} style={{
            background: "rgba(255,255,255,0.02)", border: "1px solid #1F2937",
            borderTop: `2px solid ${color}`, borderRadius: 8, padding: "14px 16px",
          }}>
            <p style={{ fontSize: 11, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: 6 }}>{label}</p>
            <p style={{ fontSize: 20, fontWeight: 700, color }}>{value}</p>
          </div>
        ))}
      </div>

      {/* Ranked leaderboard — each entry a unique color */}
      <div>
        <p style={{ fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-3)", marginBottom: 14 }}>
          Ranked by spend
        </p>
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {bySpend.map((r, i) => {
            const color = REST_PALETTE[i % REST_PALETTE.length];
            const spendPct = (r.total_spend_paise / maxSpend) * 100;
            const shortName = r.name.length > 26 ? r.name.slice(0, 24) + "…" : r.name;
            return (
              <div key={r.name}>
                {/* Row header */}
                <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 7 }}>
                  {/* Rank badge */}
                  <div style={{
                    width: 22, height: 22, borderRadius: 6, flexShrink: 0,
                    background: color + "22", border: `1px solid ${color}55`,
                    display: "flex", alignItems: "center", justifyContent: "center",
                    fontSize: 11, fontWeight: 700, color,
                  }}>
                    {i + 1}
                  </div>

                  {/* Name */}
                  <span style={{ fontSize: 13, fontWeight: 600, flex: 1, color: "var(--text-1)" }}>{shortName}</span>

                  {/* Order count pill */}
                  <span style={{
                    fontSize: 11, padding: "2px 8px", borderRadius: 10, flexShrink: 0,
                    background: color + "18", color, border: `1px solid ${color}33`,
                  }}>
                    {r.order_count} {r.order_count === 1 ? "order" : "orders"}
                  </span>

                  {/* Spend amount */}
                  <span style={{ fontSize: 13, fontWeight: 700, color, width: 72, textAlign: "right", flexShrink: 0 }}>
                    {formatPaise(r.total_spend_paise)}
                  </span>
                </div>

                {/* Spend bar */}
                <div style={{ marginLeft: 32, display: "flex", alignItems: "center", gap: 10 }}>
                  <div style={{ flex: 1, height: 6, borderRadius: 3, background: "#1F2937", overflow: "hidden" }}>
                    <div style={{
                      width: `${spendPct}%`, height: "100%", borderRadius: 3,
                      background: `linear-gradient(90deg, ${color}cc, ${color})`,
                      transition: "width 0.5s ease",
                    }} />
                  </div>
                  <span style={{ fontSize: 11, color: "var(--text-3)", flexShrink: 0, width: 80, textAlign: "right" }}>
                    avg {formatPaise(r.average_order_paise)}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Monthly trend — only if we have 2+ months */}
      {months.length >= 2 && (
        <div>
          <p style={{ fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-3)", marginBottom: 12 }}>
            Monthly spend trend
          </p>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={trendData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" vertical={false} />
              <XAxis dataKey="period" tick={{ fill: "var(--text-2)", fontSize: 10 }} axisLine={false} tickLine={false} />
              <YAxis
                tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(1)}k`}
                tick={{ fill: "var(--text-2)", fontSize: 10 }}
                axisLine={false} tickLine={false} width={44}
              />
              <Tooltip
                content={({ active, payload, label }) => {
                  if (!active || !payload?.length) return null;
                  return (
                    <div style={{ background: "#1E1E2E", border: "1px solid #333", borderRadius: 8, padding: "8px 12px", fontSize: 12 }}>
                      <p style={{ fontWeight: 600, marginBottom: 6, color: "#e4e4f0" }}>{label}</p>
                      {payload.map((p, idx) => (
                        <p key={p.name} style={{ color: REST_PALETTE[idx % REST_PALETTE.length] }}>
                          {p.name}: {formatPaise(Number(p.value))}
                        </p>
                      ))}
                    </div>
                  );
                }}
              />
              <Legend iconSize={8} iconType="circle" wrapperStyle={{ fontSize: 11, paddingTop: 8 }} />
              {bySpend.slice(0, 4).map((r, i) => (
                <Bar
                  key={r.name}
                  dataKey={r.name}
                  stackId="a"
                  fill={REST_PALETTE[i % REST_PALETTE.length]}
                  radius={i === Math.min(bySpend.length - 1, 3) ? [3, 3, 0, 0] : [0, 0, 0, 0]}
                  maxBarSize={40}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

// ── lifestyle creep ─────────────────────────────────────────────────────────────

function LifestyleCreepSection({ data }: { data: LifestyleCreepResponse }) {
  const chartData = data.months.map((m) => ({
    period: m.period,
    Income: m.income_paise,
    Expenses: m.expenses_paise,
  }));

  return (
    <div>
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 16 }}>
        <div>
          <SectionHeader icon={TrendingUp} title="Lifestyle Creep Detector" subtitle={data.message} iconColor="#26e6c0" />
        </div>
        {data.creep_detected ? (
          <span
            className="inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-medium"
            style={{ background: "rgba(255,200,98,.2)", color: "var(--amber)", border: "1px solid rgba(255,200,98,.3)" }}
          >
            <TrendingUp size={11} /> Creep detected
          </span>
        ) : (
          <span
            className="inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-medium"
            style={{ background: "rgba(38,230,192,.15)", color: "var(--teal)", border: "1px solid rgba(38,230,192,.25)" }}
          >
            <TrendingDown size={11} /> Healthy
          </span>
        )}
      </div>
      {chartData.length < 2 ? (
        <p className="text-muted text-sm text-center py-8">Need at least 2 months of data.</p>
      ) : (
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
            <XAxis dataKey="period" tick={{ fill: "var(--text-2)", fontSize: 10 }} axisLine={false} tickLine={false} />
            <YAxis
              tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(0)}k`}
              tick={{ fill: "var(--text-2)", fontSize: 10 }}
              axisLine={false} tickLine={false} width={48}
            />
            <Tooltip content={<GlassTooltip />} />
            <Legend iconSize={8} wrapperStyle={{ fontSize: 11, color: "var(--text-1)" }} />
            <Line dataKey="Income" stroke="#26e6c0" strokeWidth={2} dot={false} />
            <Line dataKey="Expenses" stroke="#ff9a63" strokeWidth={2} dot={false} strokeDasharray={data.creep_detected ? "4 2" : undefined} />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

// ── timing heatmap ─────────────────────────────────────────────────────────────

function TimingSection({ data }: { data: TimingResponse }) {
  const maxDaySpend = Math.max(...data.by_day_of_week.map((d) => d.total_paise), 1);
  return (
    <div>
      <SectionHeader icon={Clock} title="Spend Timing" subtitle="When do you spend the most?" iconColor="#26e6c0" />
      <p className="label-caps mb-3">By day of week</p>
      <ResponsiveContainer width="100%" height={140}>
        <BarChart data={data.by_day_of_week} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
          <XAxis dataKey="day" tick={{ fill: "var(--text-2)", fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis
            tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(0)}k`}
            tick={{ fill: "var(--text-2)", fontSize: 10 }}
            axisLine={false} tickLine={false} width={44}
          />
          <Tooltip
            content={<GlassTooltip />}
            formatter={(v: number) => [formatPaise(v), "Spend"]}
          />
          <Bar dataKey="total_paise" name="Spend" radius={[3, 3, 0, 0]}>
            {data.by_day_of_week.map((d, i) => {
              const intensity = d.total_paise / maxDaySpend;
              const r = Math.round(196 + (109 - 196) * intensity);
              const g = Math.round(181 + (40 - 181) * intensity);
              const b = Math.round(253 + (217 - 253) * intensity);
              return <Cell key={i} fill={`rgb(${r},${g},${b})`} />;
            })}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      {!data.has_hour_data && (
        <p className="text-faint text-xs mt-3 text-center">
          Upload Swiggy/Zomato order screenshots to unlock hour-of-day breakdown (need ≥15 timed transactions).
        </p>
      )}
      {data.has_hour_data && (
        <>
          <p className="label-caps mt-5 mb-3">By hour of day</p>
          <ResponsiveContainer width="100%" height={120}>
            <BarChart data={data.by_hour} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
              <XAxis
                dataKey="hour"
                tickFormatter={(h: number) => `${h}h`}
                tick={{ fill: "var(--text-2)", fontSize: 9 }}
                axisLine={false} tickLine={false}
              />
              <YAxis hide />
              <Tooltip
                content={<GlassTooltip />}
                formatter={(v: number) => [formatPaise(v), "Spend"]}
              />
              <Bar dataKey="total_paise" name="Spend" fill="#26e6c0" radius={[2, 2, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </>
      )}
    </div>
  );
}

// ── seasonal spikes ────────────────────────────────────────────────────────────

function SeasonalSpikesSection({ data }: { data: SeasonalSpikesResponse }) {
  if (data.spikes.length === 0) {
    return (
      <div>
        <SectionHeader icon={Calendar} title="Seasonal Spikes" subtitle="Festival & seasonal spending patterns" iconColor="#ffc862" />
        <p style={{ fontSize: 13, color: "var(--text-3)", textAlign: "center", padding: "16px 0" }}>
          {data.message ?? "No seasonal spikes detected yet — need 3+ months of data."}
        </p>
      </div>
    );
  }

  return (
    <div>
      <SectionHeader icon={Calendar} title="Seasonal Spikes" subtitle="Months you spent significantly more than usual" iconColor="#ffc862" />
      <div className="space-y-3">
        {data.spikes.map((spike) => (
          <div key={spike.period} className="flex items-center justify-between gap-3">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-0.5">
                <span className="text-sm font-medium truncate">{spike.label}</span>
                <span
                  className="shrink-0 text-xs px-2 py-0.5 rounded-full"
                  style={{ background: "rgba(255,200,98,.2)", color: "var(--amber)" }}
                >
                  +{spike.spike_pct}%
                </span>
              </div>
              <p className="text-faint text-xs">{spike.period}</p>
            </div>
            <div className="text-right shrink-0">
              <p className="num text-sm font-semibold" style={{ color: "var(--amber)" }}>
                {formatPaise(spike.expenses_paise)}
              </p>
              <p className="text-faint text-xs">avg {formatPaise(spike.avg_baseline_paise)}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── no-spend streak ─────────────────────────────────────────────────────────────

function NoSpendStreakSection({ data }: { data: NoSpendStreakResponse }) {
  return (
    <div>
      <SectionHeader icon={Zap} title="No-Spend Streak" subtitle="Consecutive days without discretionary spend" iconColor="#b79bff" />
      <div className="grid grid-cols-2 gap-4 mb-5">
        <div className="glass p-4 rounded-2xl text-center">
          <p className="label-caps mb-1">Current streak</p>
          <p className="num text-3xl font-bold" style={{ color: "var(--teal)" }}>
            {data.current_streak}
          </p>
          <p className="text-faint text-xs mt-0.5">days</p>
        </div>
        <div className="glass p-4 rounded-2xl text-center">
          <p className="label-caps mb-1">Longest ever</p>
          <p className="num text-3xl font-bold" style={{ color: "var(--purple)" }}>
            {data.longest_streak}
          </p>
          <p className="text-faint text-xs mt-0.5">days</p>
        </div>
      </div>
      {/* Mini calendar strip — last 30 days */}
      {data.calendar.length > 0 && (
        <>
          <p className="label-caps mb-2">Last 30 days</p>
          <div className="flex flex-wrap gap-1">
            {data.calendar.slice(-30).map((day) => (
              <div
                key={day.date}
                title={day.date}
                className="w-5 h-5 rounded-sm"
                style={{
                  background: day.no_spend
                    ? "rgba(38,230,192,.5)"
                    : "rgba(255,154,99,.35)",
                }}
              />
            ))}
          </div>
          <div className="flex gap-4 mt-2">
            <span className="flex items-center gap-1.5 text-xs text-faint">
              <span className="w-3 h-3 rounded-sm inline-block" style={{ background: "rgba(38,230,192,.5)" }} /> No spend
            </span>
            <span className="flex items-center gap-1.5 text-xs text-faint">
              <span className="w-3 h-3 rounded-sm inline-block" style={{ background: "rgba(255,154,99,.35)" }} /> Spent
            </span>
          </div>
        </>
      )}
    </div>
  );
}

// ── mood spend ─────────────────────────────────────────────────────────────────

const MOOD_COLORS: Record<string, string> = {
  happy: "#26e6c0",
  necessary: "#b79bff",
  bored: "#ffc862",
  stressed: "#ff9a63",
  regret: "#ff5c6e",
};

const MOOD_EMOJI: Record<string, string> = {
  happy: "😊", necessary: "✅", bored: "😐", stressed: "😰", regret: "😬",
};

function MoodSpendSection({ data }: { data: MoodSpendResponse }) {
  const tagged = data.by_mood.filter((m) => m.count > 0);
  const chartData = data.by_mood.map((m) => ({
    mood: MOOD_EMOJI[m.mood] + " " + m.mood,
    Total: m.total_paise,
    Count: m.count,
  }));

  return (
    <div>
      <SectionHeader icon={Heart} title="Mood vs Spend" subtitle="How do you feel about your purchases?" iconColor="#ff5c6e" />
      {tagged.length === 0 ? (
        <p style={{ fontSize: 13, color: "var(--text-3)", textAlign: "center", padding: "16px 0" }}>
          No mood-tagged transactions yet. Tag purchases on the Transactions page.
        </p>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={chartData} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
              <XAxis dataKey="mood" tick={{ fill: "var(--text-1)", fontSize: 11 }} axisLine={false} tickLine={false} />
              <YAxis
                tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(0)}k`}
                tick={{ fill: "var(--text-2)", fontSize: 10 }}
                axisLine={false} tickLine={false} width={44}
              />
              <Tooltip content={<GlassTooltip />} />
              <Bar dataKey="Total" name="Spend" radius={[3, 3, 0, 0]} maxBarSize={36}>
                {data.by_mood.map((m, i) => (
                  <Cell key={i} fill={MOOD_COLORS[m.mood] ?? "#b79bff"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginTop: 16 }}>
            {tagged.map((m) => (
              <div key={m.mood} style={{ background: "rgba(255,255,255,0.03)", border: "1px solid #1F2937", borderRadius: 10, padding: "12px 14px", flex: "1 1 90px", minWidth: 90 }}>
                <p style={{ fontSize: 18, marginBottom: 4 }}>{MOOD_EMOJI[m.mood]}</p>
                <p className="num" style={{ fontWeight: 600, fontSize: 13, color: MOOD_COLORS[m.mood] }}>
                  {formatPaise(m.average_paise)}
                </p>
                <p style={{ fontSize: 11, color: "var(--text-3)", marginTop: 2 }}>avg · {m.count} tx</p>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

// ── cost per meal ─────────────────────────────────────────────────────────────

function CostPerMealSection({ data }: { data: CostPerMealResponse }) {
  return (
    <div>
      <SectionHeader icon={Utensils} title="Cost per Meal" subtitle="Food delivery vs cooking at home" iconColor="#ff9a63" />
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 20 }}>
        <div style={{ background: "rgba(255,154,99,0.06)", border: "1px solid rgba(255,154,99,0.2)", borderRadius: 10, padding: 16 }}>
          <p className="label-caps" style={{ marginBottom: 4 }}>Avg delivery order</p>
          <p className="num" style={{ fontSize: 20, fontWeight: 700, color: "#ff9a63" }}>
            {formatPaise(data.avg_delivery_order_paise)}
          </p>
          <p style={{ fontSize: 11, color: "var(--text-3)", marginTop: 4 }}>{data.order_count} orders</p>
        </div>
        <div style={{ background: "rgba(38,230,192,0.06)", border: "1px solid rgba(38,230,192,0.2)", borderRadius: 10, padding: 16 }}>
          <p className="label-caps" style={{ marginBottom: 4 }}>Home-cooked meal est.</p>
          <p className="num" style={{ fontSize: 20, fontWeight: 700, color: "#26e6c0" }}>
            {formatPaise(data.home_meal_cost_paise)}
          </p>
          <p style={{ fontSize: 11, color: "var(--text-3)", marginTop: 4 }}>from Settings</p>
        </div>
      </div>
      {data.savings_scenarios.length > 0 && (
        <div>
          <p className="label-caps" style={{ marginBottom: 10 }}>If you cooked instead…</p>
          <div style={{ border: "1px solid #1F2937", borderRadius: 8, overflow: "hidden" }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", background: "#1F2937", padding: "8px 14px" }}>
              <span style={{ fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Scenario</span>
              <span style={{ fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Delivery saved</span>
              <span style={{ fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em", textAlign: "right" }}>Monthly savings</span>
            </div>
            {data.savings_scenarios.map((s, i) => (
              <div key={s.cook_instead_n} style={{
                display: "grid", gridTemplateColumns: "1fr 1fr 1fr", padding: "10px 14px",
                borderTop: "1px solid #1F2937",
                background: i % 2 === 1 ? "rgba(255,255,255,0.01)" : "transparent",
                alignItems: "center",
              }}>
                <span style={{ fontSize: 13 }}>Cook {s.cook_instead_n}× /mo</span>
                <span style={{ fontSize: 13, color: "var(--text-3)" }}>{s.cook_instead_n} orders</span>
                <div style={{ textAlign: "right" }}>
                  <span style={{ background: "rgba(34,197,94,0.15)", color: "#22c55e", padding: "2px 8px", borderRadius: 4, fontSize: 12, fontWeight: 600 }}>
                    +{formatPaise(s.savings_paise)}/mo
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── roundup savings ───────────────────────────────────────────────────────────

function RoundupSavingsSection({ data }: { data: RoundupSavingsResponse }) {
  const chartData = data.monthly.map((m) => ({
    period: m.period,
    Roundup: m.roundup_paise,
  }));

  return (
    <div>
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 16 }}>
        <div>
          <p className="label-caps" style={{ marginBottom: 4 }}>Round-up savings pot</p>
          <p style={{ fontSize: 11, color: "var(--text-3)" }}>{data.disclaimer}</p>
        </div>
        <div style={{ textAlign: "right" }}>
          <p className="num" style={{ fontSize: 20, fontWeight: 700, color: "var(--purple)" }}>
            {formatPaise(data.total_hypothetical_paise)}
          </p>
          <p style={{ fontSize: 11, color: "var(--text-3)" }}>rounded to ₹{data.roundup_unit_rupees}</p>
        </div>
      </div>
      {chartData.length > 0 && (
        <ResponsiveContainer width="100%" height={120}>
          <BarChart data={chartData} margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
            <XAxis dataKey="period" tick={{ fill: "var(--text-2)", fontSize: 10 }} axisLine={false} tickLine={false} />
            <YAxis hide />
            <Tooltip content={<GlassTooltip />} />
            <Bar dataKey="Roundup" name="Roundup" fill="#b79bff" radius={[3, 3, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

// ── histogram ─────────────────────────────────────────────────────────────────

function HistogramSection({ data }: { data: HistogramResponse }) {
  const max = Math.max(...data.buckets.map((b) => b.count), 1);
  return (
    <div>
      <p className="label-caps mb-4">Transaction size distribution</p>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {data.buckets.map((b) => (
          <div key={b.label} style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span style={{ fontSize: 11, color: "var(--text-3)", width: 80, flexShrink: 0 }}>{b.label}</span>
            <div style={{ flex: 1, height: 20, borderRadius: 4, overflow: "hidden", background: "#1F2937" }}>
              <div style={{ width: `${(b.count / max) * 100}%`, height: "100%", background: "linear-gradient(90deg, #b79bff, #26e6c0)", borderRadius: 4, transition: "width 0.3s" }} />
            </div>
            <span className="num" style={{ fontSize: 11, color: "var(--text-3)", width: 28, textAlign: "right", flexShrink: 0 }}>{b.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── cashflow forecast ─────────────────────────────────────────────────────────

function CashflowForecastSection({ data }: { data: CashflowForecast }) {
  if (!data.has_balance_data) {
    return (
      <div>
        <p className="label-caps" style={{ marginBottom: 8 }}>30-Day Cash Flow Forecast</p>
        <p style={{ fontSize: 13, color: "var(--text-3)", textAlign: "center", padding: "16px 0" }}>{data.message}</p>
      </div>
    );
  }

  const chartData = data.projection.map((p) => ({
    date: p.date.slice(5),  // MM-DD
    Balance: p.projected_balance_paise,
  }));

  return (
    <div>
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 16 }}>
        <div>
          <p className="label-caps" style={{ marginBottom: 4 }}>30-Day Cash Flow Forecast</p>
          {data.starting_balance_paise !== undefined && (
            <p style={{ fontSize: 11, color: "var(--text-3)" }}>
              Starting: {formatPaise(data.starting_balance_paise)} · Avg daily net: {formatPaise(data.avg_daily_net_paise ?? 0)}
            </p>
          )}
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {data.tight_date && !data.critical_date && (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 11, padding: "3px 8px", borderRadius: 20, background: "rgba(255,200,98,.2)", color: "var(--amber)" }}>
              <AlertTriangle size={10} /> Tight {data.tight_date}
            </span>
          )}
          {data.critical_date && (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 11, padding: "3px 8px", borderRadius: 20, background: "rgba(255,92,110,.2)", color: "var(--red)" }}>
              <AlertTriangle size={10} /> Critical {data.critical_date}
            </span>
          )}
        </div>
      </div>
      <ResponsiveContainer width="100%" height={180}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
          <XAxis dataKey="date" tick={{ fill: "var(--text-2)", fontSize: 9 }} axisLine={false} tickLine={false} interval={4} />
          <YAxis
            tickFormatter={(v) => `₹${(v / 100 / 1000).toFixed(0)}k`}
            tick={{ fill: "var(--text-2)", fontSize: 10 }}
            axisLine={false} tickLine={false} width={44}
          />
          <Tooltip content={<GlassTooltip />} />
          <Line dataKey="Balance" name="Balance" stroke="#26e6c0" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── people section ─────────────────────────────────────────────────────────────

const PERSON_COLORS = ["#b79bff", "#26e6c0", "#ff9a63", "#ffc862", "#ff5c6e", "#62b2ff", "#3ee08a"];

function PeopleSection({ data }: { data: PersonStat[] }) {
  const people = [...data].sort((a, b) => a.total_paise - b.total_paise).slice(0, 15);
  const maxAbs = Math.max(...people.map((p) => Math.abs(p.total_paise)), 1);

  if (!people.length) {
    return <p style={{ color: "var(--text-3)", fontSize: 13 }}>No transfer data yet.</p>;
  }

  return (
    <div>
      <p style={{ fontSize: 13, fontWeight: 600, marginBottom: 4 }}>Who you send money to most</p>
      <p style={{ fontSize: 12, color: "var(--text-3)", marginBottom: 20 }}>All-time outgoing payments, grouped by payee name</p>
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        {people.map((p, i) => {
          const color = p.is_known_merchant
            ? "#26e6c0"
            : PERSON_COLORS[i % PERSON_COLORS.length];
          const barPct = (Math.abs(p.total_paise) / maxAbs) * 100;
          return (
            <div key={p.name} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                {/* Avatar */}
                <div style={{
                  width: 32, height: 32, borderRadius: "50%", flexShrink: 0,
                  background: color + "22", border: `1px solid ${color}55`,
                  color, display: "flex", alignItems: "center", justifyContent: "center",
                  fontSize: 12, fontWeight: 700,
                }}>
                  {p.name.charAt(0).toUpperCase()}
                </div>

                {/* Name + meta */}
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    <span style={{ fontSize: 13, fontWeight: 600, color: "var(--text-1)" }}>{p.name}</span>
                    {p.is_known_merchant && p.category && (
                      <span style={{ fontSize: 10, padding: "1px 6px", borderRadius: 8, background: "#26e6c022", color: "#26e6c0", border: "1px solid #26e6c033" }}>
                        {p.category}
                      </span>
                    )}
                    {p.is_recurring && !p.is_known_merchant && (
                      <span style={{ fontSize: 10, padding: "1px 6px", borderRadius: 8, background: "rgba(183,155,255,0.1)", color: "#b79bff", border: "1px solid rgba(183,155,255,0.2)" }}>
                        ↻ Recurring
                      </span>
                    )}
                  </div>
                  <p style={{ fontSize: 11, color: "var(--text-3)", marginTop: 2 }}>
                    {p.count} transaction{p.count !== 1 ? "s" : ""}
                  </p>
                </div>

                {/* Amount */}
                <span style={{ fontSize: 13, fontWeight: 700, color, flexShrink: 0 }}>
                  {formatPaise(Math.abs(p.total_paise))}
                </span>
              </div>

              {/* Bar */}
              <div style={{ marginLeft: 42, height: 3, borderRadius: 2, background: "var(--surface-3)", overflow: "hidden" }}>
                <div style={{ width: `${barPct}%`, height: "100%", background: color, borderRadius: 2, transition: "width 0.4s ease" }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── main component ─────────────────────────────────────────────────────────────

type Tab = "restaurants" | "patterns" | "behavioral" | "people";

export function InsightsClient() {
  const [tab, setTab] = useState<Tab>("restaurants");
  const [restaurants, setRestaurants] = useState<RestaurantsResponse | null>(null);
  const [creep, setCreep] = useState<LifestyleCreepResponse | null>(null);
  const [seasonal, setSeasonal] = useState<SeasonalSpikesResponse | null>(null);
  const [timing, setTiming] = useState<TimingResponse | null>(null);
  const [streak, setStreak] = useState<NoSpendStreakResponse | null>(null);
  const [roundup, setRoundup] = useState<RoundupSavingsResponse | null>(null);
  const [mood, setMood] = useState<MoodSpendResponse | null>(null);
  const [meal, setMeal] = useState<CostPerMealResponse | null>(null);
  const [histogram, setHistogram] = useState<HistogramResponse | null>(null);
  const [cashflow, setCashflow] = useState<CashflowForecast | null>(null);
  const [people, setPeople] = useState<PersonStat[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [r, c, s, t, st, ro, mo, me, hi, cf, pe] = await Promise.all([
          api.insights.restaurants(),
          api.insights.lifestyleCreep(),
          api.insights.seasonalSpikes(),
          api.insights.timing(),
          api.insights.noSpendStreak(),
          api.insights.roundupSavings(),
          api.insights.moodSpend(),
          api.insights.costPerMeal(),
          api.insights.histogram(),
          fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/v1/insights/cashflow-forecast`).then((res) => res.json()).catch(() => ({ has_balance_data: false, projection: [] })),
          api.dashboard.people({ all_time: true }),
        ]);
        setRestaurants(r);
        setCreep(c);
        setSeasonal(s);
        setTiming(t);
        setStreak(st);
        setRoundup(ro);
        setMood(mo);
        setMeal(me);
        setHistogram(hi);
        setCashflow(cf as CashflowForecast);
        setPeople(pe?.people ?? []);
      } catch { /* ignore */ } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const TABS: { id: Tab; label: string; accent: string }[] = [
    { id: "restaurants", label: "Restaurants",       accent: "#ff9a63" },
    { id: "patterns",    label: "Spending Patterns", accent: "#26e6c0" },
    { id: "behavioral",  label: "Behavioral",        accent: "#b79bff" },
    { id: "people",      label: "People",            accent: "#62b2ff" },
  ];

  const activeAccent = TABS.find((t) => t.id === tab)?.accent ?? "var(--accent)";

  // Derive the single biggest insight from available data
  const bigInsight: { emoji: string; text: string; color: string } | null = (() => {
    if (!loading) {
      if (creep?.creep_detected) return { emoji: "📈", text: `Your spending is outpacing your income. ${creep.message}`, color: "#ffc862" };
      if (meal && meal.savings_scenarios.length > 0) {
        const best = meal.savings_scenarios[meal.savings_scenarios.length - 1];
        return { emoji: "🍳", text: `Cooking ${best.cook_instead_n} meals at home per month could save ${formatPaise(best.savings_paise)}.`, color: "#26e6c0" };
      }
      if (streak && streak.current_streak >= 3) return { emoji: "🔥", text: `You're on a ${streak.current_streak}-day no-spend streak! Keep it going.`, color: "#b79bff" };
      if (restaurants && restaurants.total_spend_paise > 0) return { emoji: "🍜", text: `You've spent ${formatPaise(restaurants.total_spend_paise)} on food delivery across ${restaurants.total_orders} orders.`, color: "#ff9a63" };
    }
    return null;
  })();

  return (
    <div style={{ maxWidth: 900, position: "relative", zIndex: 1 }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <p className="label-caps" style={{ marginBottom: 4 }}>Financial intelligence</p>
        <h1 style={{ fontSize: 26, fontWeight: 700, letterSpacing: "-0.02em" }}>Insights</h1>
      </div>

      {/* Biggest insight callout */}
      {bigInsight && (
        <div style={{
          background: "#111827", border: "1px solid #1F2937",
          borderLeft: `4px solid ${bigInsight.color}`, borderRadius: 10,
          padding: "14px 18px", marginBottom: 20,
          display: "flex", alignItems: "flex-start", gap: 12,
        }}>
          <span style={{ fontSize: 20, flexShrink: 0 }}>{bigInsight.emoji}</span>
          <div>
            <p style={{ fontSize: 11, fontWeight: 500, textTransform: "uppercase", letterSpacing: "0.06em", color: bigInsight.color, marginBottom: 4 }}>Your biggest insight this month</p>
            <p style={{ fontSize: 13, color: "var(--text-1)", lineHeight: 1.5 }}>{bigInsight.text}</p>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 20, background: "#111827", border: "1px solid #1F2937", borderRadius: 10, padding: 6 }}>
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            style={{
              fontSize: 13, fontWeight: 500, padding: "6px 18px", borderRadius: 20,
              border: "none", cursor: "pointer", transition: "all 0.12s",
              background: tab === t.id ? t.accent : "transparent",
              color: tab === t.id ? "#fff" : "var(--text-3)",
            }}
            onMouseEnter={e => { if (tab !== t.id) { e.currentTarget.style.background = "#1F2937"; e.currentTarget.style.color = "#e5e7eb"; } }}
            onMouseLeave={e => { if (tab !== t.id) { e.currentTarget.style.background = "transparent"; e.currentTarget.style.color = "var(--text-3)"; } }}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <InsightCard accent={activeAccent}>
          <div style={{ textAlign: "center", padding: "32px 0" }}>
            <div style={{ width: 32, height: 32, border: "2px solid #1F2937", borderTopColor: activeAccent, borderRadius: "50%", margin: "0 auto", animation: "spin 0.75s linear infinite" }} />
          </div>
        </InsightCard>
      ) : (
        <>
          {/* Restaurants tab */}
          {tab === "restaurants" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              {restaurants && <InsightCard accent="#ff9a63"><RestaurantsSection data={restaurants} /></InsightCard>}
              {meal && <InsightCard accent="#ff9a63"><CostPerMealSection data={meal} /></InsightCard>}
            </div>
          )}

          {/* Spending patterns tab */}
          {tab === "patterns" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              {cashflow && <InsightCard accent="#26e6c0"><CashflowForecastSection data={cashflow} /></InsightCard>}
              {creep && <InsightCard accent="#26e6c0"><LifestyleCreepSection data={creep} /></InsightCard>}
              {timing && <InsightCard accent="#26e6c0"><TimingSection data={timing} /></InsightCard>}
              {seasonal && <InsightCard accent="#26e6c0"><SeasonalSpikesSection data={seasonal} /></InsightCard>}
              {histogram && <InsightCard accent="#26e6c0"><HistogramSection data={histogram} /></InsightCard>}
            </div>
          )}

          {/* Behavioral tab */}
          {tab === "behavioral" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              {streak && <InsightCard accent="#b79bff"><NoSpendStreakSection data={streak} /></InsightCard>}
              {mood && <InsightCard accent="#b79bff"><MoodSpendSection data={mood} /></InsightCard>}
              {roundup && <InsightCard accent="#b79bff"><RoundupSavingsSection data={roundup} /></InsightCard>}
            </div>
          )}

          {/* People tab */}
          {tab === "people" && (
            <InsightCard accent="#62b2ff">
              <PeopleSection data={people} />
            </InsightCard>
          )}
        </>
      )}
    </div>
  );
}
