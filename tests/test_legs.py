"""Latency statistics on known numbers, and the Markdown report computed from the raw loop records."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from common import load_config  # noqa: E402
from legs import legs, percentile, summarise, summary  # noqa: E402
from report import fmt_ms, render  # noqa: E402


def loop(i, origin_ts, rvm_ts, cb_ts, wall_total, result="executed"):
    tx = lambda c: "0x" + c * 64  # noqa: E731
    sent = 1_000_000 * i
    return {"kind": "stop-loss", "order_id": i, "sent_ms": sent,
            "origin": {"tx": tx("1"), "block": 1, "block_ts": origin_ts, "seen_ms": sent + 300},
            "rvm": {"tx": tx("2"), "block": 2, "block_ts": rvm_ts, "seen_ms": sent + 900},
            "callback": {"tx": tx("3"), "block": 3, "block_ts": cb_ts, "seen_ms": sent + wall_total, "result": result}}


class Percentiles(unittest.TestCase):
    def test_nearest_rank_on_one_to_twenty(self):
        values = list(range(20, 0, -1))
        self.assertEqual(percentile(values, 50), 10)
        self.assertEqual(percentile(values, 95), 19)
        self.assertEqual(percentile(values, 100), 20)
        self.assertEqual(summary(values, [50, 95]), {"n": 20, "min": 1, "max": 20, "p50": 10, "p95": 19})

    def test_small_samples(self):
        self.assertEqual(percentile([7], 95), 7)
        self.assertEqual(percentile([3, 1], 50), 1)
        with self.assertRaises(ValueError):
            percentile([], 50)


class Legs(unittest.TestCase):
    def test_block_and_wall_legs(self):
        d = legs(loop(1, 100, 101, 103, 3500))
        self.assertEqual(d["block_ms"], {"origin_to_rvm": 1000, "rvm_to_callback": 2000, "origin_to_callback": 3000})
        self.assertEqual(d["wall_ms"], {"send_to_origin": 300, "origin_to_rvm": 600, "rvm_to_callback": 2600,
                                        "send_to_callback": 3500})

    def test_summary_skips_incomplete_and_skipped_loops(self):
        loops = [loop(i, 100, 101, 100 + i, 1000 * i) for i in range(1, 11)]
        loops.append(loop(11, 100, 101, 102, 2000, result="skipped"))
        loops.append(dict(loop(12, 100, 101, 102, 2000), callback=None))
        s = summarise(loops, [50, 95])
        self.assertEqual((s["loops"], s["complete"], s["incomplete"]), (12, 10, 2))
        self.assertEqual(s["block_ms"]["origin_to_callback"]["p50"], 5000)
        self.assertEqual(s["block_ms"]["origin_to_callback"]["p95"], 10000)
        self.assertEqual(s["wall_ms"]["send_to_callback"]["max"], 10000)


class Report(unittest.TestCase):
    def test_every_figure_comes_from_the_records(self):
        cfg = load_config()
        loops = [loop(i, 100, 101, 100 + i, 1000 * i) for i in range(1, 5)] + [dict(loop(5, 1, 2, 3, 4), rvm=None)]
        ev = {"generated_at": "2026-12-03 00:00:00 UTC", "loops": loops,
              "summary": summarise(loops, cfg["measure"]["percentiles"])}
        md = render(ev, cfg)
        self.assertIn("complete (order sold by the callback): **4**", md)
        self.assertIn("| Full loop: swap → callback | 1.0 s | 2.0 s | 4.0 s | 4.0 s |", md)
        self.assertNotIn("clock offset", md)
        self.assertIn(cfg["chains"]["lasna"]["explorer_tx"] + "0x" + "2" * 64, md)
        self.assertIn("incomplete (seen: origin, callback)", md)

    def test_negative_cross_chain_leg_is_called_clock_offset(self):
        cfg = load_config()
        loops = [loop(1, 100, 98, 101, 3000), loop(2, 100, 100, 101, 3000)]
        md = render({"generated_at": "x", "loops": loops, "summary": summarise(loops, cfg["measure"]["percentiles"])}, cfg)
        self.assertIn("| Base Sepolia swap → Lasna reactive tx | -2.0 s |", md)
        self.assertIn("up to 2.0 s *before*", md)
        self.assertNotIn("public Lasna RPC", md)
        late = dict(loop(3, 100, 101, 102, 3000))
        late["rvm"] = dict(late["rvm"], seen_ms=late["callback"]["seen_ms"] + 500)
        md = render({"generated_at": "x", "loops": loops + [late],
                     "summary": summarise(loops + [late], cfg["measure"]["percentiles"])}, cfg)
        self.assertIn("In 1 of 3 loops the public Lasna RPC", md)

    def test_no_complete_loop(self):
        cfg = load_config()
        ev = {"generated_at": "x", "loops": [], "summary": summarise([], [50])}
        self.assertIn("No complete loop yet.", render(ev, cfg))

    def test_fmt(self):
        self.assertEqual((fmt_ms(850), fmt_ms(1250)), ("850 ms", "1.2 s"))


if __name__ == "__main__":
    unittest.main()
