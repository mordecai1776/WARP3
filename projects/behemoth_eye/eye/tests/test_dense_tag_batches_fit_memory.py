# WARP3/projects/behemoth_eye/eye/tests/test_dense_tag_batches_fit_memory.py
# Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_dense_tag_batches_fit_memory.py
# Used by   : pytest.
# Uses      : eye/tags.py, eye/step_room.py, eye/heads/shapes.py, eye/ladder/looks.py; torch.
# Description: dense same-name tags must fit the pair workspace and changing free memory must not skip looks.
# User intention: bounded repair of observed train_eye11964 candidate-pair MemoryError; preserve every reading.
"""Dense tag batches preserve readings within the available workspace."""
import sys
from pathlib import Path
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from behemoth_eye.eye import tags, step_room
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look


def _case(count=40):
    """Intention: many dense tags sharing one name, which a name-only memory estimate misses."""
    layer, shape = tags.TagLayer(), Shape(2, False)
    for i in range(200):
        layer.add("cat", Look("data", 0, (0.0, 0.0), (1.0, 1.0), 0), shape, (64, 64), 0.5, "test", 0)
    looks = [Look("data", 0, (i / 100.0, 0.0), (1.0, 1.0), 0) for i in range(count)]
    return layer, shape, looks


def test_dense_same_name_tags_bound_pairs_before_the_read(monkeypatch):
    """Intention: low-memory dense input never enters a huge pair expansion; all outputs still match one-look reads."""
    layer, shape, looks = _case()
    expected = [layer.seen_by(look, shape) for look in looks]
    monkeypatch.setattr(step_room, "machine_free", lambda: 1024 * 1024)
    original = tags._read_many
    batches = []
    def bounded(batch, span, shape, grouped, overlap):
        """Intention: fail before a candidate expansion that exceeds this fixture's small workspace."""
        batches.append(len(batch))
        assert len(batch) * len(overlap.centers) <= 1000
        return original(batch, span, shape, grouped, overlap)
    monkeypatch.setattr(tags, "_read_many", bounded)
    got = layer.seen_by_many(looks, {"data": shape})
    assert len(batches) > 1
    assert all(torch.equal(a[0], b[0]) and a[1] == b[1] for a, b in zip(got, expected))


def test_a_changing_memory_allowance_does_not_skip_looks(monkeypatch):
    """Intention: advancing through looks follows the actual chunk read, even when the allowance changes."""
    layer, shape, looks = _case(6)
    expected = [layer.seen_by(look, shape) for look in looks]
    sizes = iter([3, 1, 2, 2, 2, 2, 2, 2])
    monkeypatch.setattr(tags, "_looks_at_once", lambda *a: next(sizes))
    got = layer.seen_by_many(looks, {"data": shape})
    assert all(b is not None and torch.equal(a[0], b[0]) and a[1] == b[1] for a, b in zip(expected, got))
