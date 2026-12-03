#!/usr/bin/env python3
"""Writes docs/hantar/BUIDL.md (the DoraHacks form text) from its template, config, deployments/ and the latency
evidence. `--check` writes nothing and exits 1 while any value is still pending (no deployment, no measured loop,
no video link) or BUIDL.md is out of date."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from buidltext import pending_lines, render, values  # noqa: E402
from common import ROOT, load_config  # noqa: E402


def _json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build(cfg, root=ROOT):
    sub = cfg["submission"]
    dep_dir = root / sub["deployments_dir"]
    deployments = {n: d for n in cfg["chains"] if (d := _json(dep_dir / f"{n}.json"))}
    evidence = _json(root / cfg["measure"]["evidence_json"])
    template = (root / sub["template"]).read_text(encoding="utf-8")
    return render(template, values(cfg, deployments, evidence))


def main(argv=None, root=ROOT, out=print):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="exit 1 if anything is pending or BUIDL.md is stale")
    args = ap.parse_args(argv)
    cfg = load_config(root / "config" / "sekejap.json")
    text, path = build(cfg, root), root / cfg["submission"]["out"]
    left = pending_lines(text, cfg)
    if args.check:
        stale = not path.exists() or path.read_text(encoding="utf-8") != text
        for ln in left:
            out(f"pending: {ln.strip()}")
        if stale:
            out(f"stale: {path.relative_to(root)} differs from the template; run scripts/buidl.py")
        return 1 if left or stale else 0
    path.write_text(text, encoding="utf-8")
    out(f"buidl: wrote {path.relative_to(root)} ({len(left)} line(s) still pending)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
