#!/usr/bin/env python3
"""Screenshots the three explorer pages of the film's take (the swap and the callback on Blockscout, the reactive
transaction on Reactscan) into video/assets/, for the film's explorer scene. Needs Python Playwright + Chromium;
only GET page loads leave the browser. Run after scripts/take.py."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import ROOT, chain_pair, load_config  # noqa: E402

LEGS = (("origin", "dest"), ("rvm", "react"), ("callback", "dest"))


def targets(cfg, take):
    react, dest = chain_pair(cfg)
    chain = {"react": cfg["chains"][react], "dest": cfg["chains"][dest]}
    return [(leg, chain[side]["explorer_tx"] + take["loop"][leg]["tx"]) for leg, side in LEGS]


def main():
    from playwright.sync_api import sync_playwright
    cfg = load_config()
    vc = cfg["video"]
    take = json.loads((ROOT / vc["take"]).read_text(encoding="utf-8"))
    out = ROOT / vc["assets"]
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        for leg, url in targets(cfg, take):
            pg.goto(url, wait_until="networkidle", timeout=60000)
            for text in vc["capture_loading_texts"]:  # explorers that fill the page after load
                pg.wait_for_function("t => !document.body.innerText.includes(t)", arg=text, timeout=90000)
            pg.wait_for_timeout(vc["capture_settle_ms"])
            pg.screenshot(path=str(out / f"{leg}.png"))
            print(f"{leg}: {url}")
        b.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
