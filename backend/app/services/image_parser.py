"""
Image parser — local OCR via pytesseract (no LLM).
Requires: pip install pytesseract && brew install tesseract
Falls back to an empty list with a clear error if Tesseract is not installed.
"""
import logging
from pathlib import Path

from app.services.pdf_parser import _parse_text

logger = logging.getLogger(__name__)


def _load_image(stored_path: str):
    from PIL import Image
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    return Image.open(stored_path).convert("RGB")


def parse_image(stored_path: str) -> list[dict]:
    """
    Parse image (receipt, screenshot, bank statement photo) → transaction dicts.
    Uses pytesseract OCR locally — no network call required.
    """
    path = Path(stored_path)
    logger.info(f"Parsing image {path.name!r} (local OCR mode)")

    try:
        import pytesseract
    except ImportError:
        raise RuntimeError(
            "pytesseract is not installed. "
            "Run: pip install pytesseract && brew install tesseract"
        )

    img = _load_image(stored_path)

    # Upscale small images for better OCR accuracy
    if max(img.width, img.height) < 1200:
        from PIL import Image
        scale = 1200 / max(img.width, img.height)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)

    text = pytesseract.image_to_string(img, config="--oem 3 --psm 6 -l eng")
    txns = _parse_text(text)
    logger.info(f"OCR extracted {len(txns)} transactions from {path.name!r}")
    return txns
