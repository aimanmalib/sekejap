"""The demo numbers in config/sekejap.json must actually produce a sale, on both order kinds, for every measured loop.

scripts/lib/v2math.py mirrors SekejapPool.getAmountOut / price and StopBook.minOut (integer maths, same rounding), so a
config edit that would make the live demo order skip for slippage, or never cross, fails here before any gas is spent.
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from v2math import E18, after_swap, amount_out, demo_order, min_out, price  # noqa: E402

CONFIG = ROOT / "config" / "sekejap.json"


def simulate_loop(r0, r1, orders, fee, stop_loss):
    """Push the price, then sell the demo order as StopBook.sweep would. Returns (reserves, crossed, filled)."""
    o = demo_order(r0, r1, orders, fee, stop_loss)
    r0, r1 = after_swap(r0, r1, o["push_zero_for_one"], o["push_amount"], fee)
    p = price(r0, r1)
    crossed = p <= o["trigger"] if stop_loss else p >= o["trigger"]
    amount = int(orders["demo_amount"])
    filled = amount_out(r0, r1, amount, fee) >= min_out(amount, o["trigger"], orders["default_slippage_bps"])
    if crossed and filled:
        r0, r1 = after_swap(r0, r1, True, amount, fee)
    return r0, r1, crossed, filled


class DemoParams(unittest.TestCase):
    def setUp(self):
        cfg = json.loads(CONFIG.read_text())
        self.pool, self.orders, self.measure = cfg["pool"], cfg["orders"], cfg["measure"]
        self.r0, self.r1 = int(self.pool["initial_reserve0"]), int(self.pool["initial_reserve1"])

    def test_formula_matches_known_v2_value(self):
        # 1 token into a 1000/1000 pool at 0.3 %: 0.996006981039903216 (Uniswap V2 getAmountOut).
        self.assertEqual(amount_out(1000 * E18, 1000 * E18, E18, 30), 996006981039903216)

    def test_demo_stop_loss_crosses_and_fills(self):
        _, _, crossed, filled = simulate_loop(self.r0, self.r1, self.orders, self.pool["fee_bps"], True)
        self.assertTrue(crossed, "demo push must cross the stop")
        self.assertTrue(filled, "demo order would be skipped for slippage")

    def test_demo_take_profit_crosses_and_fills(self):
        _, _, crossed, filled = simulate_loop(self.r0, self.r1, self.orders, self.pool["fee_bps"], False)
        self.assertTrue(crossed, "demo push must cross the take-profit")
        self.assertTrue(filled, "demo take-profit would be skipped for slippage")

    def test_every_measured_loop_fills(self):
        # measure.py alternates stop-loss and take-profit so the price oscillates instead of drifting away.
        r0, r1 = self.r0, self.r1
        for i in range(int(self.measure["loops"])):
            r0, r1, crossed, filled = simulate_loop(r0, r1, self.orders, self.pool["fee_bps"], i % 2 == 0)
            self.assertTrue(crossed and filled, f"loop {i} would not sell")

    def test_push_goes_past_the_stop(self):
        self.assertGreater(self.orders["demo_push_bps"], self.orders["demo_stop_offset_bps"])


if __name__ == "__main__":
    unittest.main()
