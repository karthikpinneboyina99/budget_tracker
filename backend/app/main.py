import logging
import logging.config
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import SessionLocal
from app.routers import health
from app.routers import (
    categories, documents, transactions, ingest, dashboard, budget,
    recurring, insights, savings_plan, goals, merchant_identity, chat, export,
)
from app.routers import settings as settings_router

logging.config.dictConfig({
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "format": '{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":%(message)r}',
        }
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "json"},
    },
    "root": {"level": "INFO", "handlers": ["console"]},
})

logger = logging.getLogger(__name__)


def _seed_categories():
    try:
        from app.services.category_seeder import seed_categories
        db = SessionLocal()
        seed_categories(db)
        db.close()
    except Exception as exc:
        logger.warning(f"Category seeding skipped: {exc}")


def _recover_stalled_documents():
    """Reset documents stuck in 'processing' on startup (e.g. after a crash)."""
    try:
        from app.models.document import Document
        db = SessionLocal()
        stall_cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)
        stalled = (
            db.query(Document)
            .filter(
                Document.processing_status == "processing",
                Document.upload_timestamp < stall_cutoff,
            )
            .all()
        )
        for doc in stalled:
            doc.processing_status = "pending"
            logger.warning(f"Startup recovery: reset stalled document id={doc.id} filename={doc.original_filename!r}")
        if stalled:
            db.commit()
        db.close()
    except Exception as exc:
        logger.warning(f"Startup recovery skipped (tables may not exist yet): {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("SpendLens starting up")
    _seed_categories()
    _recover_stalled_documents()
    yield
    logger.info("SpendLens shutting down")


app = FastAPI(title="SpendLens API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")
app.include_router(ingest.router, prefix="/api/v1")   # before documents so /upload beats /{doc_id}
app.include_router(documents.router, prefix="/api/v1")
app.include_router(transactions.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(budget.router, prefix="/api/v1")
app.include_router(recurring.router, prefix="/api/v1")
app.include_router(insights.router, prefix="/api/v1")
app.include_router(savings_plan.router, prefix="/api/v1")
app.include_router(goals.router, prefix="/api/v1")
app.include_router(settings_router.router, prefix="/api/v1")
app.include_router(merchant_identity.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(export.router, prefix="/api/v1")
