"""README head row: judge links only before the upload; «▶︎ demo video, N s» first once the video is set."""

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from common import load_config  # noqa: E402
from headlinks import head_links, youtube_id  # noqa: E402

MARK = lambda what: f"⟨pending: {what}⟩"  # noqa: E731
VID = "https://youtu.be/AbCdEfGhIjK"


class HeadRow(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(load_config())
        self.cfg["submission"].update(video_url="", video_seconds=None)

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

    def test_youtube_id_forms(self):
        for url in (VID, "https://www.youtube.com/watch?v=AbCdEfGhIjK&t=3", "https://youtube.com/shorts/AbCdEfGhIjK"):
            self.assertEqual(youtube_id(url), "AbCdEfGhIjK")
        self.assertIsNone(youtube_id("https://example.org/v.mp4"))


if __name__ == "__main__":
    unittest.main()
