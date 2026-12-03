"""On-screen film data: bars add up to the measured full loop and never go negative, the take keeps its stamps,
contract lines are cut from the real source, and every {{placeholder}} the film template uses has a value."""

import itertools
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

import filmdata  # noqa: E402
from legs import legs  # noqa: E402
from takelog import TakeLog  # noqa: E402


def point(tx, ts, seen):
    return {"tx": "0x" + tx * 64, "block": 10, "block_ts": ts, "seen_ms": seen}


def loop(rvm_seen, cb_seen):
    return {"sent_ms": 1000, "origin": point("1", 100, 3000), "rvm": point("2", 100, rvm_seen),
            "callback": point("3", 101, cb_seen) | {"result": "executed"}}


class Bars(unittest.TestCase):
    def test_parts_add_up_to_send_to_callback(self):
        lp = loop(5000, 6500)
        (b,) = filmdata.bars({"loops": [lp]})
        self.assertEqual(b, [2000, 2000, 1500])
        self.assertEqual(sum(b), legs(lp)["wall_ms"]["send_to_callback"])

    def test_callback_seen_before_lasna_log_gives_no_negative_part(self):
        (b,) = filmdata.bars({"loops": [loop(7000, 6000)]})
        self.assertEqual(b, [2000, 3000, 0])

    def test_incomplete_loops_are_left_out(self):
        lp = loop(5000, 6500)
        lp["callback"]["result"] = "skipped"
        self.assertEqual(filmdata.bars({"loops": [lp]}), [])


class Take(unittest.TestCase):
    def test_log_stamps_seconds_since_start(self):
        ticks = itertools.count(1_796_281_969.0, 2.5)
        log = TakeLog(clock=lambda: next(ticks), echo=lambda s: None)
        log("$ cmd")
        log("  placed " + "0x" + "ab" * 32 + " ")
        rec = log.record("cmd", {"ok": 1})
        self.assertEqual([ln["t"] for ln in rec["lines"]], [2.5, 5.0])
        self.assertTrue(rec["started_utc"].endswith("Z"))
        data = filmdata.take_data(dict(rec, loop={"legs": {"block_ms": {"origin_to_callback": 1000}}}))
        self.assertEqual(data["lines"][1]["text"], "placed 0xababab…ababab")
        self.assertEqual((data["end_t"], data["block_s"]), (5.0, "1.0 s"))


class Code(unittest.TestCase):
    def test_lines_are_numbered_from_the_source(self):
        src = "a\nfunction f() {\n  check(x);\n}\n"
        rows = filmdata.code_lines(src, {"from": "function f", "lines": 5, "highlight": ["check("]})
        self.assertEqual([(r["n"], r["hi"]) for r in rows], [(2, False), (3, True), (4, False)])

    def test_committed_excerpt_highlights_every_check(self):
        cfg = json.loads((ROOT / "config" / "sekejap.json").read_text())
        ex = cfg["video"]["code_excerpt"]
        rows = filmdata.code_lines((ROOT / ex["file"]).read_text(), ex)
        for h in ex["highlight"]:
            self.assertTrue(any(h in r["text"] and r["hi"] for r in rows), h)


class Template(unittest.TestCase):
    def test_every_placeholder_has_a_value(self):
        tmpl = (ROOT / "video" / "index.tmpl").read_text()
        teks = json.loads((ROOT / "video" / "filem.json").read_text())["teks"]
        missing = set(re.findall(r"\{\{(\w+)\}\}", tmpl)) - set(teks) - {"tempoh"}
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
