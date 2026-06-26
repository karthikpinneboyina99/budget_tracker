from pydantic import BaseModel


class CategoryTotal(BaseModel):
    category_id: int | None
    category_slug: str | None
    category_short_label: str | None
    category_name: str | None
    category_type: str | None   # expense|income
    total_paise: int


class DashboardSummary(BaseModel):
    period: str                         # YYYY-MM
    total_income_paise: int
    total_expenses_paise: int           # negative number
    net_paise: int
    savings_rate: float | None          # (income + expenses) / income, null if no income
    transaction_count: int
    by_category: list[CategoryTotal]


class MonthlyTotals(BaseModel):
    period: str                         # YYYY-MM
    income_paise: int
    expenses_paise: int                 # negative
    net_paise: int
    savings_rate: float | None


class CategoryMonthly(BaseModel):
    category_slug: str
    category_short_label: str
    category_type: str
    monthly: list[dict]                 # [{period, total_paise}]


class DashboardTrends(BaseModel):
    months: list[MonthlyTotals]
    by_category: list[CategoryMonthly]
