# WARP2/warp2/train/tests/test_readers_look_only_at_kept_pictures.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_readers_look_only_at_kept_pictures.py
#  Used by   : pytest and CHECK_FIXES.bat.
#  Uses      : warp2.train.dataset_curator (DatasetCurator.curate_and_filter_media), PIL.
#  Description:
#    The readers are asked only about the pictures the curator keeps. The cut is
#    by picture quality alone, so a reader's look past the cut was wasted time.
#  User intention (Andrew, 2026-09-08): "The reader also needs to test the
#    searched images" - every KEPT searched picture is still read.
# ============================================================================
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path

from PIL import Image

from warp2.train.dataset_curator import DatasetCurator


def _picture(path: Path, side: int, seed: int) -> None:
    """Intention: a noisy picture whose size sets its quality score."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (side, side))
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(side * side)])
    img.save(path)


class ReadersLookOnlyAtKeptPictures(unittest.TestCase):
    """Intention: N good pictures, keep 2 -> the readers are asked 2 times, not N; kept order and verdicts unchanged."""

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        root = Path(self.home.name)
        self.samples = []
        for i, side in enumerate([130, 600, 300, 520, 260, 140]):
            p = root / f"p{i}.png"
            _picture(p, side, i)
            self.samples.append({"path": str(p), "topic": "cat"})
        self.asked = []
        fake = types.ModuleType("readers")

        def test_searched_image(path, tag, readers=None):
            self.asked.append(Path(path).name)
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

    def test_only_the_kept_pictures_are_read(self):
        kept = self.curator.curate_and_filter_media(self.samples, min_quality=0.0, top_k=2)
        self.assertEqual(len(kept), 2)
        self.assertEqual(sorted(self.asked), sorted(Path(k["path"]).name for k in kept))

    def test_kept_pictures_are_best_first_and_judged(self):
        kept = self.curator.curate_and_filter_media(self.samples, min_quality=0.0, top_k=3)
        scores = [k["quality_score"] for k in kept]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for k in kept:
            self.assertEqual(k["reader_verdict"], "verified")
            self.assertIn("reader_seconds", k)


if __name__ == "__main__":
    unittest.main()
