"""Image to text, using Tesseract with a little preprocessing.

Requires the Tesseract binary (and its English data) to be installed:
    Ubuntu/Debian: sudo apt-get install tesseract-ocr
    macOS:         brew install tesseract
    Windows:       https://github.com/UB-Mannheim/tesseract/wiki
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps


class OcrUnavailable(RuntimeError):
    """Raised when Tesseract or pytesseract is not installed."""


def preprocess(image: Image.Image, scale: int = 2) -> Image.Image:
    """Grayscale, upscale and boost contrast: OCR does better on bigger, flatter text."""
    image = image.convert("L")
    if scale != 1:
        image = image.resize((image.width * scale, image.height * scale), Image.LANCZOS)
    image = ImageOps.autocontrast(image)
    return image


def image_to_text(image: Image.Image, lang: str = "eng") -> str:
    try:
        import pytesseract
    except ImportError as exc:  # pragma: no cover - depends on the machine
        raise OcrUnavailable("pytesseract is not installed: pip install pytesseract") from exc
    try:
        return pytesseract.image_to_string(preprocess(image), lang=lang)
    except pytesseract.TesseractNotFoundError as exc:  # pragma: no cover
        raise OcrUnavailable("Tesseract is not installed on this machine") from exc


def bytes_to_text(raw: bytes, lang: str = "eng") -> str:
    try:
        image = Image.open(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001 - any decode failure is a bad upload
        raise ValueError(f"could not read the image: {exc}") from exc
    return image_to_text(image, lang=lang)


def file_to_text(path: str | Path, lang: str = "eng") -> str:
    return image_to_text(Image.open(path), lang=lang)
