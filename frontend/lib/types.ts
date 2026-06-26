export interface HealthResponse {
  status: string;
  db: string;
  stalled_documents: number;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  short_label: string;
  type: "expense" | "income";
}

export interface Document {
  id: number;
  original_filename: string;
  file_type: string;
  upload_timestamp: string;
  processing_status: "pending" | "processing" | "done" | "failed" | "awaiting_confirmation";
  error_message?: string;
  page_count?: number;
  is_scanned?: boolean;
  transaction_count?: number;
}

export interface Transaction {
  id: number;
  document_id: number;
  date: string;
  transaction_time?: string;
  description: string;
  merchant_detail?: string;
  amount: number;
  amount_inr?: number;
  balance_after?: number;
  currency: string;
  category_id?: number;
  category_slug?: string;
  category_short_label?: string;
  is_recurring: boolean;
  mood_tag?: "happy" | "stressed" | "bored" | "necessary" | "regret";
  confidence_score?: number;
}

export interface BudgetGoal {
  id: number;
  category_id: number;
  category_slug?: string | null;
  category_short_label?: string | null;
  category_name?: string | null;
  period: string;
  base_amount: number;
  rollover_in: number;
  effective_amount: number;
  warning_threshold_pct: number;
  actual_spend_paise: number;
  pct_used: number;
  status: "ok" | "warning" | "over";
}

export interface BudgetSuggestion {
  category: string;
  category_id: number | null;
  suggested_monthly_budget: number; // paise
  rationale: string;
}

export interface SavingsGoal {
  id: number;
  name: string;
  goal_type: string;
  target_amount: number;
  target_date?: string;
  monthly_contribution: number;
  saved_so_far: number;
  linked_seasonal_label?: string | null;
  status: "active" | "completed" | "paused";
  pct_complete?: number;
  months_to_goal?: number | null;
}

export interface RecurringTransaction {
  id: number;
  date: string;
  description: string;
  amount: number;
}

export interface RecurringGroup {
  id: number;
  merchant_normalized_name: string;
  label: string | null;
  average_amount: number;   // paise
  frequency: "weekly" | "monthly" | "yearly" | "irregular";
  first_seen_date: string;
  last_seen_date: string;
  status: "active" | "cancel_candidate" | "cancelled" | "ignored";
  transaction_count: number;
  recent_transactions: RecurringTransaction[];
}

export interface TransactionListResponse {
  items: Transaction[];
  total: number;
  limit: number;
  offset: number;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

// ── Dashboard types ──────────────────────────────────────────────────────────

export interface CategoryTotal {
  category_id: number | null;
  category_slug: string | null;
  category_short_label: string | null;
  category_name: string | null;
  category_type: string | null;
  total_paise: number;
}

export interface DashboardSummary {
  period: string;
  total_income_paise: number;
  total_expenses_paise: number;
  net_paise: number;
  savings_rate: number | null;
  transaction_count: number;
  by_category: CategoryTotal[];
}

export interface MonthlyTotals {
  period: string;
  income_paise: number;
  expenses_paise: number;
  net_paise: number;
  savings_rate: number | null;
}

export interface CategoryMonthly {
  category_slug: string;
  category_short_label: string;
  category_type: string;
  monthly: { period: string; total_paise: number }[];
}

export interface DashboardTrends {
  months: MonthlyTotals[];
  by_category: CategoryMonthly[];
}

// ── People analytics ─────────────────────────────────────────────────────────

export interface PersonStat {
  name: string;
  count: number;
  total_paise: number;
  is_known_merchant: boolean;
  category: string | null;
  is_recurring: boolean;
}

export interface PeopleStats {
  period: string;
  people: PersonStat[];
}

// ── Insights types ───────────────────────────────────────────────────────────

export interface RestaurantMonthlySpend {
  period: string;
  spend_paise: number;
}

export interface RestaurantStat {
  name: string;
  order_count: number;
  total_spend_paise: number;
  average_order_paise: number;
  monthly_spend: RestaurantMonthlySpend[];
}

export interface RestaurantsResponse {
  restaurants: RestaurantStat[];
  total_orders: number;
  total_spend_paise: number;
}

export interface LifestyleCreepMonth {
  period: string;
  income_paise: number;
  expenses_paise: number;
}

export interface LifestyleCreepResponse {
  months: LifestyleCreepMonth[];
  expense_slope: number;
  income_slope: number;
  monthly_expense_growth_rate: number;
  creep_detected: boolean;
  message: string;
}

export interface SeasonalSpike {
  period: string;
  expenses_paise: number;
  avg_baseline_paise: number;
  spike_pct: number;
  label: string;
}

export interface SeasonalSpikesResponse {
  spikes: SeasonalSpike[];
  trailing_avg_paise?: number;
  message?: string;
}

export interface HeatmapDay {
  date: string;
  total_paise: number;
}

export interface HeatmapResponse {
  days: HeatmapDay[];
}

export interface TimingResponse {
  by_day_of_week: { day: string; total_paise: number }[];
  by_hour: { hour: number; total_paise: number }[];
  has_hour_data: boolean;
}

export interface HistogramResponse {
  buckets: { label: string; count: number }[];
}

export interface NoSpendStreakResponse {
  current_streak: number;
  longest_streak: number;
  calendar: { date: string; no_spend: boolean }[];
  message?: string;
}

export interface RoundupSavingsResponse {
  total_hypothetical_paise: number;
  roundup_unit_rupees: number;
  monthly: { period: string; roundup_paise: number }[];
  disclaimer: string;
}

export interface MoodSpendResponse {
  by_mood: {
    mood: string;
    count: number;
    total_paise: number;
    average_paise: number;
  }[];
}

export interface CostPerMealResponse {
  avg_delivery_order_paise: number;
  home_meal_cost_paise: number;
  order_count: number;
  total_spend_paise?: number;
  savings_scenarios: { cook_instead_n: number; savings_paise: number }[];
}

// ── Savings Plan types ───────────────────────────────────────────────────────

export interface RecommendationItem {
  category: string;
  action: string;
  rationale: string;
  estimated_monthly_savings_paise: number;
}

export interface BudgetLineItem {
  category: string;
  current_spend_paise: number;
  suggested_budget_paise: number;
}

export interface BudgetRecapItem {
  category: string;
  budgeted_paise: number;
  actual_paise: number;
  variance_paise: number;
  note: string;
}

export interface SavingsPlan {
  id: number;
  generated_at: string;
  period_start: string;
  period_end: string;
  total_income: number;
  total_expenses: number;
  summary_text: string;
  recommendations: RecommendationItem[];
  suggested_monthly_budget: BudgetLineItem[];
  budget_recap: BudgetRecapItem[];
  projected_total_monthly_savings: number;
}
