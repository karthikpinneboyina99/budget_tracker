import logging

logger = logging.getLogger(__name__)

ALLOWED_MIME_TO_EXT = {
    "application/pdf": [".pdf"],
    "image/jpeg": [".jpg", ".jpeg"],
    "image/png": [".png"],
    "image/heic": [".heic"],
    "image/heif": [".heic", ".heif"],
    "text/csv": [".csv"],
    "text/plain": [".csv"],
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
    "application/vnd.ms-excel": [".xls"],
}


def validate_file_mime(content: bytes, filename: str) -> str:
    """Validate file bytes against expected MIME type. Returns detected mime type."""
    try:
        import magic
        mime = magic.from_buffer(content, mime=True)
    except ImportError:
        logger.warning("python-magic not available; skipping MIME validation")
        return "unknown"
    except Exception as exc:
        logger.warning(f"MIME detection failed for {filename!r}: {exc}")
        return "unknown"

    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed_exts = ALLOWED_MIME_TO_EXT.get(mime, [])

    if allowed_exts and suffix not in allowed_exts:
        raise ValueError(
            f"File {filename!r} has extension {suffix!r} but content is {mime!r}. "
            f"Expected extensions: {allowed_exts}"
        )

    return mime
