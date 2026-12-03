"""Shape checks for config/sekejap.json: testnets only, well-formed addresses, thresholds present and sane."""

import json
import re
import unittest
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config" / "sekejap.json"
ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
TESTNET_IDS = {84532, 5318007}


def load():
    return json.loads(CONFIG.read_text())


class ConfigShape(unittest.TestCase):
    def setUp(self):
        self.cfg = load()

    def test_only_testnets(self):
        ids = {c["chain_id"] for c in self.cfg["chains"].values()}
        self.assertTrue(ids <= TESTNET_IDS, ids)
        for c in self.cfg["chains"].values():
            self.assertTrue(c["rpc"].startswith("https://"), c["rpc"])
            self.assertNotIn("mainnet", c["rpc"])

    def test_exactly_one_reactive_chain(self):
        reactive = [k for k, c in self.cfg["chains"].items() if c["reactive"]]
        self.assertEqual(len(reactive), 1)
        self.assertIn("system_contract", self.cfg["chains"][reactive[0]])

    def test_addresses_are_hex(self):
        found = []

        def walk(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    if key in ("address", "callback_proxy", "system_contract", "lreact_faucet"):
                        found.append(value)
                    walk(value)

        walk(self.cfg)
        self.assertGreaterEqual(len(found), 4)
        for addr in found:
            self.assertRegex(addr, ADDRESS)

    def test_topics_are_32_bytes(self):
        for sig, topic in self.cfg["topics"].items():
            self.assertRegex(topic, r"^0x[0-9a-f]{64}$", sig)

    def test_amounts_are_integer_strings(self):
        for section in ("pool", "orders"):
            for key, value in self.cfg[section].items():
                if isinstance(value, str):
                    self.assertTrue(value.isdigit(), (section, key, value))
        self.assertTrue(self.cfg["funding"]["min_deployer_wei"].isdigit())

    def test_measure_thresholds(self):
        m = self.cfg["measure"]
        self.assertGreaterEqual(m["loops"], m["min_loops"])
        self.assertGreaterEqual(m["min_loops"], 10)
        self.assertGreater(m["callback_timeout_s"], 0)
        self.assertTrue(all(0 < p < 100 for p in m["percentiles"]))

    def test_slippage_and_batch_bounds(self):
        o = self.cfg["orders"]
        self.assertTrue(0 < o["default_slippage_bps"] < 10_000)
        self.assertGreaterEqual(o["max_per_sweep"], 1)
        # The reactive contract mirrors at most max_watched orders and batches max_per_sweep per callback.
        self.assertGreaterEqual(o["max_watched"], o["max_per_sweep"])
        self.assertLess(o["max_watched"], 2**32)
        self.assertGreater(o["retry_after_s"], 0)
        self.assertTrue(0 < self.cfg["pool"]["fee_bps"] < 10_000)


if __name__ == "__main__":
    unittest.main()
