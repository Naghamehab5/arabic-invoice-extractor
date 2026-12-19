"""Field-level accuracy of the extractor on a folder of invoices with ground truth.

    python make_sample_invoices.py --count 60 --out /tmp/invoices
    python eval.py --data /tmp/invoices

Each field is scored as an exact match: the vendor string, the ISO date, the total
to the cent, and the number of line items. Anything else is a miss.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from ocr import file_to_text
from parse import parse_invoice

ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=str(ROOT))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    data_dir = Path(args.data)
    records = json.loads((data_dir / "ground_truth.json").read_text())
    if args.limit:
        records = records[: args.limit]

    scores = {"vendor": 0, "date": 0, "total": 0, "line_items": 0}
    timings: list[float] = []
    warnings_count = 0
    misses: list[str] = []

    for record in records:
        started = time.perf_counter()
        text = file_to_text(data_dir / record["file"])
        invoice = parse_invoice(text)
        timings.append((time.perf_counter() - started) * 1000)

        if (invoice.vendor or "").strip().lower() == record["vendor"].strip().lower():
            scores["vendor"] += 1
        else:
            misses.append(f"{record['file']}: vendor {invoice.vendor!r} != {record['vendor']!r}")
        if invoice.date == record["date"]:
            scores["date"] += 1
        else:
            misses.append(f"{record['file']}: date {invoice.date!r} != {record['date']!r}")
        if invoice.total is not None and abs(invoice.total - record["total"]) <= 0.01:
            scores["total"] += 1
        else:
            misses.append(f"{record['file']}: total {invoice.total!r} != {record['total']!r}")
        if len(invoice.line_items) == len(record["line_items"]):
            scores["line_items"] += 1
        else:
            misses.append(
                f"{record['file']}: {len(invoice.line_items)} line items != {len(record['line_items'])}"
            )
        if invoice.warnings:
            warnings_count += 1

    total = len(records)
    print(f"invoices            {total}")
    for field, hits in scores.items():
        print(f"{field:<19} {hits / total:.1%}  ({hits}/{total})")
    print(f"clean, no warnings  {total - warnings_count}/{total}")
    print(f"mean time/invoice   {statistics.mean(timings):.0f} ms")
    print(f"median time         {statistics.median(timings):.0f} ms")
    if misses:
        print("\nfirst misses:")
        for line in misses[:10]:
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
