"""The demo numbers in config/sekejap.json must actually produce a sale.

Mirrors SekejapPool.getAmountOut / price and StopBook.minOut (integer maths, same rounding) so a config edit that
would make the live demo order skip for slippage, or never cross, fails here before any gas is spent.
"""

import json
import unittest
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config" / "sekejap.json"
E18 = 10**18


def amount_out(r_in, r_out, amount_in, fee_bps):
    with_fee = amount_in * (10_000 - fee_bps)
    return with_fee * r_out // (r_in * 10_000 + with_fee)


def price(r_in, r_out):
    return r_out * E18 // r_in


def min_out(amount_in, trigger, slippage_bps):
    return amount_in * trigger * (10_000 - slippage_bps) // (E18 * 10_000)


def push_for(r0, r1, push_bps, fee_bps):
    """Smallest token0 sale (1-token steps of a binary search) that moves the token0 price down by push_bps."""
    target = price(r0, r1) * (10_000 - push_bps) // 10_000
    lo, hi = 0, r0
    while hi - lo > E18:
        mid = (lo + hi) // 2
        out = amount_out(r0, r1, mid, fee_bps)
        if price(r0 + mid, r1 - out) <= target:
            hi = mid
        else:
            lo = mid
    return hi


class DemoParams(unittest.TestCase):
    def setUp(self):
        cfg = json.loads(CONFIG.read_text())
        self.pool, self.orders = cfg["pool"], cfg["orders"]

    def test_formula_matches_known_v2_value(self):
        # 1 token into a 1000/1000 pool at 0.3 %: 0.996006981039903216 (Uniswap V2 getAmountOut).
        self.assertEqual(amount_out(1000 * E18, 1000 * E18, E18, 30), 996006981039903216)

    def test_demo_stop_loss_crosses_and_fills(self):
        r0, r1 = int(self.pool["initial_reserve0"]), int(self.pool["initial_reserve1"])
        fee = self.pool["fee_bps"]
        amount = int(self.orders["demo_amount"])
        trigger = price(r0, r1) * (10_000 - self.orders["demo_stop_offset_bps"]) // 10_000
        push = push_for(r0, r1, self.orders["demo_push_bps"], fee)
        out = amount_out(r0, r1, push, fee)
        r0, r1 = r0 + push, r1 - out
        self.assertLessEqual(price(r0, r1), trigger, "demo push must cross the stop")
        sold = amount_out(r0, r1, amount, fee)
        self.assertGreaterEqual(sold, min_out(amount, trigger, self.orders["default_slippage_bps"]),
                                "demo order would be skipped for slippage")

    def test_push_goes_past_the_stop(self):
        self.assertGreater(self.orders["demo_push_bps"], self.orders["demo_stop_offset_bps"])


if __name__ == "__main__":
    unittest.main()
