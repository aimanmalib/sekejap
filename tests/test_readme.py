"""README generated regions: same values as BUIDL.md, pending marks until the live run, region names must match."""

import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
sys.path.insert(0, str(ROOT / "scripts"))

import readme as cli  # noqa: E402  (scripts/readme.py)
import readmeblocks as lib  # noqa: E402
from common import load_config  # noqa: E402
from tests.test_buidl import ADDR, live_inputs, make_root, tx  # noqa: E402

sys.path.remove(str(ROOT / "scripts"))


def readme_root(cfg, deployments=None, evidence=None):
    root = make_root(cfg, deployments, evidence)
    for key in ("template", "out"):
        dst = root / cfg["readme"][key]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / cfg["readme"][key], dst)
    return root


def section(text, title):
    return text.split(f"## {title}\n")[1].split("\n## ")[0]


class Pending(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.root = readme_root(self.cfg)
        self.addCleanup(shutil.rmtree, self.root)

    def test_nothing_live_gives_marks_not_numbers(self):
        text = cli.build(self.cfg, self.root)
        self.assertNotIn("{{", text)
        measured = section(text, "Measured loop")
        self.assertIn("⟨pending: scripts/measure.py has not run⟩", measured)
        self.assertNotRegex(measured.replace("±1 s", ""), r"\d+(\.\d)? s\b|\d+ ms\b")
        self.assertIn("⟨pending: deployments/ is empty", section(text, "Deployed contracts"))

    def test_judge_path_waits_for_a_complete_loop(self):
        judges = section(cli.build(self.cfg, self.root), "Judges in 2 minutes")
        self.assertIn("⟨pending: no complete loop in docs/evidence/latency.json yet⟩", judges)
        self.assertNotRegex(judges.replace("(30 s)", ""), r"\d+(\.\d)? s\b")

    def test_no_link_to_an_evidence_file_that_does_not_exist_yet(self):
        text = cli.build(self.cfg, self.root)
        self.assertNotIn(f"]({self.cfg['measure']['evidence_md']})", text)
        self.assertIn("⟨pending: scripts/measure.py writes the per-loop evidence file⟩", section(text, "Measured loop"))

    def test_check_fails_while_pending_and_writing_is_idempotent(self):
        out = []
        self.assertEqual(cli.main([], self.root, out.append), 0)
        first = (self.root / "README.md").read_text(encoding="utf-8")
        self.assertEqual(cli.main([], self.root, out.append), 0)
        self.assertEqual((self.root / "README.md").read_text(encoding="utf-8"), first)
        out.clear()
        self.assertEqual(cli.main(["--check"], self.root, out.append), 1)
        self.assertTrue(out and all(s.startswith("pending:") for s in out))

    def test_hand_written_words_outside_regions_survive(self):
        text = cli.build(self.cfg, self.root)
        self.assertIn("## AI disclosure", text)
        self.assertEqual(text.split("<!-- sekejap:")[0], (ROOT / "README.md").read_text("utf-8").split("<!-- sekejap:")[0])


class Regions(unittest.TestCase):
    T = "<!-- sekejap:a -->\n{{x}}\n<!-- /sekejap:a -->\n"

    def test_fills_a_region(self):
        self.assertEqual(lib.fill("top\n<!-- sekejap:a -->\nold\n<!-- /sekejap:a -->\nend", self.T, {"x": "new"}),
                         "top\n<!-- sekejap:a -->\nnew\n<!-- /sekejap:a -->\nend")

    def test_region_missing_from_readme_is_an_error(self):
        with self.assertRaises(KeyError):
            lib.fill("no regions here", self.T, {"x": "1"})

    def test_region_twice_is_an_error(self):
        with self.assertRaises(ValueError):
            lib.blocks(self.T + self.T)


class Live(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.deps, self.ev = live_inputs(self.cfg)
        self.root = readme_root(self.cfg, self.deps, self.ev)
        self.addCleanup(shutil.rmtree, self.root)
        self.text = cli.build(self.cfg, self.root)

    def test_figures_equal_the_evidence_summary(self):
        s = self.ev["summary"]["block_ms"]
        self.assertEqual((s["origin_to_rvm"]["p50"], s["rvm_to_callback"]["p50"]), (1000, 2000))
        measured = section(self.text, "Measured loop")
        self.assertIn("4 complete loops out of 5 run", measured)
        self.assertIn("| Full loop: swap → callback | 2.0 s | 3.0 s | 5.0 s | 5.0 s |", measured)
        why = section(self.text, "Why it needs Reactive Omni")
        self.assertIn("swap block → sale block: median 3.0 s, worst 5.0 s; as a user\nwaits it, median 3.0 s.", why)
        self.assertIn("in 0 of 4 loops the public Lasna RPC", why)
        self.assertIn("a block every 200 ms", why)
        md = self.cfg["measure"]["evidence_md"]
        self.assertIn(f"[`{md}`]({md})", measured)

    def test_contracts_and_hashes_match_buidl(self):
        for addr in ADDR.values():
            self.assertIn(f"[`{addr}`]", section(self.text, "Deployed contracts"))
        hashes = section(self.text, "Transactions showing the full loop")
        self.assertNotIn(tx("e"), hashes)
        self.assertIn(tx("f"), hashes)

    def test_judge_path_links_the_first_complete_loop(self):
        judges = section(self.text, "Judges in 2 minutes")
        base_x = self.cfg["chains"]["base-sepolia"]["explorer_tx"]
        self.assertIn(f"[swap on Base Sepolia]({base_x}{tx('f')})", judges)
        self.assertNotIn(tx("e"), judges)  # loop 1 did not complete
        self.assertIn("4 of 5 measured loops complete; median full loop\n3.0 s", judges)

    def test_check_passes_once_written(self):
        out = []
        self.assertEqual(cli.main([], self.root, out.append), 0)
        self.assertEqual(cli.main(["--check"], self.root, out.append), 0, out)


class Committed(unittest.TestCase):
    def test_judge_section_sits_in_the_first_60_lines(self):
        head = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()[:60]
        self.assertIn("## Judges in 2 minutes", head)


    def test_readme_matches_its_blocks(self):
        cfg = load_config()
        self.assertEqual((ROOT / "README.md").read_text(encoding="utf-8"), cli.build(cfg),
                         "README.md is stale: run python3 scripts/readme.py")


if __name__ == "__main__":
    unittest.main()
