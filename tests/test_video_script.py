"""Video script: storyboard → pipeline inputs + SKRIP-VIDEO.md, figures from the evidence, timing checked offline."""

import copy
import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))
sys.path.insert(0, str(ROOT / "scripts"))

import video_script as cli  # noqa: E402  (scripts/video_script.py)
import videotext as lib  # noqa: E402
from common import load_config  # noqa: E402
from tests.test_buidl import live_inputs, make_root  # noqa: E402

sys.path.remove(str(ROOT / "scripts"))

VC = {"max_s": 30, "speech_words_per_s": 2.0}


def root_with_board(cfg, deployments=None, evidence=None):
    root = make_root(cfg, deployments, evidence)
    board = root / cfg["video"]["storyboard"]
    board.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / cfg["video"]["storyboard"], board)
    return root


def board(*scenes):
    return {"scenes": [{"id": i, "from": a, "to": b, "lines": [{"id": i, "at": at, "baca": said}]}
                       for i, a, b, at, said in scenes]}


class Spoken(unittest.TestCase):
    def test_numbers_read_aloud(self):
        self.assertEqual(lib.spoken("Median: 3.0 s. Worst: 850 ms."),
                         "Median: three point zero seconds. Worst: eight hundred and fifty milliseconds.")
        self.assertEqual(lib.spoken("20 loops of 21"), "Twenty loops of twenty-one")
        self.assertEqual(lib.spoken("took 12.5 s"), "took twelve point five seconds")
        self.assertEqual(lib.words(1014), "one thousand and fourteen")
        self.assertEqual(lib.words(2300), "two thousand three hundred")

    def test_text_without_numbers_is_unchanged(self):
        self.assertEqual(lib.spoken("Sekejap. Sold in a moment."), "Sekejap. Sold in a moment.")


class Timing(unittest.TestCase):
    def test_contiguous_scenes_that_fit_pass(self):
        self.assertEqual(lib.check(board(("a", 0, 10, 0.5, "one two three"), ("b", 10, 20, 10.5, "four")), VC), [])

    def test_each_timing_fault_is_named(self):
        cases = {
            "starts at 5 s but a ends at 4 s": board(("a", 0, 4, 0, "x"), ("b", 5, 9, 5, "y")),
            "over the 30 s limit": board(("a", 0, 31, 0, "x")),
            "outside scene a": board(("a", 0, 10, 12, "x")),
            "needs about 3.0 s but has 2.0 s": board(("a", 0, 2, 0, "one two three four five six")),
            "must start at 0 s": board(("a", 1, 10, 1, "x")),
        }
        for want, b in cases.items():
            with self.subTest(want):
                self.assertTrue(any(want in p for p in lib.check(b, VC)), lib.check(b, VC))

    def test_committed_storyboard_fits_once_figures_are_real(self):
        cfg = load_config()
        _, ev = live_inputs(cfg)
        root = root_with_board(cfg, None, ev)
        self.addCleanup(shutil.rmtree, root)
        _, probs = cli.build(cfg, root)
        self.assertEqual(probs, [])


class Pending(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.root = root_with_board(self.cfg)
        self.addCleanup(shutil.rmtree, self.root)

    def test_check_fails_until_figures_exist(self):
        out = []
        self.assertEqual(cli.main([], self.root, out.append), 0)
        out.clear()
        self.assertEqual(cli.main(["--check"], self.root, out.append), 1)
        self.assertTrue(out and all(s.startswith("pending:") for s in out), out)
        skrip = json.loads((self.root / self.cfg["video"]["skrip"]).read_text())
        fig = next(b for b in skrip["baris"] if b["id"] == "figures")
        self.assertIn("⟨pending: scripts/measure.py has not run⟩", fig["sari"])


class Live(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.deps, self.ev = live_inputs(self.cfg)
        self.root = root_with_board(self.cfg, self.deps, self.ev)
        self.addCleanup(shutil.rmtree, self.root)
        self.out = []
        self.assertEqual(cli.main([], self.root, self.out.append), 0)
        vc = self.cfg["video"]
        self.skrip = json.loads((self.root / vc["skrip"]).read_text())
        self.filem = json.loads((self.root / vc["filem"]).read_text())
        self.doc = (self.root / vc["doc"]).read_text()

    def test_figures_line_quotes_the_evidence_summary(self):
        fig = next(b for b in self.skrip["baris"] if b["id"] == "figures")
        self.assertEqual(fig["sari"], "4 measured loops. Median full loop: 3.0 s by block time. Worst: 5.0 s.")
        self.assertEqual(fig["baca"], "Four measured loops. Median full loop: three point zero seconds by block time. "
                                      "Worst: five point zero seconds.")
        self.assertIn("Median full loop: 3.0 s by block time", self.doc)

    def test_pipeline_files_agree_with_each_other(self):
        ids = [b["id"] for b in self.skrip["baris"]]
        self.assertEqual([v["id"] for v in self.filem["suara"]], ids)
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(self.filem["tempoh"], self.filem["babak"][-1]["hingga"])
        self.assertLessEqual(self.filem["tempoh"], self.cfg["video"]["max_s"])
        for key in ("tajuk", "slogan", "url", "label_ai"):  # read by the pipeline's index.tmpl
            self.assertTrue(self.filem["teks"][key])
        self.assertTrue(all("baca" not in b for b in self.skrip["baris"] if b["id"] == "tutup"))

    def test_check_passes_once_written(self):
        self.assertEqual(cli.main(["--check"], self.root, self.out.append), 0)

    def test_timing_fault_blocks_writing(self):
        vc = self.cfg["video"]
        path = self.root / vc["storyboard"]
        b = json.loads(path.read_text())
        bad = copy.deepcopy(b)
        bad["scenes"][1]["from"] += 1
        path.write_text(json.dumps(bad))
        out = []
        self.assertEqual(cli.main([], self.root, out.append), 1)
        self.assertTrue(any(s.startswith("timing:") for s in out))


class Committed(unittest.TestCase):
    def test_generated_files_match_the_storyboard(self):
        files, _ = cli.build(load_config())
        for path, text in files.items():
            self.assertEqual(path.read_text(encoding="utf-8"), text, f"{path.name} is stale: run scripts/video_script.py")


if __name__ == "__main__":
    unittest.main()
