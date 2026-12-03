#!/usr/bin/env python3
"""One demo loop on the live deployment: place a stop-loss (or --take-profit), push the pool price across it, and
print the three transactions of the loop (origin swap, Lasna reactive tx, Base Sepolia callback) with timings."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from legs import complete, legs  # noqa: E402
from live import connect  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--take-profit", action="store_true", help="take-profit order, price pushed up")
    a = ap.parse_args(argv)
    _, loop = connect()
    loop.approvals()
    rec = loop.run(stop_loss=not a.take_profit)
    if complete(rec):
        rec["legs"] = legs(rec)
    print(json.dumps(rec, indent=2))
    return 0 if complete(rec) else 1


if __name__ == "__main__":
    raise SystemExit(main())
