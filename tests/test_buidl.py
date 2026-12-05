"""BUIDL.md draft: every value from config/deployments/evidence, pending marks until they exist, --check gate."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
sys.path.insert(0, str(ROOT / "scripts"))

import buidl as cli  # noqa: E402  (scripts/buidl.py)
import buidltext as lib  # noqa: E402
from common import load_config, write_json  # noqa: E402
from legs import summarise  # noqa: E402
from tests.test_legs import loop  # noqa: E402

sys.path.remove(str(ROOT / "scripts"))

ADDR = {"token0": "0x" + "a" * 40, "pool": "0x" + "b" * 40, "book": "0x" + "c" * 40, "reactive": "0x" + "d" * 40}


def tx(c):
    return "0x" + c * 64


def make_root(cfg, deployments=None, evidence=None):
    root = Path(tempfile.mkdtemp(prefix="sekejap-buidl-"))
    write_json(root / "config" / "sekejap.json", cfg)
    tpl = root / cfg["submission"]["template"]
    tpl.parent.mkdir(parents=True)
    shutil.copy(ROOT / cfg["submission"]["template"], tpl)
    for name, dep in (deployments or {}).items():
        write_json(root / cfg["submission"]["deployments_dir"] / f"{name}.json", dep)
    if evidence:
        write_json(root / cfg["measure"]["evidence_json"], evidence)
    return root


def live_inputs(cfg):
    def rec(a):
        return {"address": a, "kind": "x", "args": []}
    deps = {"base-sepolia": {"chain_id": 84532, "contracts": {k: rec(ADDR[k]) for k in ("token0", "pool", "book")}},
            "lasna": {"chain_id": 5318007, "contracts": {"reactive": rec(ADDR["reactive"])}}}
    loops = [dict(loop(i, 100, 101, 100 + i, 1000 * i), kind="take-profit" if i % 2 else "stop-loss")
             for i in range(1, 6)]
    loops[0]["origin"] = dict(loops[0]["origin"], tx=tx("e"))
    loops[0]["callback"] = dict(loops[0]["callback"], result="skipped")  # not complete: its hash must not appear
    loops[1]["origin"] = dict(loops[1]["origin"], tx=tx("f"))
    ev = {"generated_at": "fixture", "loops": loops, "summary": summarise(loops, cfg["measure"]["percentiles"])}
    return deps, ev


class Pending(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        # "Nothing live" = no video either, whatever the live config holds now.
        self.cfg["submission"]["video_url"] = ""
        self.cfg["submission"]["video_seconds"] = None
        self.cfg["submission"]["youtube_url"] = ""
        self.root = make_root(self.cfg)
        self.addCleanup(shutil.rmtree, self.root)

    def test_nothing_live_gives_marks_not_numbers(self):
        text = cli.build(self.cfg, self.root)
        self.assertNotIn("{{", text)
        self.assertIn("⟨pending: scripts/measure.py has not run⟩", text)
        self.assertIn("⟨pending: deployments/ is empty", text)
        self.assertIn("⟨pending: the owner uploads the demo video⟩", text)
        self.assertNotRegex(text.split("## Deployed contracts")[1], r"\d+(\.\d)? s\b|\d+ ms\b")

    def test_check_fails_while_pending(self):
        out = []
        self.assertEqual(cli.main(["--check"], self.root, out.append), 1)
        self.assertTrue(any(s.startswith("stale:") for s in out))
        self.assertEqual(cli.main([], self.root, out.append), 0)
        out.clear()
        self.assertEqual(cli.main(["--check"], self.root, out.append), 1)
        self.assertTrue(out and all(s.startswith("pending:") for s in out))

    def test_unknown_placeholder_is_an_error(self):
        with self.assertRaises(KeyError):
            lib.render("{{nope}}", {"track": "x"})


class Live(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.cfg["submission"]["video_url"] = "https://youtu.be/example"
        self.deps, self.ev = live_inputs(self.cfg)
        self.root = make_root(self.cfg, self.deps, self.ev)
        self.addCleanup(shutil.rmtree, self.root)
        self.text = cli.build(self.cfg, self.root)

    def test_figures_equal_the_evidence_summary(self):
        blk = self.ev["summary"]["block_ms"]["origin_to_callback"]
        self.assertEqual((blk["p50"], blk["p95"], blk["max"]), (3000, 5000, 5000))
        self.assertIn("4 measured loops out of 5 run", self.text)
        self.assertIn("median 3.0 s, p95 5.0 s, worst 5.0 s", self.text)
        self.assertIn("Median full loop: 3.0 s by block timestamps", self.text)
        self.assertIn("| Full loop: swap → callback | 2.0 s | 3.0 s | 5.0 s | 5.0 s |", self.text)

    def test_hashes_are_the_first_complete_loops(self):
        sub = self.cfg["submission"]
        hashes = self.text.split("## Transactions showing the full loop")[1].split("## Measured latency")[0]
        self.assertNotIn(tx("e"), hashes)
        self.assertIn(self.cfg["chains"]["base-sepolia"]["explorer_tx"] + tx("f"), hashes)
        self.assertEqual(hashes.count("Reactive transaction (Lasna)"), sub["hash_loops"])
        self.assertIn("Stop-loss order #2:", hashes)

    def test_every_deployed_address_is_listed_with_its_label(self):
        for key, addr in ADDR.items():
            self.assertIn(f"| {self.cfg['submission']['contract_labels'][key]} |", self.text)
            self.assertIn(f"[`{addr}`]", self.text)

    def test_check_passes_once_written(self):
        out = []
        self.assertEqual(cli.main([], self.root, out.append), 0)
        self.assertEqual(cli.main(["--check"], self.root, out.append), 0)


class Committed(unittest.TestCase):
    def test_buidl_md_matches_its_template(self):
        cfg = load_config()
        path = ROOT / cfg["submission"]["out"]
        self.assertEqual(path.read_text(encoding="utf-8"), cli.build(cfg),
                         "BUIDL.md is stale: run python3 scripts/buidl.py")

    def test_vision_fits_the_form_and_the_judge_sections_are_there(self):
        cfg = load_config()
        text = (ROOT / cfg["submission"]["out"]).read_text(encoding="utf-8")
        vision = text.split("## Vision\n")[1].split("\n## ")[0].strip()
        self.assertLessEqual(len(vision), cfg["submission"]["vision_max_chars"])
        for head in ("## What the measuring showed", "## What already exists", "## Form questions"):
            self.assertIn(head, text)
        self.assertEqual(text.split("## Form questions")[1].count("\n### "), 4)
        self.assertNotIn("pressed Submit", text)


class ClockSkew(unittest.TestCase):
    def test_largest_negative_cross_chain_leg(self):
        from report import clock_skew_ms
        legs = {"origin_to_rvm": {"min": -2000}, "rvm_to_callback": {"min": -500}}
        self.assertEqual(clock_skew_ms(legs), 2000)
        self.assertEqual(clock_skew_ms({"origin_to_rvm": {"min": 0}, "rvm_to_callback": {"min": 1000}}), 0)


if __name__ == "__main__":
    unittest.main()
