import enum
from datetime import datetime, date, timezone
from sqlalchemy import String, Integer, Boolean, Float, Date, DateTime, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class MoodTag(str, enum.Enum):
    happy = "happy"
    stressed = "stressed"
    bored = "bored"
    necessary = "necessary"
    regret = "regret"


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    transaction_time: Mapped[str | None] = mapped_column(String(5), nullable=True)   # "HH:MM"
    description: Mapped[str] = mapped_column(String(512))
    merchant_detail: Mapped[str | None] = mapped_column(String(256), nullable=True)
    merchant_identity_id: Mapped[int | None] = mapped_column(
        ForeignKey("merchant_identities.id", ondelete="SET NULL"), nullable=True
    )
    amount: Mapped[int] = mapped_column(Integer)           # paise, negative=expense
    amount_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)  # for non-INR rows
    balance_after: Mapped[int | None] = mapped_column(Integer, nullable=True)  # paise
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    recurring_group_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurring_groups.id", ondelete="SET NULL"), nullable=True
    )
    mood_tag: Mapped[MoodTag | None] = mapped_column(Enum(MoodTag), nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
