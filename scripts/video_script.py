#!/usr/bin/env python3
"""Writes the demo film's script from video/storyboard.json: video/skrip.json and video/filem.json (inputs of the
shared video pipeline) and docs/hantar/SKRIP-VIDEO.md. Figures come from the latency evidence, like BUIDL.md.
`--check` writes nothing and exits 1 while a figure is pending, the timing does not fit, or a file is out of date."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from buidltext import pending_lines  # noqa: E402
from common import ROOT, chain_pair, load_config  # noqa: E402
from evidence import gather  # noqa: E402
from filmdata import film_texts  # noqa: E402
from videotext import check, filem, fill, markdown, skrip  # noqa: E402


def _dump(data):
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def build(cfg, root=ROOT):
    """{path: text} for every file this script owns, plus the storyboard's timing problems."""
    vc = cfg["video"]
    board = json.loads((root / vc["storyboard"]).read_text(encoding="utf-8"))
    filled = fill(board, gather(cfg, root))
    files = {root / vc["skrip"]: _dump(skrip(filled)), root / vc["filem"]: _dump(filem(filled, vc, screen(cfg, root))),
             root / vc["doc"]: markdown(filled)}
    return files, check(filled, vc)


def screen(cfg, root):
    """On-screen data from the take and the measured run; None until both exist (the film cannot be built yet)."""
    vc, paths = cfg["video"], [root / cfg["video"]["take"], root / cfg["measure"]["evidence_json"]]
    if not all(p.exists() for p in paths):
        return None
    take, evidence = (json.loads(p.read_text(encoding="utf-8")) for p in paths)
    ex = vc["code_excerpt"]
    return film_texts(take, evidence, cfg["chains"], chain_pair(cfg),
                      str(Path(vc["assets"]).relative_to(Path(vc["filem"]).parent)),
                      (root / ex["file"]).read_text(encoding="utf-8"), ex)


def main(argv=None, root=ROOT, out=print):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="exit 1 if anything is pending, does not fit, or is stale")
    args = ap.parse_args(argv)
    cfg = load_config(root / "config" / "sekejap.json")
    files, probs = build(cfg, root)
    left = pending_lines(files[root / cfg["video"]["doc"]], cfg)
    for p in probs:
        out(f"timing: {p}")
    if args.check:
        stale = [p for p, text in files.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
        for ln in left:
            out(f"pending: {ln.strip()}")
        for p in stale:
            out(f"stale: {p.relative_to(root)}; run scripts/video_script.py")
        return 1 if left or stale or probs else 0
    if probs:
        return 1
    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    out(f"video_script: wrote {len(files)} files ({len(left)} line(s) still pending)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
