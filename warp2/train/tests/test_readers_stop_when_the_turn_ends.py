# WARP3/warp2/train/tests/test_readers_stop_when_the_turn_ends.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_readers_stop_when_the_turn_ends.py
#  Used by   : pytest and CHECK_FIXES.bat.
#  Uses      : warp2.train.dataset_curator (DatasetCurator.curate_and_filter_media),
#              projects.behemoth_eye.eye.turn_clock (turn), PIL.
#  Description:
#    The readers look at kept pictures only while the step's turn lasts. When
#    the turn ends, the picture being read is finished and kept; the pictures
#    not reached are not kept (they are searched again next turn). Outside a
#    turn every kept picture is read, as before.
#  User intention (Andrew, 2026-10-02): "long waits for a possible failure are
#    not acceptable - split work into more small directed parts". Measured
#    2026-11-07: search_components_for_grown_concepts ran 50+ minutes against
#    its 600 s turn, every sample of it inside a reader call in this loop.
# ============================================================================
import random
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

from PIL import Image

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.train.dataset_curator import DatasetCurator


def _picture(path: Path, side: int, seed: int) -> None:
    """Intention: a noisy picture whose size sets its quality score."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (side, side))
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(side * side)])
    img.save(path)


class ReadersStopWhenTheTurnEnds(unittest.TestCase):
    """Intention: a turn that ends during the first reading -> one picture read and kept, not all of them."""

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        root = Path(self.home.name)
        self.samples = []
        for i, side in enumerate([130, 600, 300, 520, 260, 140]):
            p = root / f"p{i}.png"
            _picture(p, side, i)
            self.samples.append({"path": str(p), "topic": "cat"})
        self.asked = []
        self.clock = None
        fake = types.ModuleType("readers")

        def test_searched_image(path, tag, readers=None):
            self.asked.append(Path(path).name)
            if self.clock is not None:
                self.clock.deadline = time.monotonic() - 1.0  # the turn ends while this picture is read
            return {"passed": True, "score": 0.9, "tags": ["cat"], "detected_concepts": {"cat": 0.9},
                    "concept_tags": [], "attached_datasets": [], "preemptive_concepts": []}

        fake.test_searched_image = test_searched_image
        self._old = sys.modules.get("readers")
        sys.modules["readers"] = fake
        self.curator = DatasetCurator(root, root / "state")

    def tearDown(self):
        if self._old is None:
            sys.modules.pop("readers", None)
        else:
            sys.modules["readers"] = self._old
        self.home.cleanup()

    def test_the_readers_stop_at_the_turns_end(self):
        with turn(3600.0) as clock:
            self.clock = clock
            kept = self.curator.curate_and_filter_media(self.samples, min_quality=0.0, top_k=6)
        self.assertEqual(len(self.asked), 1, f"read after the turn ended: {self.asked}")
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["reader_verdict"], "verified")
        self.assertEqual(Path(kept[0]["path"]).name, self.asked[0])

    def test_outside_a_turn_every_kept_picture_is_read(self):
        kept = self.curator.curate_and_filter_media(self.samples, min_quality=0.0, top_k=6)
        self.assertEqual(len(kept), 6)
        self.assertEqual(len(self.asked), 6)


if __name__ == "__main__":
    unittest.main()
