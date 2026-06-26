from pydantic import BaseModel
from typing import Optional


class MonthlySpend(BaseModel):
    period: str
    spend_paise: int


class RestaurantStat(BaseModel):
    name: str
    order_count: int
    total_spend_paise: int
    average_order_paise: int
    monthly_spend: list[MonthlySpend]


class RestaurantsResponse(BaseModel):
    restaurants: list[RestaurantStat]
    total_orders: int
    total_spend_paise: int


# Lifestyle creep
class MonthlyTotal(BaseModel):
    period: str
    income_paise: int
    expenses_paise: int


class LifestyleCreepResponse(BaseModel):
    months: list[MonthlyTotal]
    expense_slope: float
    income_slope: float
    monthly_expense_growth_rate: float
    creep_detected: bool
    message: str


# Seasonal spikes
class SeasonalSpike(BaseModel):
    period: str
    expenses_paise: int
    avg_baseline_paise: int
    spike_pct: float
    label: str


class SeasonalSpikesResponse(BaseModel):
    spikes: list[SeasonalSpike]
    trailing_avg_paise: Optional[int] = None
    message: Optional[str] = None


# Daily heatmap
class DayEntry(BaseModel):
    date: str
    total_paise: int


class HeatmapResponse(BaseModel):
    days: list[DayEntry]


# Timing heatmap
class DowEntry(BaseModel):
    day: str
    total_paise: int


class HourEntry(BaseModel):
    hour: int
    total_paise: int


class TimingResponse(BaseModel):
    by_day_of_week: list[DowEntry]
    by_hour: list[HourEntry]
    has_hour_data: bool


# Histogram
class HistogramBucket(BaseModel):
    label: str
    count: int


class HistogramResponse(BaseModel):
    buckets: list[HistogramBucket]


# No-spend streak
class CalendarDay(BaseModel):
    date: str
    no_spend: bool


class NoSpendStreakResponse(BaseModel):
    current_streak: int
    longest_streak: int
    calendar: list[CalendarDay]
    message: Optional[str] = None


# Roundup savings
class MonthlyRoundup(BaseModel):
    period: str
    roundup_paise: int


class RoundupSavingsResponse(BaseModel):
    total_hypothetical_paise: int
    roundup_unit_rupees: int
    monthly: list[MonthlyRoundup]
    disclaimer: str


# Mood spend
class MoodEntry(BaseModel):
    mood: str
    count: int
    total_paise: int
    average_paise: int


class MoodSpendResponse(BaseModel):
    by_mood: list[MoodEntry]


# Cost per meal
class SavingsScenario(BaseModel):
    cook_instead_n: int
    savings_paise: int


class CostPerMealResponse(BaseModel):
    avg_delivery_order_paise: int
    home_meal_cost_paise: int
    order_count: int
    total_spend_paise: Optional[int] = None
    savings_scenarios: list[SavingsScenario]
