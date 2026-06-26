from datetime import date, datetime, timezone
from sqlalchemy import String, Integer, Date, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class RecurringGroup(Base):
    __tablename__ = "recurring_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_normalized_name: Mapped[str] = mapped_column(String(256))
    label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    average_amount: Mapped[int] = mapped_column(Integer)   # paise
    frequency: Mapped[str] = mapped_column(String(16))     # weekly|monthly|yearly|irregular
    first_seen_date: Mapped[date] = mapped_column(Date)
    last_seen_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), default="active")  # active|cancel_candidate|cancelled|ignored
