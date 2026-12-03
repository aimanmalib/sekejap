#!/usr/bin/env python3
"""Refreshes the generated regions of README.md (measured latency, deployed contracts, full-loop hashes, why Omni)
from docs/hantar/readme.blocks.md, config, deployments/ and the latency evidence. `--check` writes nothing and exits 1
while any value is still pending or README.md is out of date."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from buidltext import pending_lines  # noqa: E402
from common import ROOT, load_config  # noqa: E402
from evidence import gather  # noqa: E402
from readmeblocks import fill  # noqa: E402


def build(cfg, root=ROOT):
    rd = cfg["readme"]
    template = (root / rd["template"]).read_text(encoding="utf-8")
    return fill((root / rd["out"]).read_text(encoding="utf-8"), template, gather(cfg, root))


def main(argv=None, root=ROOT, out=print):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="exit 1 if anything is pending or README.md is stale")
    args = ap.parse_args(argv)
    cfg = load_config(root / "config" / "sekejap.json")
    path = root / cfg["readme"]["out"]
    text = build(cfg, root)
    left = pending_lines(text, cfg)
    if args.check:
        stale = path.read_text(encoding="utf-8") != text
        for ln in left:
            out(f"pending: {ln.strip()}")
        if stale:
            out(f"stale: {path.relative_to(root)} differs from its blocks; run scripts/readme.py")
        return 1 if left or stale else 0
    path.write_text(text, encoding="utf-8")
    out(f"readme: refreshed {path.relative_to(root)} ({len(left)} line(s) still pending)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
