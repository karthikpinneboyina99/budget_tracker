import logging
from sqlalchemy.orm import Session

from app.models.category import Category, CATEGORY_SEEDS

logger = logging.getLogger(__name__)


def seed_categories(db: Session) -> None:
    if db.query(Category).count() > 0:
        return
    for name, slug, short_label, type_ in CATEGORY_SEEDS:
        db.add(Category(name=name, slug=slug, short_label=short_label, type=type_))
    db.commit()
    logger.info(f"Seeded {len(CATEGORY_SEEDS)} categories")
