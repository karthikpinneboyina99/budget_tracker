from datetime import datetime, timezone
from sqlalchemy import String, Integer, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class BudgetGoal(Base):
    __tablename__ = "budget_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    period: Mapped[str] = mapped_column(String(7))         # YYYY-MM
    base_amount: Mapped[int] = mapped_column(Integer)      # paise
    rollover_in: Mapped[int] = mapped_column(Integer, default=0)   # paise, always >= 0
    effective_amount: Mapped[int] = mapped_column(Integer)         # base_amount + rollover_in
    warning_threshold_pct: Mapped[int] = mapped_column(Integer, default=80)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
