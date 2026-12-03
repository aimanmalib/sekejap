#!/usr/bin/env python3
"""Runs n live loops (config measure.loops; stop-loss and take-profit alternate so the price oscillates) and writes
docs/evidence/latency.json after every loop, then docs/evidence/latency.md. `--report` only re-renders the Markdown."""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import ROOT, load_config, write_json  # noqa: E402
from legs import summarise  # noqa: E402
from report import render  # noqa: E402


def finish(evidence, cfg, json_path, md_path):
    evidence["summary"] = summarise(evidence["loops"], cfg["measure"]["percentiles"])
    write_json(json_path, evidence)
    md_path.write_text(render(evidence, cfg), encoding="utf-8")


def main(argv=None):
    cfg = load_config()
    m = cfg["measure"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-n", type=int, default=int(m["loops"]), help=f"loops to run (default {m['loops']})")
    ap.add_argument("--report", action="store_true", help="re-render latency.md from latency.json; no network")
    a = ap.parse_args(argv)
    json_path, md_path = ROOT / m["evidence_json"], ROOT / m["evidence_md"]
    if a.report:
        finish(json.loads(json_path.read_text(encoding="utf-8")), cfg, json_path, md_path)
        print(f"measure: rendered {md_path.relative_to(ROOT)}")
        return 0
    from live import connect

    cfg, loop = connect()
    evidence = {"generated_at": "", "addresses": loop.a, "loops": []}
    loop.approvals()
    for i in range(a.n):
        print(f"loop {i + 1}/{a.n}")
        evidence["loops"].append(loop.run(stop_loss=i % 2 == 0))
        evidence["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        finish(evidence, cfg, json_path, md_path)
    s = evidence["summary"]
    print(f"measure: {s['complete']}/{s['loops']} complete; {md_path.relative_to(ROOT)}")
    return 0 if s["complete"] >= int(m["min_loops"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
