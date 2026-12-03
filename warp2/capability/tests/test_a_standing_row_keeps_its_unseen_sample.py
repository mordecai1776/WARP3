# WARP3/warp2/capability/tests/test_a_standing_row_keeps_its_unseen_sample.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/test_a_standing_row_keeps_its_unseen_sample.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/capability/{trial,notes,standing,sample_digest}.py.
#  Description:
#    BUILD_LOG 2522 (Codex 729): a try's note keeps the digest of the unseen
#    examples it was scored on; the same examples give the same digest, other
#    examples another; and a standing line says whether its first and last
#    measures were on the same unseen sample, with each one's unseen count.
#    Older rows (no digest) are left as they are and read "sample unknown".
#  User intention (Andrew, 2026-11-17 09:24): what is covered, measured, not
#    projections. 2026-11-30 16:25: "get it all done".
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.capability import standing  # noqa: E402
from warp2.capability.notes import TaskNotes  # noqa: E402
from warp2.capability.trial import EyeTrial  # noqa: E402


class _Rows:
    """Intention: twenty short texts, two kinds; `tag` changes every text, so the unseen sample changes."""

    def __init__(self, tag: str = "") -> None:
        """Intention: keep the word that marks this set of texts."""
        self.tag = tag

    def read(self, dataset, wanted, seed):
        """Intention: the rows as the hub gives them."""
        rows = [{"sentence": (f"good {i}" if i % 2 else f"bad {i}") + self.tag, "label": i % 2} for i in range(20)]
        return {"features": [{"name": "sentence", "type": {"_type": "Value", "dtype": "string"}},
                             {"name": "label", "type": {"_type": "ClassLabel", "names": ["bad", "good"]}}],
                "rows": rows, "split": "default/train"}


class _Book:
    """Intention: a lesson that learns nothing and reads every text right."""

    def learn(self, part, x, y, classes, kind):
        """Intention: no lesson."""

    def read(self, part, x):
        """Intention: the right answer for each text."""
        return [{"good": 1.0, "bad": 0.0} if "good" in row[0]["says"] else {"good": 0.0, "bad": 1.0} for row in x]

    def save(self):
        """Intention: nothing to keep."""


def _try(tmp_path, tag: str = "") -> dict:
    """Intention: one try at a text task, noted under tmp_path."""
    return EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(tag), book=_Book()).run({"id": "t"}, "a/set", 20, 1)


def test_a_try_keeps_the_digest_of_its_unseen_examples(tmp_path):
    """Intention: the same examples give the same digest; changed examples give another."""
    first, again = _try(tmp_path), _try(tmp_path)
    other = _try(tmp_path / "other", tag=" x")
    assert first["unseen"] == 4 and len(first["unseen_digest"]) == 16
    assert first["unseen_digest"] == again["unseen_digest"] != other["unseen_digest"]


def test_the_line_says_whether_the_sample_was_the_same(tmp_path):
    """Intention: a line over two measures on the same examples says so, with both unseen counts."""
    _try(tmp_path)
    _try(tmp_path)
    line = standing.said(TaskNotes(tmp_path), "t", "a/set", 20)
    assert "(same unseen sample; unseen 4 then, 4 now)" in line


def test_an_older_row_without_a_digest_reads_sample_unknown(tmp_path):
    """Intention: an old row is never rewritten; the line says the sample is unknown instead of implying a match."""
    notes = TaskNotes(tmp_path)
    notes.path.parent.mkdir(parents=True, exist_ok=True)
    old = {"task": "t", "dataset": "a/set", "wanted": 20, "right": 0.25, "guessing": 0.5, "when": "2026-11-03T00:00:00"}
    notes.path.write_text(json.dumps(old) + "\n", encoding="utf-8")
    _try(tmp_path)
    line = standing.said(notes, "t", "a/set", 20)
    assert "moved +0.750 since 2026-11-03 (sample unknown; unseen None then, 4 now)" in line
    assert json.loads(notes.path.read_text(encoding="utf-8").splitlines()[0]) == old
