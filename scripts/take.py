#!/usr/bin/env python3
"""Record the demo film's take: one live loop (scripts/loop.py's), every printed line stamped with the second it
appeared, written to the take file named in config (video.take). The film replays it at 1x with its UTC clock."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import ROOT, load_config  # noqa: E402
from legs import complete, legs  # noqa: E402
from live import connect  # noqa: E402
from takelog import TakeLog  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--take-profit", action="store_true", help="take-profit order, price pushed up")
    a = ap.parse_args(argv)
    cfg = load_config()
    command = "python3 scripts/take.py" + (" --take-profit" if a.take_profit else "")
    _, loop = connect()
    loop.approvals()
    log = TakeLog()
    log(f"$ {command}")
    rec = loop.run(stop_loss=not a.take_profit, log=log)
    ok = complete(rec)
    if ok:
        rec["legs"] = legs(rec)
        b = rec["legs"]["block_ms"]
        log(f"  sold. swap -> callback: {b['origin_to_callback'] / 1000:.1f} s by block time")
    out = ROOT / cfg["video"]["take"]
    out.write_text(json.dumps(log.record(command, rec), indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
