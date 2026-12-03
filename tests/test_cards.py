"""YouTube thumbnail + GitHub social preview: the committed pages are what the generator writes from today's config
and evidence, the images are the ones the record says were rendered from those pages, at the platform sizes and
under the platform byte limits. Evidence, theme or wording edited without re-rendering turns this red."""

import hashlib
import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from cards import loop_seconds, page  # noqa: E402
from common import load_config  # noqa: E402


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def image_size(path):
    """(width, height) from a PNG IHDR or a JPEG SOF marker, standard library only."""
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    assert data[:2] == b"\xff\xd8", path
    i = 2
    while i < len(data):
        marker, length = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h
        i += 2 + length
    raise AssertionError(f"no SOF marker in {path}")


class Cards(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.cc = self.cfg["cards"]
        self.record = json.loads((ROOT / self.cc["record"]).read_text(encoding="utf-8"))

    def test_pages_are_what_the_generator_writes_now(self):
        out = ROOT / self.cc["dir"]
        for size in self.cc["sizes"]:
            committed = (out / f"{size['name']}.html").read_text(encoding="utf-8")
            self.assertEqual(committed, page(self.cfg, ROOT, size, out), f"{size['name']}: run scripts/cards.py")

    def test_images_match_record_size_and_limits(self):
        self.assertEqual(set(self.record["cards"]), {s["name"] for s in self.cc["sizes"]})
        for size in self.cc["sizes"]:
            rec = self.record["cards"][size["name"]]
            img = ROOT / rec["image"]
            self.assertEqual(sha256(img), rec["sha256_image"], img)
            self.assertEqual(sha256(ROOT / rec["page"]), rec["sha256_page"], "page changed after render")
            self.assertEqual(image_size(img), (size["width"], size["height"]))
            self.assertLessEqual(img.stat().st_size, size["max_bytes"])

    def test_inputs_unchanged_since_render(self):
        for rel, digest in self.record["inputs"].items():
            self.assertEqual(sha256(ROOT / rel), digest, f"{rel} changed after the cards were rendered")

    def test_figures_come_from_evidence(self):
        md = (ROOT / self.cfg["measure"]["evidence_md"]).read_text(encoding="utf-8")
        page_text = (ROOT / self.cc["dir"] / "youtube-thumbnail.html").read_text(encoding="utf-8")
        figure = re.search(r'class="figure">([^<]+)<', page_text).group(1)
        for number in re.findall(r"\d+(?:\.\d+)?", figure):
            self.assertIn(number, md, f"card figure {figure!r}")

    def test_one_tick_per_complete_loop(self):
        evidence = json.loads((ROOT / self.cfg["measure"]["evidence_json"]).read_text(encoding="utf-8"))
        page_text = (ROOT / self.cc["dir"] / "social-preview.html").read_text(encoding="utf-8")
        self.assertEqual(page_text.count('class="loop"'), evidence["summary"]["complete"])

    def test_loop_seconds_from_fixture(self):
        loop = {"sent_ms": 1000, "origin": {"block_ts": 1, "seen_ms": 2000}, "rvm": {"block_ts": 1, "seen_ms": 3000},
                "callback": {"block_ts": 2, "seen_ms": 5500, "result": "executed"}}
        self.assertEqual(loop_seconds({"loops": [loop, {"sent_ms": 1}]}), [4.5])

    def test_ticks_clamp_to_axis(self):
        with tempfile.TemporaryDirectory() as tmp:
            size = dict(self.cc["sizes"][0])
            html = page(self.cfg, ROOT, size, Path(tmp))
        xs = [float(x) for x in re.findall(r'<rect x="([-\d.]+)"[^>]*class="loop"', html)]
        self.assertTrue(xs)
        self.assertTrue(all(-4 <= x <= size["width"] for x in xs))


if __name__ == "__main__":
    unittest.main()
