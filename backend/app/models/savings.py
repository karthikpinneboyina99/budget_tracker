from datetime import date, datetime, timezone
from sqlalchemy import String, Integer, Date, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class SavingsPlan(Base):
    __tablename__ = "savings_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    total_income: Mapped[int] = mapped_column(Integer)     # paise
    total_expenses: Mapped[int] = mapped_column(Integer)   # paise
    summary_text: Mapped[str] = mapped_column(Text)
    recommendations: Mapped[list] = mapped_column(JSON, default=list)
    suggested_monthly_budget: Mapped[list] = mapped_column(JSON, default=list)
    budget_recap: Mapped[list] = mapped_column(JSON, default=list)
    projected_total_monthly_savings: Mapped[int] = mapped_column(Integer)  # paise
    raw_llm_response: Mapped[str | None] = mapped_column(Text, nullable=True)


class SavingsGoal(Base):
    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(256))
    goal_type: Mapped[str] = mapped_column(String(32))      # general|seasonal_fund
    target_amount: Mapped[int] = mapped_column(Integer)     # paise
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    monthly_contribution: Mapped[int] = mapped_column(Integer, default=0)  # paise
    saved_so_far: Mapped[int] = mapped_column(Integer, default=0)          # paise
    linked_seasonal_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")      # active|completed|paused
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
