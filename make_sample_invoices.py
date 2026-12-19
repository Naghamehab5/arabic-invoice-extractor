"""Generate synthetic invoice images with known fields, for the demo and the evaluation.

    python make_sample_invoices.py                       # 6 demo invoices
    python make_sample_invoices.py --count 60 --out /tmp/invoices

Every image is drawn from scratch, so the ground truth is exact. The text is
English because Tesseract's English data is what the extractor targets; the
parser also recognises Arabic keywords (see tests/test_parse.py).
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import io

from PIL import Image, ImageDraw, ImageFilter, ImageFont

VENDORS = [
    "Nile Office Supplies",
    "Cairo Print House",
    "Delta Hardware Co",
    "Zamalek Pharmacy",
    "Alexandria Paper Trading",
    "Giza Electronics",
    "Nour Stationery",
    "Maadi Coffee Roasters",
]

ITEMS = [
    ("A4 paper ream", 65.00, 140.00),
    ("Toner cartridge", 420.00, 980.00),
    ("Blue ballpoint pen box", 38.50, 90.00),
    ("Stapler heavy duty", 75.00, 180.00),
    ("Whiteboard marker pack", 44.00, 96.00),
    ("Printer service visit", 150.00, 350.00),
    ("Envelopes pack of 50", 22.75, 60.00),
    ("Desk organiser", 130.00, 275.00),
    ("Coffee beans 1kg", 240.00, 480.00),
    ("Filter papers", 18.00, 45.00),
]

CURRENCIES = {"EGP": "EGP", "USD": "USD"}


def font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def degrade(image: Image.Image, rng: random.Random) -> Image.Image:
    """Make the render look like a scan or a phone photo rather than a clean canvas.

    Without this the extractor scores 100%, which says more about the generator
    than about the OCR. A small rotation, sensor noise and a JPEG round trip put
    the images in a range where the numbers mean something.
    """
    image = image.rotate(rng.uniform(-1.4, 1.4), resample=Image.BICUBIC, fillcolor="white")
    noise = Image.effect_noise(image.size, rng.uniform(10, 18)).convert("L")
    image = Image.blend(image.convert("RGB"), Image.merge("RGB", (noise, noise, noise)), alpha=0.06)
    image = image.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.2, 0.6)))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=rng.randint(55, 80))
    buffer.seek(0)
    return Image.open(buffer).convert("RGB")


def draw_invoice(path: Path, rng: random.Random) -> dict:
    vendor = rng.choice(VENDORS)
    currency = rng.choice(list(CURRENCIES))
    day = rng.randint(1, 28)
    month = rng.randint(1, 12)
    year = rng.choice([2025, 2026])
    date_style = rng.choice(["dmy", "iso", "dmy"])

    chosen = rng.sample(ITEMS, k=rng.randint(2, 4))
    items = []
    for description, low, high in chosen:
        amount = round(rng.uniform(low, high), 2)
        items.append((description, amount))
    subtotal = round(sum(amount for _, amount in items), 2)
    tax = round(subtotal * 0.14, 2)
    total = round(subtotal + tax, 2)

    if date_style == "iso":
        date_text = f"{year:04d}-{month:02d}-{day:02d}"
    else:
        date_text = f"{day:02d}/{month:02d}/{year:04d}"
    date_iso = f"{year:04d}-{month:02d}-{day:02d}"

    lines = [
        ("INVOICE", 34),
        (vendor, 24),
        (f"Date: {date_text}", 22),
        (f"Currency: {currency}", 22),
        ("", 10),
        ("Description                       Amount", 20),
    ]
    for description, amount in items:
        lines.append((f"{description:<32}{amount:>8.2f}", 20))
    lines.append(("", 10))
    lines.append((f"{'Subtotal':<32}{subtotal:>8.2f}", 20))
    lines.append((f"{'VAT 14%':<32}{tax:>8.2f}", 20))
    lines.append((f"{'TOTAL':<32}{total:>8.2f} {currency}", 24))

    padding, gap = 30, 10
    height = padding * 2 + sum(size + gap for _, size in lines)
    image = Image.new("RGB", (620, height), "white")
    draw = ImageDraw.Draw(image)
    y = padding
    for text, size in lines:
        if text:
            draw.text((padding, y), text, fill="black", font=font(size))
        y += size + gap
    path.parent.mkdir(parents=True, exist_ok=True)
    image = degrade(image, rng)
    image.save(path)

    return {
        "file": path.name,
        "vendor": vendor,
        "date": date_iso,
        "currency": currency,
        "total": total,
        "line_items": [{"description": description, "amount": amount} for description, amount in items],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=".")
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    out_dir = Path(args.out)
    images_dir = out_dir
    rng = random.Random(args.seed)
    records = [draw_invoice(images_dir / f"invoice_{index:03d}.png", rng) for index in range(args.count)]
    (out_dir / "ground_truth.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"wrote {len(records)} invoices to {images_dir} and {out_dir / 'ground_truth.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
