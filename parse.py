"""Turn OCR text from an invoice into structured fields.

Amounts and dates are read in English (Western) numerals. Arabic words are
recognised, so an invoice written in Arabic with Western digits parses too.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from text import clean_text, fold_arabic, parse_amount

NUMBER = r"\d{1,3}(?:[ ,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"

TOTAL_KEYWORDS = (
    "grand total",
    "total due",
    "amount due",
    "balance due",
    "total amount",
    "total",
    "المجموع",
    "الاجمالي",
    "الإجمالي",
    "اجمالي",
    "إجمالي",
)

VENDOR_PREFIXES = ("from:", "vendor:", "seller:", "store:", "supplier:", "merchant:", "البائع:", "المتجر:")

CURRENCIES = {
    "EGP": ("egp", "ج.م", "جنيه"),
    "USD": ("usd", "$"),
    "EUR": ("eur", "€"),
    "GBP": ("gbp", "£"),
    "SAR": ("sar", "ر.س"),
}

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

DATE_PATTERNS = (
    ("dmy_slash", re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\b")),
    ("ymd_dash", re.compile(r"\b(\d{4})[/.\-](\d{1,2})[/.\-](\d{1,2})\b")),
    ("d_month_y", re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?\s+(\d{4})\b")),
    ("month_d_y", re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})\b")),
)


@dataclass
class LineItem:
    description: str
    amount: float


@dataclass
class Invoice:
    vendor: str | None = None
    date: str | None = None
    currency: str | None = None
    line_items: list[LineItem] = field(default_factory=list)
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["line_items"] = [asdict(item) for item in self.line_items]
        return data


def find_date(text: str) -> str | None:
    """First plausible date, returned as YYYY-MM-DD."""
    for name, pattern in DATE_PATTERNS:
        for match in pattern.finditer(text):
            try:
                if name == "dmy_slash":
                    day, month, year = (int(part) for part in match.groups())
                elif name == "ymd_dash":
                    year, month, day = (int(part) for part in match.groups())
                elif name == "d_month_y":
                    day = int(match.group(1))
                    month = MONTHS.get(match.group(2)[:3].lower(), 0)
                    year = int(match.group(3))
                else:
                    month = MONTHS.get(match.group(1)[:3].lower(), 0)
                    day = int(match.group(2))
                    year = int(match.group(3))
            except ValueError:
                continue
            if not (1 <= month <= 12 and 1 <= day <= 31 and 1990 <= year <= 2100):
                continue
            return f"{year:04d}-{month:02d}-{day:02d}"
    return None


def find_currency(text: str) -> str | None:
    lowered = text.lower()
    for code, needles in CURRENCIES.items():
        for needle in needles:
            if needle in lowered:
                return code
    return None


def find_total(lines: list[str]) -> tuple[float | None, int]:
    """Last amount on the last line that carries a total keyword."""
    best: tuple[float, int] | None = None
    for index, line in enumerate(lines):
        folded = fold_arabic(line.lower())
        if not any(fold_arabic(keyword) in folded for keyword in TOTAL_KEYWORDS):
            continue
        amounts = re.findall(NUMBER, line)
        values = [parse_amount(value) for value in amounts]
        values = [value for value in values if value is not None]
        if values:
            best = (values[-1], index)
    return (best[0], best[1]) if best else (None, -1)


def find_vendor(lines: list[str]) -> str | None:
    for line in lines[:6]:
        lowered = line.lower()
        for prefix in VENDOR_PREFIXES:
            if lowered.startswith(prefix):
                value = line[len(prefix):].strip(" :-\t")
                if value:
                    return value
    # Otherwise the first line that is not a document title or a bare number.
    for line in lines[:4]:
        lowered = line.lower()
        if not line or re.fullmatch(NUMBER, line):
            continue
        if any(word in lowered for word in ("invoice", "receipt", "فاتورة", "ايصال", "إيصال")):
            continue
        if len(line) >= 3:
            return line
    return None


SKIP_PREFIXES = (
    "date", "currency", "invoice", "receipt", "description", "amount", "qty",
    "subtotal", "tax", "vat", "total", "tel", "phone", "email", "page",
    "التاريخ", "الاجمالي", "الضريبة", "فاتورة", "الكمية",
)
SUBTO_TAL_KEYWORDS = ("subtotal", "sub total", "المجموع الفرعي", "الصافي")
TAX_KEYWORDS = ("tax", "vat", "ضريبة", "الضريبة")


def find_amount_for(lines: list[str], keywords: tuple[str, ...]) -> float | None:
    """Last amount on the last line carrying one of the keywords."""
    value = None
    for line in lines:
        folded = fold_arabic(line.lower())
        if not any(fold_arabic(keyword) in folded for keyword in keywords):
            continue
        amounts = [parse_amount(raw) for raw in re.findall(NUMBER, line)]
        amounts = [amount for amount in amounts if amount is not None]
        if amounts:
            value = amounts[-1]
    return value


def find_line_items(lines: list[str], total_index: int) -> list[LineItem]:
    """Lines that end in an amount and are not the total, subtotal or tax line."""
    items: list[LineItem] = []
    for index, line in enumerate(lines):
        if index == total_index:
            continue
        lowered = fold_arabic(line.lower())
        if any(fold_arabic(keyword) in lowered for keyword in TOTAL_KEYWORDS):
            continue
        if any(fold_arabic(keyword) in lowered for keyword in SUBTO_TAL_KEYWORDS + TAX_KEYWORDS):
            continue
        if lowered.startswith(SKIP_PREFIXES):
            continue
        match = re.search(rf"^(?P<description>.{{3,60}}?)\s+(?P<amount>{NUMBER})\s*$", line)
        if not match:
            continue
        description = match.group("description").strip(" .-")
        if len(description) < 3 or not re.search(r"[A-Za-z\u0600-\u06FF]", description):
            continue
        amount = parse_amount(match.group("amount"))
        if amount is None:
            continue
        items.append(LineItem(description=description, amount=amount))
    return items


def parse_invoice(raw_text: str) -> Invoice:
    text = clean_text(raw_text)
    lines = [line for line in text.split("\n") if line]
    invoice = Invoice()
    invoice.vendor = find_vendor(lines)
    invoice.date = find_date(text)
    invoice.currency = find_currency(text)
    invoice.total, total_index = find_total(lines)
    invoice.subtotal = find_amount_for(lines, SUBTO_TAL_KEYWORDS)
    invoice.tax = find_amount_for(lines, TAX_KEYWORDS)
    invoice.line_items = find_line_items(lines, total_index)

    if invoice.total is None:
        invoice.warnings.append("no total found")
    if invoice.date is None:
        invoice.warnings.append("no date found")
    if invoice.vendor is None:
        invoice.warnings.append("no vendor found")

    items_sum = round(sum(item.amount for item in invoice.line_items), 2) if invoice.line_items else None
    if items_sum is not None and invoice.subtotal is not None:
        if abs(items_sum - invoice.subtotal) > 0.02:
            invoice.warnings.append(
                f"line items sum to {items_sum:.2f} but subtotal says {invoice.subtotal:.2f}"
            )
    elif items_sum is not None and invoice.total is not None and invoice.tax is None:
        if abs(items_sum - invoice.total) > 0.02:
            invoice.warnings.append(
                f"line items sum to {items_sum:.2f} but total says {invoice.total:.2f}"
            )
    if invoice.subtotal is not None and invoice.tax is not None and invoice.total is not None:
        expected = round(invoice.subtotal + invoice.tax, 2)
        if abs(expected - invoice.total) > 0.02:
            invoice.warnings.append(
                f"subtotal plus tax is {expected:.2f} but total says {invoice.total:.2f}"
            )
    return invoice
