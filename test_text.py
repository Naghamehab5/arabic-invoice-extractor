from text import clean_text, parse_amount


def test_parse_amount_formats():
    assert parse_amount("1,234.50") == 1234.50
    assert parse_amount("EGP 89.99") == 89.99
    assert parse_amount("1 234") == 1234.0
    assert parse_amount("89,90") == 89.90
    assert parse_amount("") is None
    assert parse_amount("n/a") is None


def test_clean_text_collapses_spaces_and_zero_width():
    raw = "INVOICE\r\n\r\n  Total   \u200f 120.00  \n"
    assert clean_text(raw) == "INVOICE\n\nTotal 120.00"
