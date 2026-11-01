# WARP2/warp2/train/tests/test_practice_block_says_round.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_practice_block_says_round.py
#  Used by   : pytest, CHECK_FIXES.bat
#  Uses      : warp2/train/training_blocks.py, warp2/work/side/images.py
#  Description:
#    A picture block says in plain words whether its round passed, and
#    carries the readers' own evidence beside its weight (BUILD_LOG 837).
#  User intention:
#    The same as the files it tests. Andrew's standing rule: temperatures,
#    not bars; keep everything. A weight is a reading, never a pass mark.
# ============================================================================
from __future__ import annotations

import json

from warp2.train.training_blocks import TrainingBlockIngestor


def _last_block(state):
    """Intention: read the block the ingestor just filed, as a later reader would."""
    lines = (state / "training" / "blocks" / "blocks.jsonl").read_text(encoding="utf-8").splitlines()
    return json.loads(lines[-1])


def test_an_unpassed_round_says_so_beside_its_weight(tmp_path):
    """Intention: the block names its subject, says "not passed", and keeps the readers' evidence."""
    ingestor = TrainingBlockIngestor(tmp_path)
    ingestor.ingest_visual(subject="fox", status="rejected", approved=False, rounds=1,
                           reference_path="fox.png", reader_score=0.35,
                           reader_evidence={"score": 0.35, "minimum": 0.2, "complete": True,
                                            "judges": ["a", "b"], "unrelated": 1})
    block = _last_block(tmp_path)
    text = json.dumps(block)
    assert '"subject": "fox"' in text
    assert '"round": "not passed"' in text
    assert '"minimum": 0.2' in text and "unrelated" not in text


def test_a_passed_round_says_passed(tmp_path):
    """Intention: an approved round's block says "passed"; no evidence is fine."""
    TrainingBlockIngestor(tmp_path).ingest_visual(subject="cat", status="approved",
                                                  approved=True, rounds=2)
    assert '"round": "passed"' in json.dumps(_last_block(tmp_path))


def test_the_practice_step_hands_the_evidence_on(tmp_path, monkeypatch):
    """Intention: the practice step passes the readers' evidence to the block."""
    import warp2.ask.visual as visual
    from warp2.work.side.images import ImagesStep

    class _Ingestor:
        def ingest_visual(self, **said):
            self.got = said

    class _Visual:
        def __init__(self, *a):
            pass

        def practice(self, **kw):
            return {"subject": "fox", "status": "rejected", "approved": False, "rounds": 1,
                    "image_path": "img/fox.png", "evidence": {"score": 0.35, "minimum": 0.2}}

    class _Shared:
        loop = type("L", (), {"mistakes": None})()
        root = state = tmp_path
        ingestor = _Ingestor()
        last_subject = ""

    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "projects" / "centering_image"))
    monkeypatch.setattr(visual, "VisualLearning", _Visual)
    shared = _Shared()
    ImagesStep(shared).body()
    assert shared.ingestor.got["reader_evidence"] == {"score": 0.35, "minimum": 0.2}
