from parse import parse_invoice

ENGLISH_INVOICE = """INVOICE
Nile Office Supplies
Date: 04/03/2026
Currency: EGP

Description Amount
A4 paper ream 140.00
Toner cartridge 980.00
Subtotal 1120.00
VAT 14% 156.80
TOTAL 1276.80 EGP
"""

ARABIC_KEYWORDS_WESTERN_DIGITS = """فاتورة
Delta Hardware Co
التاريخ: 12/11/2025
Description Amount
Stapler heavy duty 180.00
Whiteboard marker pack 96.00
المجموع الفرعي 276.00
ضريبة 38.64
الإجمالي 314.64 EGP
"""


def test_english_invoice():
    invoice = parse_invoice(ENGLISH_INVOICE)
    assert invoice.vendor == "Nile Office Supplies"
    assert invoice.date == "2026-03-04"
    assert invoice.currency == "EGP"
    assert invoice.total == 1276.80
    assert invoice.subtotal == 1120.00
    assert invoice.tax == 156.80
    assert [item.description for item in invoice.line_items] == ["A4 paper ream", "Toner cartridge"]
    assert invoice.warnings == []


def test_arabic_keywords_with_western_digits():
    invoice = parse_invoice(ARABIC_KEYWORDS_WESTERN_DIGITS)
    assert invoice.vendor == "Delta Hardware Co"
    assert invoice.date == "2025-11-12"
    assert invoice.total == 314.64
    assert len(invoice.line_items) == 2


def test_mismatched_total_is_flagged():
    text = ENGLISH_INVOICE.replace("TOTAL 1276.80 EGP", "TOTAL 999.00 EGP")
    invoice = parse_invoice(text)
    assert invoice.total == 999.00
    assert any("subtotal plus tax" in warning for warning in invoice.warnings)


def test_missing_fields_are_reported():
    invoice = parse_invoice("Some note with no invoice content at all")
    assert invoice.total is None
    assert "no total found" in invoice.warnings
    assert "no date found" in invoice.warnings


def test_iso_and_month_name_dates():
    assert parse_invoice("TOTAL 10.00\nDate: 2026-01-31").date == "2026-01-31"
    assert parse_invoice("TOTAL 10.00\nDate: 31 Jan 2026").date == "2026-01-31"
    assert parse_invoice("TOTAL 10.00\nDate: Jan 31, 2026").date == "2026-01-31"
