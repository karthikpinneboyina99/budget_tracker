from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

CATEGORY_SEEDS = [
    ("Groceries", "groceries", "Groceries", "expense"),
    ("Dining & Restaurants", "dining_restaurants", "Dining", "expense"),
    ("Online Food Delivery (Swiggy, Zomato, etc.)", "online_food_delivery", "Food Delivery", "expense"),
    ("Transportation & Gas", "transportation_gas", "Transport", "expense"),
    ("Subscriptions & Memberships", "subscriptions_memberships", "Subscriptions", "expense"),
    ("Utilities & Bills", "utilities_bills", "Utilities", "expense"),
    ("Rent/Mortgage & Housing", "rent_mortgage_housing", "Housing", "expense"),
    ("Entertainment & Leisure", "entertainment_leisure", "Entertainment", "expense"),
    ("Shopping & Retail", "shopping_retail", "Shopping", "expense"),
    ("Healthcare & Wellness", "healthcare_wellness", "Healthcare", "expense"),
    ("Travel", "travel", "Travel", "expense"),
    ("Personal Care", "personal_care", "Personal Care", "expense"),
    ("Education", "education", "Education", "expense"),
    ("Income", "income", "Income", "income"),
    ("Transfers & Payments", "transfers_payments", "Transfers", "expense"),
    ("Fees & Charges", "fees_charges", "Fees", "expense"),
    ("Other", "other", "Other", "expense"),
]


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)    # full name for LLM prompts
    slug: Mapped[str] = mapped_column(String(64), unique=True)     # url-safe for API params
    short_label: Mapped[str] = mapped_column(String(32))           # for charts/pills
    type: Mapped[str] = mapped_column(String(16))                  # expense|income
