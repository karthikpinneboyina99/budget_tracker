from datetime import date, datetime, timezone
from sqlalchemy import Integer, Float, Date, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    current_balance_override: Mapped[int | None] = mapped_column(Integer, nullable=True)   # paise
    current_balance_as_of: Mapped[date | None] = mapped_column(Date, nullable=True)
    safety_buffer_amount: Mapped[int] = mapped_column(Integer, default=200000)             # ₹2000 in paise
    home_meal_cost_estimate: Mapped[int] = mapped_column(Integer, default=7000)            # ₹70 in paise
    roundup_unit: Mapped[int] = mapped_column(Integer, default=50)                         # rupees
    rollover_cap_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    discretionary_category_ids: Mapped[list] = mapped_column(JSON, default=list)
    mood_prompt_threshold_multiplier: Mapped[float] = mapped_column(Float, default=2.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
