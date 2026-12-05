"""README head row: judge links only before the upload; «▶︎ demo video, N s» first once the video is set."""

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from common import load_config  # noqa: E402
from headlinks import head_links, video_links, youtube_id  # noqa: E402

MARK = lambda what: f"⟨pending: {what}⟩"  # noqa: E731
VID = "https://youtu.be/AbCdEfGhIjK"
MP4 = "https://example.org/releases/sekejap-demo.mp4"


class HeadRow(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(load_config())
        self.cfg["submission"].update(video_url="", video_seconds=None, youtube_url="")

    def test_no_video_means_no_video_link_and_nothing_pending(self):
        row = head_links(self.cfg, MARK)
        self.assertNotIn("▶︎", row)
        self.assertNotIn("⟨pending", row)
        for label, href in self.cfg["readme"]["head_links"]:
            self.assertIn(f'<a href="{href}">{label}</a>', row)

    def test_video_opens_the_row_with_its_length_and_a_thumbnail(self):
        self.cfg["submission"].update(video_url=VID, video_seconds=154.6)
        row = head_links(self.cfg, MARK)
        first = row.splitlines()[0]
        self.assertTrue(first.startswith(f'<p align="center">▶︎ <a href="{VID}"><b>demo video, 154 s</b></a> · '))
        self.assertIn("https://i.ytimg.com/vi/AbCdEfGhIjK/maxresdefault.jpg", row)

    def test_video_without_length_is_pending_not_guessed(self):
        self.cfg["submission"].update(video_url=VID)
        self.assertIn("⟨pending: submission.video_seconds is empty⟩", head_links(self.cfg, MARK))

    def test_non_youtube_video_has_no_thumbnail(self):
        self.cfg["submission"].update(video_url="https://example.org/sekejap.mp4", video_seconds=90)
        self.assertNotIn("<img", head_links(self.cfg, MARK))

    def test_youtube_leads_and_the_mp4_stays_as_backup(self):
        self.cfg["submission"].update(video_url=MP4, video_seconds=91, youtube_url=VID)
        row = head_links(self.cfg, MARK)
        self.assertTrue(row.startswith(f'<p align="center">▶︎ <a href="{VID}"><b>demo video, 91 s</b></a> (<a href="{MP4}">MP4</a>) · '))
        self.assertIn("https://i.ytimg.com/vi/AbCdEfGhIjK/maxresdefault.jpg", row)
        self.assertEqual(video_links(self.cfg["submission"], "x"),
                         f"- Demo video (YouTube): {VID}\n- Demo video (MP4 file, same film): {MP4}")

    def test_video_lines_without_youtube_or_without_any_video(self):
        sub = self.cfg["submission"]
        self.assertEqual(video_links(sub, "MISSING"), "- Demo video: MISSING")
        sub.update(video_url=MP4)
        self.assertEqual(video_links(sub, "MISSING"), f"- Demo video: {MP4}")

    def test_youtube_id_forms(self):
        for url in (VID, "https://www.youtube.com/watch?v=AbCdEfGhIjK&t=3", "https://youtube.com/shorts/AbCdEfGhIjK"):
            self.assertEqual(youtube_id(url), "AbCdEfGhIjK")
        self.assertIsNone(youtube_id("https://example.org/v.mp4"))


class Committed(unittest.TestCase):
    """The committed READMEs and BUIDL carry the configured YouTube link near the top (judges watch, not download)."""

    def test_youtube_link_in_both_readme_heads_and_the_buidl_links(self):
        sub = load_config()["submission"]
        yt, mp4 = sub.get("youtube_url"), sub.get("video_url")
        if not yt:
            self.skipTest("no youtube_url configured")
        for name in ("README.md", "README.ms.md"):
            head = "\n".join((ROOT / name).read_text(encoding="utf-8").splitlines()[:40])
            self.assertIn(yt, head, name)
            self.assertIn(mp4, head, name)
        buidl = (ROOT / sub["out"]).read_text(encoding="utf-8")
        links = buidl.split("## Links", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"- Demo video (YouTube): {yt}", links)


if __name__ == "__main__":
    unittest.main()
