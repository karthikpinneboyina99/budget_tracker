import type {
  Category,
  Transaction,
  TransactionListResponse,
  DashboardSummary,
  DashboardTrends,
  BudgetGoal,
  BudgetSuggestion,
  RecurringGroup,
  RestaurantsResponse,
  LifestyleCreepResponse,
  SeasonalSpikesResponse,
  HeatmapResponse,
  TimingResponse,
  HistogramResponse,
  NoSpendStreakResponse,
  RoundupSavingsResponse,
  MoodSpendResponse,
  CostPerMealResponse,
  SavingsPlan,
  PeopleStats,
} from "@/lib/types";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const V1 = `${BASE}/api/v1`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${V1}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

function qs(params: Record<string, string | number | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const api = {
  health: () =>
    request<{ status: string; db: string; stalled_documents: number }>("/health"),

  categories: {
    list: () => request<Category[]>("/categories"),
  },

  transactions: {
    list: (params: {
      search?: string;
      category_slug?: string;
      date_from?: string;
      date_to?: string;
      currency?: string;
      limit?: number;
      offset?: number;
    }) => request<TransactionListResponse>(`/transactions${qs(params)}`),

    update: (id: number, body: {
      category_id?: number | null;
      mood_tag?: string | null;
      description?: string;
      merchant_detail?: string;
    }) =>
      request<Transaction>(`/transactions/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),

    delete: (id: number) =>
      fetch(`${V1}/transactions/${id}`, { method: "DELETE" }),
  },

  dashboard: {
    summary: (period?: string) =>
      request<DashboardSummary>(`/dashboard/summary${qs({ period })}`),
    trends: (months = 6) =>
      request<DashboardTrends>(`/dashboard/trends${qs({ months })}`),
    people: (params?: { period?: string; all_time?: boolean; other_only?: boolean }) => {
      const p: Record<string, string | undefined> = {};
      if (params?.period) p.period = params.period;
      if (params?.all_time) p.all_time = "true";
      if (params?.other_only) p.other_only = "true";
      return request<PeopleStats>(`/dashboard/people${qs(p)}`);
    },
  },

  budget: {
    list: (period?: string) =>
      request<BudgetGoal[]>(`/budget/goals${qs({ period })}`),

    create: (body: { category_id: number; period: string; base_amount: number; warning_threshold_pct?: number }) =>
      request<BudgetGoal>("/budget/goals", {
        method: "POST",
        body: JSON.stringify(body),
      }),

    update: (id: number, body: { base_amount?: number; warning_threshold_pct?: number }) =>
      request<BudgetGoal>(`/budget/goals/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),

    delete: (id: number) =>
      fetch(`${V1}/budget/goals/${id}`, { method: "DELETE" }),

    suggest: (n_months = 3) =>
      request<BudgetSuggestion[]>(`/budget/suggest${qs({ n_months })}`, { method: "POST" }),

    rollover: (from_period: string, to_period: string) =>
      request<{ rolled_over_goals: number }>(`/budget/rollover${qs({ from_period, to_period })}`, { method: "POST" }),
  },

  recurring: {
    list: (status?: string) =>
      request<RecurringGroup[]>(`/recurring/groups${qs({ status })}`),

    detect: (use_llm = false) =>
      request<{ status: string; groups_found?: number }>(`/recurring/detect${qs({ use_llm: use_llm ? "true" : "false" })}`, { method: "POST" }),

    update: (id: number, body: { label?: string; status?: string }) =>
      request<RecurringGroup>(`/recurring/groups/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),

    delete: (id: number) =>
      fetch(`${V1}/recurring/groups/${id}`, { method: "DELETE" }),
  },

  goals: {
    list: (status?: string) =>
      request<unknown[]>(`/goals${qs({ status })}`),
    create: (body: {
      name: string; target_amount: number; monthly_contribution?: number;
      saved_so_far?: number; target_date?: string; goal_type?: string;
    }) => request<unknown>("/goals", { method: "POST", body: JSON.stringify(body) }),
    update: (id: number, body: { saved_so_far?: number; monthly_contribution?: number; status?: string; target_date?: string }) =>
      request<unknown>(`/goals/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
    delete: (id: number) => fetch(`${V1}/goals/${id}`, { method: "DELETE" }),
  },

  settings: {
    get: () => request<unknown>("/settings"),
    update: (body: Record<string, unknown>) =>
      request<unknown>("/settings", { method: "PATCH", body: JSON.stringify(body) }),
  },

  chat: {
    history: (limit = 20) => request<{ id: number; role: string; content: string; created_at: string }[]>(`/chat/history${qs({ limit })}`),
    send: (content: string) =>
      request<{
        user_message: { id: number; role: string; content: string; created_at: string };
        assistant_reply: { id: number; role: string; content: string; created_at: string };
      }>("/chat/message", { method: "POST", body: JSON.stringify({ content }) }),
    clear: () => request<{ cleared: number }>("/chat/clear", { method: "DELETE" }),
  },

  recurring_ext: {
    overlaps: () => request<unknown[]>("/recurring/overlaps"),
    priceHistory: (groupId: number) => request<unknown>(`/recurring/groups/${groupId}/price-history`),
  },

  savingsPlan: {
    generate: () =>
      request<{ plan: SavingsPlan; message: string }>("/savings-plan/generate", { method: "POST" }),
    latest: () =>
      request<SavingsPlan | null>("/savings-plan/latest"),
    history: (limit = 10) =>
      request<SavingsPlan[]>(`/savings-plan/history${qs({ limit })}`),
  },

  insights: {
    restaurants: () => request<RestaurantsResponse>("/insights/restaurants"),
    lifestyleCreep: (n_months = 6) =>
      request<LifestyleCreepResponse>(`/insights/lifestyle-creep${qs({ n_months })}`),
    seasonalSpikes: () => request<SeasonalSpikesResponse>("/insights/seasonal-spikes"),
    heatmap: () => request<HeatmapResponse>("/insights/heatmap"),
    timing: () => request<TimingResponse>("/insights/timing"),
    histogram: () => request<HistogramResponse>("/insights/histogram"),
    noSpendStreak: () => request<NoSpendStreakResponse>("/insights/no-spend-streak"),
    roundupSavings: (unit?: number) =>
      request<RoundupSavingsResponse>(`/insights/roundup-savings${qs({ unit })}`),
    moodSpend: () => request<MoodSpendResponse>("/insights/mood-spend"),
    costPerMeal: () => request<CostPerMealResponse>("/insights/cost-per-meal"),
  },
};
