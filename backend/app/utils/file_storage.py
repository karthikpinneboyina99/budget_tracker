import shutil
from datetime import datetime
from pathlib import Path

from app.config import settings


def ensure_dirs():
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.backup_dir).mkdir(parents=True, exist_ok=True)


def save_upload(filename: str, content: bytes) -> str:
    ensure_dirs()
    dest = Path(settings.upload_dir) / filename
    dest.write_bytes(content)
    return str(dest)


def backup_database() -> str:
    ensure_dirs()
    db_path = settings.database_url.replace("sqlite:///", "").lstrip("./")
    if not Path(db_path).exists():
        raise FileNotFoundError(f"Database not found at {db_path}")
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    dest = Path(settings.backup_dir) / f"spendlens_{ts}.db"
    shutil.copy2(db_path, dest)
    return str(dest)
