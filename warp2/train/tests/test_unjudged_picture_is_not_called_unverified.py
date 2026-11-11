# WARP2/warp2/train/tests/test_unjudged_picture_is_not_called_unverified.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_unjudged_picture_is_not_called_unverified.py
#  Used by   : pytest and CHECK_FIXES.bat.
#  Uses      : warp2.train.dataset_curator (DatasetCurator.curate_and_filter_media), PIL.
#  Description:
#    When no reader could look at a kept picture (judged False), the curator
#    marks it "not_judged", the same word media.py, visual.py and
#    picture_datasets.py use. "unverified" stays for a picture the readers DID
#    look at and did not confirm. Two different facts, two different words.
#  User intention (Andrew, 2026-09-08): "The reader also needs to test the
#    searched images" - the record must say truly whether the test happened.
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
    """Intention: a noisy picture good enough to be kept."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (side, side))
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(side * side)])
    img.save(path)


class UnjudgedPictureIsNotCalledUnverified(unittest.TestCase):
    """Intention: reader answers judged/passed -> verdict word, one case each."""

    def _verdict(self, answer):
        """Intention: one kept picture, the fake reader gives `answer`; return the curator's verdict."""
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            p = root / "p0.png"
            _picture(p, 300, 0)
            fake = types.ModuleType("readers")
            fake.test_searched_image = lambda path, tag, readers=None: dict(answer)
            old = sys.modules.get("readers")
            sys.modules["readers"] = fake
            try:
                kept = DatasetCurator(root, root / "state").curate_and_filter_media(
                    [{"path": str(p), "topic": "cat"}], min_quality=0.0, top_k=1)
            finally:
                if old is None:
                    sys.modules.pop("readers", None)
                else:
                    sys.modules["readers"] = old
            self.assertEqual(len(kept), 1)
            return kept[0]["reader_verdict"]

    def test_no_reader_looked_is_not_judged(self):
        self.assertEqual(self._verdict({"passed": False, "judged": False, "tags": ["cat"]}), "not_judged")

    def test_reader_looked_and_did_not_confirm_is_unverified(self):
        self.assertEqual(self._verdict({"passed": False, "judged": True, "tags": ["cat"]}), "unverified")

    def test_reader_confirmed_is_verified(self):
        self.assertEqual(self._verdict({"passed": True, "judged": True, "tags": ["cat"]}), "verified")


if __name__ == "__main__":
    unittest.main()
