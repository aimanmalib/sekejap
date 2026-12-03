#!/usr/bin/env python3
"""Writes the card pages (docs/media/cards/<name>.html) from config + evidence, renders each at its exact size with
Playwright Chromium, and records what was rendered from what in the cards record (sha256 of page, theme, logo,
image; source commit). `--pages` writes the HTML only (no browser). Needs Python Playwright for the render step."""

import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from cards import page  # noqa: E402
from common import ROOT, load_config, write_json  # noqa: E402


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_pages(cfg):
    cc = cfg["cards"]
    out = ROOT / cc["dir"]
    out.mkdir(parents=True, exist_ok=True)
    pages = {}
    for size in cc["sizes"]:
        path = out / f"{size['name']}.html"
        path.write_text(page(cfg, ROOT, size, out), encoding="utf-8")
        pages[size["name"]] = path
    return pages


def render(cfg, pages):
    from playwright.sync_api import sync_playwright
    cc = cfg["cards"]
    images = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size in cc["sizes"]:
            ctx = browser.new_context(viewport={"width": size["width"], "height": size["height"]},
                                      device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto(pages[size["name"]].as_uri())
            pg.evaluate("document.fonts.ready")
            ext = "jpg" if size["type"] == "jpeg" else "png"
            img = ROOT / cc["dir"] / f"{size['name']}.{ext}"
            opts = {"quality": size["quality"]} if size["type"] == "jpeg" else {}
            pg.screenshot(path=str(img), type=size["type"], **opts)
            images[size["name"]] = img
            ctx.close()
        browser.close()
    return images


def main():
    cfg = load_config()
    cc = cfg["cards"]
    pages = write_pages(cfg)
    if "--pages" in sys.argv:
        return
    images = render(cfg, pages)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True).stdout.strip()
    inputs = {p: sha256(ROOT / p) for p in (cc["theme"], "brand/logo.svg", cfg["measure"]["evidence_json"])}
    record = {"_about": "Written by scripts/cards.py. tests/test_cards.py compares every sha256 with the files now.",
              "from_commit": commit, "inputs": inputs, "cards": {}}
    for size in cc["sizes"]:
        name, img = size["name"], images[size["name"]]
        record["cards"][name] = {"page": str(pages[name].relative_to(ROOT)), "sha256_page": sha256(pages[name]),
                                 "image": str(img.relative_to(ROOT)), "sha256_image": sha256(img),
                                 "bytes": img.stat().st_size, "width": size["width"], "height": size["height"]}
        print(f"{img.relative_to(ROOT)}: {size['width']}x{size['height']}, {img.stat().st_size} bytes")
    write_json(ROOT / cc["record"], record)


if __name__ == "__main__":
    main()
