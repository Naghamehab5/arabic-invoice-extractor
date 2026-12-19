from fastapi.testclient import TestClient

from main import create_app

TEXT = """INVOICE
Cairo Print House
Date: 17/09/2025
Currency: USD
Filter papers 33.46
TOTAL 33.46 USD
"""


def test_extract_from_text():
    client = TestClient(create_app())
    response = client.post("/extract", data={"text": TEXT})
    assert response.status_code == 200
    invoice = response.json()["invoice"]
    assert invoice["vendor"] == "Cairo Print House"
    assert invoice["total"] == 33.46
    assert invoice["date"] == "2025-09-17"


def test_empty_request_is_rejected():
    client = TestClient(create_app())
    assert client.post("/extract", data={}).status_code == 400


def test_extract_from_image():
    from pathlib import Path

    sample = Path(__file__).resolve().parent / "invoice_000.png"
    if not sample.exists():
        return
    client = TestClient(create_app())
    with sample.open("rb") as handle:
        response = client.post("/extract", files={"file": ("invoice.png", handle.read(), "image/png")})
    if response.status_code == 503:
        return  # Tesseract not installed on this machine
    assert response.status_code == 200
    assert response.json()["invoice"]["total"] is not None
