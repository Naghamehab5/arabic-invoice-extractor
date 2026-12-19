"""Text cleanup shared by the OCR and parsing steps."""

from __future__ import annotations

import re
import unicodedata

# Arabic letters that OCR often splits or duplicates; normalising them helps the
# keyword matching for invoices written in Arabic.
ARABIC_FIXES = {
    "ى": "ي",
    "ة": "ه",
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
}
ZERO_WIDTH = dict.fromkeys(map(ord, "\u200c\u200d\u200e\u200f\ufeff"), None)


def clean_text(text: str) -> str:
    """Normalise line endings and whitespace, and drop zero-width characters."""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(ZERO_WIDTH)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(line)
    return "\n".join(lines).strip()


def fold_arabic(text: str) -> str:
    """Loose form of Arabic text, used only for keyword matching."""
    for source, target in ARABIC_FIXES.items():
        text = text.replace(source, target)
    return text


def parse_amount(raw: str) -> float | None:
    """'1,234.50' -> 1234.5, 'EGP 89.99' -> 89.99, '1 234' -> 1234.0."""
    if not raw:
        return None
    text = re.sub(r"[^\d.,\-]", "", raw)
    if not text:
        return None
    negative = text.startswith("-")
    text = text.lstrip("-")
    if "," in text and "." in text:
        # Whichever separator comes last is the decimal one.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        # A single comma with two digits after it is a decimal mark.
        if re.search(r",\d{2}$", text):
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")
    try:
        value = float(text)
    except ValueError:
        return None
    return -value if negative else value
