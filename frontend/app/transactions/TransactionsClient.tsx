"use client";
import { useState, useEffect, useCallback, useRef } from "react";
import { Search, X, Trash2, ChevronLeft, ChevronRight } from "lucide-react";
import { api } from "@/lib/api";
import { GlassCard } from "@/components/GlassCard";
import { MoodBadge, MOOD_OPTIONS } from "@/components/MoodBadge";
import { AmountCell } from "@/components/AmountCell";
import type { Transaction, Category } from "@/lib/types";

const PAGE_SIZE = 50;

// ── UPI / narration parser ────────────────────────────────────────────────────

const MERCHANT_MAP: Array<[RegExp, string, string]> = [
  [/SWIGGY/i, "Swiggy", "Food Delivery"],
  [/ZOMATO/i, "Zomato", "Food Delivery"],
  [/BLINKIT|GROFERS/i, "Blinkit", "Groceries"],
  [/ZEPTO/i, "Zepto", "Groceries"],
  [/BIGBASKET/i, "BigBasket", "Groceries"],
  [/JIOMART/i, "JioMart", "Groceries"],
  [/DUNZO/i, "Dunzo", "Food Delivery"],
  [/\bAIRTEL\b/i, "Airtel", "Utilities"],
  [/\bJIO\b(?!MART)/i, "Jio", "Utilities"],
  [/VODAFONE/i, "Vodafone", "Utilities"],
  [/NETFLIX/i, "Netflix", "Entertainment"],
  [/HOTSTAR|DISNEY/i, "Disney+ Hotstar", "Entertainment"],
  [/SPOTIFY/i, "Spotify", "Entertainment"],
  [/YOUTUBE/i, "YouTube", "Entertainment"],
  [/OPENAI/i, "OpenAI", "Subscriptions"],
  [/AMAZON PRIME|PRIME VIDEO/i, "Amazon Prime", "Entertainment"],
  [/\bAMAZON\b/i, "Amazon", "Shopping"],
  [/\bFLIPKART\b/i, "Flipkart", "Shopping"],
  [/\bMYNTRA\b/i, "Myntra", "Shopping"],
  [/\bUBER\b/i, "Uber", "Transport"],
  [/\bOLA\b/i, "Ola", "Transport"],
  [/\bRAPIDO\b/i, "Rapido", "Transport"],
  [/\bIRCTC\b/i, "IRCTC", "Travel"],
  [/MAKEMYTRIP/i, "MakeMyTrip", "Travel"],
  [/GOIBIBO/i, "Goibibo", "Travel"],
  [/\bGOOGLE\b/i, "Google", "Subscriptions"],
  [/PHONEPE/i, "PhonePe", "Transfer"],
  [/\bPAYTM\b/i, "Paytm", "Transfer"],
];

const SKIP_TOKENS = new Set([
  "upi", "upim", "dr", "cr", "imps", "neft", "rtgs",
  "payment", "payme", "pay", "razorpay", "payviarazorpay",
  "payvirazorpay", "phonepe", "gpay", "googlepay", "bhim",
  "transfer", "from", "to", "via", "ref", "txn", "auto",
]);

const BANK_CODES = new Set([
  "yesb", "hdfc", "sbin", "sbi", "icic", "utib", "punb", "kkbk",
  "idfb", "barb", "axis", "kotak", "idbi", "pnb", "ubin",
  "cbin", "cnrb", "ratn", "scbl", "hsbc", "ciub", "kvbl",
  "fdrl", "ioba", "andb", "bkid", "fino", "airp", "jsfb",
  "sibl", "tmbl", "esaf", "dcbl", "ujvn", "paytm",
]);

function toTitleCase(s: string): string {
  return s.trim().split(/[\s.]+/).filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase()).join(" ");
}

const HONORIFIC_RE = /^(dr|mr|mrs|ms|prof|rev)\s+/i;
const CREDIT_CARD_RE = /credit\s+card/i;

function isSkippable(token: string): boolean {
  const t = token.trim();
  if (!t || t.length <= 1) return true;
  const tl = t.toLowerCase();
  if (/^\d+$/.test(t)) return true;
  if (t.includes("@")) return true;
  // Whole-token match only — avoids skipping "DR SAYAN" because "dr" is a stop word
  if (SKIP_TOKENS.has(tl)) return true;
  if (t.length === 4 && BANK_CODES.has(tl)) return true;
  // Alphanumeric transaction ref (6+ chars, 2+ digits)
  if (t.length >= 6 && (t.match(/\d/g) ?? []).length >= 2) return true;
  return false;
}

function cleanNameToken(token: string): string {
  return token.trim().replace(HONORIFIC_RE, "").trim() || token.trim();
}

function parseTxInfo(raw: string, amount: number): { merchant: string; inferredCategory: string | null } {
  if (!raw) return { merchant: "Unknown", inferredCategory: null };

  // Normalize: banks embed newlines/tabs inside descriptions
  const normalized = raw.replace(/[\r\n\t]+/g, " ");

  // Known merchant check first
  for (const [pattern, merchant, category] of MERCHANT_MAP) {
    if (pattern.test(normalized)) return { merchant, inferredCategory: category };
  }

  // Credit card payment
  if (CREDIT_CARD_RE.test(normalized)) {
    const bank = normalized.match(/\b(sbi|hdfc|axis|icici|kotak|citi|yes|rbl)\b/i)?.[1];
    return { merchant: bank ? `${bank.toUpperCase()} Credit Card` : "Credit Card Payment", inferredCategory: "Fees" };
  }

  // Token-based extraction
  const parts = normalized.split("/").map((p) => p.trim()).filter((p) => p.length > 0);
  const meaningful = parts.filter((p) => !isSkippable(p));

  if (meaningful.length === 0) {
    if (/^UPI[M]?\//i.test(normalized)) return { merchant: "UPI Transfer", inferredCategory: "Transfer" };
    if (/^(NEFT|IMPS|RTGS)\//i.test(normalized)) return { merchant: "Bank Transfer", inferredCategory: "Transfer" };
    if (/^\d/.test(normalized)) return { merchant: "Bank Transfer", inferredCategory: "Transfer" };
    return { merchant: toTitleCase(normalized.slice(0, 28)) || "Unknown", inferredCategory: null };
  }

  const rawName = cleanNameToken(meaningful[0]);
  const name = toTitleCase(rawName.slice(0, 32));

  // Incoming credit
  if (amount > 0 || /\/CR\//i.test(normalized) || /payment\s+from/i.test(normalized)) {
    return { merchant: name, inferredCategory: "Income" };
  }

  // Name-like token → person-to-person transfer
  if (/^[A-Za-z\s.]+$/.test(rawName.trim())) {
    return { merchant: name, inferredCategory: "Transfer" };
  }

  return { merchant: name, inferredCategory: "Miscellaneous" };
}

function getCatStyle(catLabel: string): { bg: string; fg: string } {
  const n = catLabel.toLowerCase();
  if (n.includes("food") || n.includes("delivery")) return { bg: "rgba(255,154,99,0.18)", fg: "#ff9a63" };
  if (n.includes("grocer")) return { bg: "rgba(38,230,192,0.15)", fg: "#26e6c0" };
  if (n.includes("income") || n.includes("salary")) return { bg: "rgba(34,197,94,0.15)", fg: "#22c55e" };
  if (n.includes("transfer") || n === "transfers") return { bg: "rgba(161,161,170,0.12)", fg: "#9ca3af" };
  if (n.includes("subscript") || n.includes("member")) return { bg: "rgba(183,155,255,0.18)", fg: "#b79bff" };
  if (n.includes("shop") || n.includes("retail")) return { bg: "rgba(183,155,255,0.15)", fg: "#b79bff" };
  if (n.includes("transport") || n.includes("travel")) return { bg: "rgba(99,176,255,0.15)", fg: "#62b2ff" };
  if (n.includes("util") || n.includes("bill")) return { bg: "rgba(255,200,98,0.15)", fg: "#ffc862" };
  if (n.includes("dining") || n.includes("restaurant")) return { bg: "rgba(255,200,98,0.15)", fg: "#ffc862" };
  if (n.includes("health") || n.includes("medical") || n.includes("wellness")) return { bg: "rgba(34,197,94,0.12)", fg: "#22c55e" };
  if (n.includes("entertain") || n.includes("leisure")) return { bg: "rgba(183,155,255,0.12)", fg: "#b79bff" };
  if (n.includes("rent") || n.includes("housing") || n.includes("mortgage")) return { bg: "rgba(255,92,110,0.15)", fg: "#ff5c6e" };
  if (n.includes("edu")) return { bg: "rgba(99,176,255,0.12)", fg: "#62b2ff" };
  if (n.includes("fee") || n.includes("charge")) return { bg: "rgba(255,92,110,0.12)", fg: "#ff5c6e" };
  if (n.includes("personal") || n.includes("care")) return { bg: "rgba(255,154,99,0.12)", fg: "#ff9a63" };
  return { bg: "rgba(107,114,128,0.12)", fg: "#6b7280" };
}

// ── Merchant avatar ───────────────────────────────────────────────────────────

const AVATAR_COLORS = [
  "#b79bff", "#26e6c0", "#ff9a63", "#ffc862",
  "#62b2ff", "#3ee08a", "#ff5c6e",
];

function MerchantAvatar({ name }: { name: string }) {
  const color = AVATAR_COLORS[(name.charCodeAt(0) ?? 0) % AVATAR_COLORS.length];
  return (
    <div style={{
      width: 30, height: 30, borderRadius: "50%",
      background: color + "22", border: `1px solid ${color}55`,
      color, display: "flex", alignItems: "center", justifyContent: "center",
      fontSize: 12, fontWeight: 700, flexShrink: 0,
    }}>
      {name.charAt(0).toUpperCase()}
    </div>
  );
}

// ── Date formatter ────────────────────────────────────────────────────────────

function fmtDate(iso: string): string {
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

// ── Inline edits ──────────────────────────────────────────────────────────────

interface Filters {
  search: string; category_slug: string; date_from: string; date_to: string; currency: string;
}
const EMPTY_FILTERS: Filters = { search: "", category_slug: "", date_from: "", date_to: "", currency: "" };

const INPUT_STYLE: React.CSSProperties = {
  background: "var(--surface-2)", border: "1px solid var(--border)",
  borderRadius: 8, padding: "7px 12px", fontSize: 13, color: "var(--text-1)",
  outline: "none",
};

function CategorySelect({ value, categories, onSave, inferredCategory }: {
  value: number | null | undefined;
  categories: Category[];
  onSave: (id: number | null) => void;
  inferredCategory: string | null;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);
  const current = categories.find((c) => c.id === value);
  const rawLabel = current?.short_label ?? current?.name ?? "";
  const isOther = !current || rawLabel === "Other";
  const displayLabel = isOther && inferredCategory ? inferredCategory : (rawLabel || "Uncategorized");
  const catStyle = getCatStyle(displayLabel);
  return (
    <div ref={ref} style={{ position: "relative" }}>
      <button onClick={() => setOpen((o) => !o)} style={{
        background: catStyle.bg, border: "none", borderRadius: 4,
        padding: "2px 8px", fontSize: 11, fontWeight: 500,
        color: catStyle.fg, cursor: "pointer", whiteSpace: "nowrap",
      }}>
        {displayLabel}
      </button>
      {open && (
        <div style={{
          position: "absolute", top: "100%", left: 0, zIndex: 50, marginTop: 4,
          background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8,
          padding: 4, minWidth: 180, maxHeight: 220, overflowY: "auto",
          boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
        }}>
          <button style={{ display: "block", width: "100%", textAlign: "left", padding: "6px 10px", fontSize: 12, color: "var(--text-3)", background: "none", border: "none", cursor: "pointer", borderRadius: 4 }}
            onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-2)")}
            onMouseLeave={e => (e.currentTarget.style.background = "none")}
            onClick={() => { onSave(null); setOpen(false); }}>— None</button>
          {categories.map((c) => (
            <button key={c.id} onClick={() => { onSave(c.id); setOpen(false); }} style={{
              display: "block", width: "100%", textAlign: "left", padding: "6px 10px",
              fontSize: 12, cursor: "pointer", borderRadius: 4, border: "none",
              color: c.id === value ? "var(--accent)" : "var(--text-1)",
              background: "none",
            }}
              onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-2)")}
              onMouseLeave={e => (e.currentTarget.style.background = "none")}
            >{c.short_label}</button>
          ))}
        </div>
      )}
    </div>
  );
}

function MoodSelect({ value, onSave }: { value: string | null | undefined; onSave: (m: string | null) => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);
  return (
    <div ref={ref} style={{ position: "relative" }}>
      <button onClick={() => setOpen((o) => !o)} style={{ background: "none", border: "none", cursor: "pointer" }}>
        {value ? <MoodBadge mood={value} /> : <span style={{ fontSize: 11, color: "var(--text-3)", padding: "2px 8px", borderRadius: 10, border: "1px solid var(--border)" }}>tag</span>}
      </button>
      {open && (
        <div style={{
          position: "absolute", top: "100%", left: 0, zIndex: 50, marginTop: 4,
          background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8,
          padding: 4, minWidth: 130, boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
        }}>
          <button style={{ display: "block", width: "100%", textAlign: "left", padding: "6px 10px", fontSize: 12, color: "var(--text-3)", background: "none", border: "none", cursor: "pointer", borderRadius: 4 }}
            onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-2)")}
            onMouseLeave={e => (e.currentTarget.style.background = "none")}
            onClick={() => { onSave(null); setOpen(false); }}>— Clear</button>
          {MOOD_OPTIONS.map((m) => (
            <button key={m.value} onClick={() => { onSave(m.value); setOpen(false); }} style={{
              display: "block", width: "100%", textAlign: "left", padding: "6px 10px",
              fontSize: 12, cursor: "pointer", borderRadius: 4, border: "none",
              color: "var(--text-1)", background: "none",
            }}
              onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-2)")}
              onMouseLeave={e => (e.currentTarget.style.background = "none")}
            >{m.label}</button>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export function TransactionsClient({ initialCategories }: { initialCategories: Category[] }) {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<Transaction[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const searchTimer = useRef<any>(null);

  const loadPage = useCallback(async (f: Filters, search: string, pg: number) => {
    setLoading(true);
    try {
      const res = await api.transactions.list({
        search: search || undefined, category_slug: f.category_slug || undefined,
        date_from: f.date_from || undefined, date_to: f.date_to || undefined,
        currency: f.currency || undefined, limit: PAGE_SIZE, offset: pg * PAGE_SIZE,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch { /* ignore */ } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadPage(filters, debouncedSearch, page); }, [filters, debouncedSearch, page, loadPage]);

  const handleSearchChange = (v: string) => {
    setFilters((f) => ({ ...f, search: v }));
    clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => { setDebouncedSearch(v); setPage(0); }, 300);
  };
  const setFilter = (key: keyof Filters, value: string) => { setFilters((f) => ({ ...f, [key]: value })); setPage(0); };
  const clearFilters = () => { setFilters(EMPTY_FILTERS); setDebouncedSearch(""); setPage(0); };
  const handleUpdateCategory = async (tx: Transaction, catId: number | null) => {
    try { const u = await api.transactions.update(tx.id, { category_id: catId }); setItems((p) => p.map((t) => t.id === tx.id ? u : t)); } catch { /**/ }
  };
  const handleUpdateMood = async (tx: Transaction, mood: string | null) => {
    try { const u = await api.transactions.update(tx.id, { mood_tag: mood }); setItems((p) => p.map((t) => t.id === tx.id ? u : t)); } catch { /**/ }
  };
  const handleDelete = async (id: number) => {
    if (!confirm("Delete this transaction?")) return;
    setDeletingId(id);
    try { await api.transactions.delete(id); setItems((p) => p.filter((t) => t.id !== id)); setTotal((n) => n - 1); } catch { /**/ } finally { setDeletingId(null); }
  };

  // Compute recurring merchant counts for current page
  const merchantCounts = new Map<string, number>();
  for (const tx of items) {
    const { merchant } = parseTxInfo(tx.description ?? "", tx.amount);
    merchantCounts.set(merchant, (merchantCounts.get(merchant) ?? 0) + 1);
  }

  const totalPages = Math.ceil(total / PAGE_SIZE);
  const hasFilters = Object.values(filters).some(Boolean);
  const expenseCategories = initialCategories.filter((c) => c.type === "expense");
  const incomeCategories  = initialCategories.filter((c) => c.type === "income");

  const SELECT_STYLE: React.CSSProperties = { ...INPUT_STYLE, padding: "7px 10px", cursor: "pointer" };

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto" }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <p className="label-caps" style={{ marginBottom: 4 }}>All transactions</p>
        <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between" }}>
          <h1 style={{ fontSize: 26, fontWeight: 700, letterSpacing: "-0.02em" }}>Transactions</h1>
          {total > 0 && <p style={{ fontSize: 13, color: "var(--text-3)" }}>{total.toLocaleString()} records</p>}
        </div>
      </div>

      {/* Filter bar */}
      <GlassCard className="p-4" style={{ marginBottom: 16 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
          <div style={{ position: "relative", flex: 1, minWidth: 200 }}>
            <Search size={14} style={{ position: "absolute", left: 10, top: "50%", transform: "translateY(-50%)", color: "var(--text-3)" }} />
            <input
              value={filters.search}
              onChange={(e) => handleSearchChange(e.target.value)}
              placeholder="Search description…"
              style={{ ...INPUT_STYLE, width: "100%", paddingLeft: 32 }}
              onFocus={e => (e.currentTarget.style.borderColor = "var(--accent)")}
              onBlur={e => (e.currentTarget.style.borderColor = "var(--border)")}
            />
          </div>
          <select value={filters.category_slug} onChange={(e) => setFilter("category_slug", e.target.value)} style={SELECT_STYLE}>
            <option value="">All categories</option>
            <optgroup label="Expenses">{expenseCategories.map((c) => <option key={c.slug} value={c.slug}>{c.short_label}</option>)}</optgroup>
            <optgroup label="Income">{incomeCategories.map((c) => <option key={c.slug} value={c.slug}>{c.short_label}</option>)}</optgroup>
          </select>
          <input type="date" value={filters.date_from} onChange={(e) => setFilter("date_from", e.target.value)} style={SELECT_STYLE}
            onFocus={e => (e.currentTarget.style.borderColor = "var(--accent)")}
            onBlur={e => (e.currentTarget.style.borderColor = "var(--border)")} />
          <span style={{ color: "var(--text-3)", fontSize: 12 }}>to</span>
          <input type="date" value={filters.date_to} onChange={(e) => setFilter("date_to", e.target.value)} style={SELECT_STYLE}
            onFocus={e => (e.currentTarget.style.borderColor = "var(--accent)")}
            onBlur={e => (e.currentTarget.style.borderColor = "var(--border)")} />
          <select value={filters.currency} onChange={(e) => setFilter("currency", e.target.value)} style={SELECT_STYLE}>
            <option value="">All currencies</option>
            <option value="INR">INR ₹</option>
            <option value="USD">USD $</option>
            <option value="EUR">EUR €</option>
          </select>
          {hasFilters && (
            <button onClick={clearFilters} style={{
              display: "flex", alignItems: "center", gap: 6, padding: "7px 12px",
              background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: 8,
              fontSize: 12, color: "var(--text-2)", cursor: "pointer",
            }}
              onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-3)")}
              onMouseLeave={e => (e.currentTarget.style.background = "var(--surface-2)")}
            ><X size={12} /> Clear</button>
          )}
        </div>
      </GlassCard>

      {/* Table */}
      <GlassCard style={{ overflow: "hidden", marginBottom: 16 }}>
        {loading ? (
          <div style={{ padding: "48px 24px", textAlign: "center", color: "var(--text-3)", fontSize: 13 }}>Loading…</div>
        ) : items.length === 0 ? (
          <div style={{ padding: "48px 24px", textAlign: "center", color: "var(--text-3)", fontSize: 13 }}>
            {hasFilters ? "No transactions match your filters." : "No transactions yet — upload a statement to get started."}
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ borderBottom: "1px solid var(--border)" }}>
                  <th style={{ textAlign: "left", padding: "10px 16px", fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em", width: 110 }}>Date</th>
                  <th style={{ textAlign: "left", padding: "10px 16px", fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Merchant</th>
                  <th style={{ textAlign: "left", padding: "10px 16px", fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em", width: 140 }}>Category</th>
                  <th style={{ textAlign: "right", padding: "10px 16px", fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em", width: 120 }}>Amount</th>
                  <th style={{ textAlign: "left", padding: "10px 16px", fontSize: 10, fontWeight: 500, color: "var(--text-3)", textTransform: "uppercase", letterSpacing: "0.06em", width: 90 }}>Mood</th>
                  <th style={{ width: 40 }} />
                </tr>
              </thead>
              <tbody>
                {items.map((tx) => {
                  const { merchant, inferredCategory } = parseTxInfo(tx.description ?? "", tx.amount);
                  const isRecurring = (merchantCounts.get(merchant) ?? 0) >= 2;
                  return (
                    <tr
                      key={tx.id}
                      style={{ borderBottom: "1px solid var(--border-sub)", opacity: deletingId === tx.id ? 0.4 : 1, transition: "background 0.1s" }}
                      onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-2)")}
                      onMouseLeave={e => (e.currentTarget.style.background = "transparent")}
                    >
                      {/* Date */}
                      <td style={{ padding: "10px 16px", color: "var(--text-3)", fontSize: 12, whiteSpace: "nowrap" }}>
                        {fmtDate(tx.date)}
                      </td>

                      {/* Merchant */}
                      <td style={{ padding: "10px 16px", maxWidth: 280 }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                          <MerchantAvatar name={merchant} />
                          <div style={{ minWidth: 0 }}>
                            <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                              <p style={{ fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{merchant}</p>
                              {isRecurring && (
                                <span style={{ fontSize: 10, padding: "1px 5px", borderRadius: 10, background: "rgba(38,230,192,0.1)", color: "#26e6c0", border: "1px solid rgba(38,230,192,0.2)", flexShrink: 0, whiteSpace: "nowrap" }}>↻ Recurring</span>
                              )}
                            </div>
                            <p style={{ fontSize: 11, color: "var(--text-3)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", marginTop: 1 }} title={tx.description}>{tx.description}</p>
                          </div>
                        </div>
                      </td>

                      {/* Category */}
                      <td style={{ padding: "10px 16px" }}>
                        <CategorySelect value={tx.category_id} categories={initialCategories} onSave={(id) => handleUpdateCategory(tx, id)} inferredCategory={inferredCategory} />
                      </td>

                      {/* Amount */}
                      <td style={{ padding: "10px 16px", textAlign: "right" }}>
                        <AmountCell amount={tx.amount} currency={tx.currency} amountInr={tx.amount_inr} />
                      </td>

                      {/* Mood */}
                      <td style={{ padding: "10px 16px" }}>
                        <MoodSelect value={tx.mood_tag} onSave={(m) => handleUpdateMood(tx, m)} />
                      </td>

                      {/* Delete */}
                      <td style={{ padding: "10px 16px", textAlign: "center" }}>
                        <button onClick={() => handleDelete(tx.id)} title="Delete" style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-3)", padding: 4, borderRadius: 4 }}
                          onMouseEnter={e => (e.currentTarget.style.color = "var(--red)")}
                          onMouseLeave={e => (e.currentTarget.style.color = "var(--text-3)")}
                        ><Trash2 size={14} /></button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 4px" }}>
          <p style={{ fontSize: 12, color: "var(--text-3)" }}>
            {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, total)} of {total}
          </p>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <button disabled={page === 0} onClick={() => setPage((p) => p - 1)} style={{ background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: 6, padding: "5px 8px", cursor: "pointer", opacity: page === 0 ? 0.3 : 1 }}
              onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-3)")}
              onMouseLeave={e => (e.currentTarget.style.background = "var(--surface-2)")}
            ><ChevronLeft size={14} color="var(--text-2)" /></button>
            <span style={{ fontSize: 12, color: "var(--text-3)" }}>{page + 1} / {totalPages}</span>
            <button disabled={page >= totalPages - 1} onClick={() => setPage((p) => p + 1)} style={{ background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: 6, padding: "5px 8px", cursor: "pointer", opacity: page >= totalPages - 1 ? 0.3 : 1 }}
              onMouseEnter={e => (e.currentTarget.style.background = "var(--surface-3)")}
              onMouseLeave={e => (e.currentTarget.style.background = "var(--surface-2)")}
            ><ChevronRight size={14} color="var(--text-2)" /></button>
          </div>
        </div>
      )}
    </div>
  );
}
