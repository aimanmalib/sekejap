"""The live demo loop against fixture chains: order id from the receipt, the Lasna tx joined by the origin tx hash,
the callback joined by the order id, both legs polled together, and an honest 'incomplete' on timeout."""

import copy
import itertools
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from common import load_config  # noqa: E402
from demo import Loop, LoopError, order_id  # noqa: E402
from legs import complete, legs  # noqa: E402
from watch import Chain  # noqa: E402

from tests.fakechain import FakeClient, FakeFoundry, fixture  # noqa: E402


def make_loop(fx, cfg):
    a = fx["addresses"]
    reads = {(a["pool"], "reserve0()(uint112)"): cfg["pool"]["initial_reserve0"],
             (a["pool"], "reserve1()(uint112)"): cfg["pool"]["initial_reserve1"]}
    f = FakeFoundry(reads, [fx["place_receipt"], fx["push_receipt"]])
    base = Chain(FakeClient(fx["base"]), cfg["chains"]["base-sepolia"])
    lasna = Chain(FakeClient(fx["lasna"]), cfg["chains"]["lasna"])
    ticks = itertools.count(1_764_730_000_000, 100)
    return f, Loop(f, cfg, base, lasna, "rpc", a, "0x" + "e" * 40, clock=lambda: next(ticks), sleep=lambda s: None)


class LiveLoop(unittest.TestCase):
    def setUp(self):
        self.fx, self.cfg = fixture("loop.json"), load_config()

    def test_full_loop_is_joined_and_timed(self):
        f, loop = make_loop(self.fx, self.cfg)
        rec = loop.run(stop_loss=True, log=lambda *_: None)
        self.assertTrue(complete(rec))
        self.assertEqual(rec["order_id"], 7)
        self.assertEqual(rec["rvm"]["tx"], "0x" + "33" * 32)
        self.assertEqual(rec["callback"]["tx"], "0x" + "44" * 32, "the callback for order 8 must not be taken")
        self.assertEqual(legs(rec)["block_ms"], {"origin_to_rvm": 1000, "rvm_to_callback": 2000,
                                                 "origin_to_callback": 3000})
        # place, then the price push selling token0 (stop-loss pushes the price down).
        (_, place_sig, place_args, _), (_, push_sig, push_args, _) = f.sent
        self.assertTrue(place_sig.startswith("place(") and place_args[1] == 0)
        self.assertTrue(push_sig.startswith("swap(") and push_args[0] == "true")
        self.assertGreater(rec["callback"]["seen_ms"], rec["rvm"]["seen_ms"])

    def test_each_leg_is_logged_when_seen(self):
        # The film's take replays these lines at the second they were printed.
        _, loop = make_loop(self.fx, self.cfg)
        said = []
        loop.run(stop_loss=True, log=said.append)
        heads = [s.strip().split(":")[0] for s in said]
        self.assertEqual(heads[:4], ["placed stop-loss order 7", "stop-loss order 7", "Lasna reacted",
                                     "callback landed on Base Sepolia"])

    def test_take_profit_pushes_the_other_way(self):
        f, loop = make_loop(self.fx, self.cfg)
        rec = loop.run(stop_loss=False, log=lambda *_: None)
        self.assertEqual(rec["kind"], "take-profit")
        self.assertEqual(f.sent[0][2][1], 1)
        self.assertEqual(f.sent[1][2][0], "false")

    def test_timeout_leaves_an_incomplete_record(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["measure"]["callback_timeout_s"] = 0
        _, loop = make_loop(self.fx, cfg)
        rec = loop.run(stop_loss=True, log=lambda *_: None)
        self.assertFalse(complete(rec))
        self.assertIsNone(rec["callback"])

    def test_order_id_requires_the_books_own_log(self):
        receipt = copy.deepcopy(self.fx["place_receipt"])
        receipt["logs"][0]["address"] = "0x" + "9" * 40
        with self.assertRaises(LoopError):
            order_id(receipt, self.fx["addresses"]["book"], self.cfg["topics"][
                "OrderPlaced(uint256,address,bool,uint8,uint256,uint256,uint16)"])

    def test_log_scans_stay_inside_the_rpc_block_window(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["chains"]["base-sepolia"]["get_logs_max_blocks"] = 4
        client = FakeClient({"tips": [131], "block_ts": {}, "logs": self.fx["base"]["logs"]})
        Chain(client, cfg["chains"]["base-sepolia"]).logs("0x" + "c" * 40, [None], 110, 131)
        spans = [int(p[0]["toBlock"], 16) - int(p[0]["fromBlock"], 16) + 1 for m, p in client.calls if m == "eth_getLogs"]
        self.assertEqual(sum(spans), 22)
        self.assertLessEqual(max(spans), 4)


if __name__ == "__main__":
    unittest.main()
