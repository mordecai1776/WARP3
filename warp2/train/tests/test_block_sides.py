# WARP3/warp2/train/tests/test_block_sides.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_block_sides.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/train/block_sides.py, warp2/train/training_blocks.py,
#              warp2/record/evidence.py, warp2/train/block_pairs.py.
#  Description:
#    An answer block's digests become the words; an empty side is no
#    example; the grade is the label; an ungraded answer block teaches
#    nothing; a plain block keeps its right and wrong sides.
#  User intention (Andrew, 2026-10-29): "All of the things that have been
#    done should be training."
# ============================================================================
"""Tests for a block as the Eye's examples."""
from __future__ import annotations

from warp2.record.evidence import Evidence
from warp2.train.block_sides import RIGHT, WRONG, grade_of, is_answer_block, side_tags, sides
from warp2.train.training_blocks import TrainingBlock


def _words(tag) -> str:
    """Intention (BUILD_LOG 1593c): the words a tag holds as a tag tree, read back; "" when it holds none."""
    from warp2.tags.dehydrated.text_tree import text_of
    return "".join(text_of(inner["dehydrated_tags"]) for inner in tag.get("holds", []) if "dehydrated_tags" in inner)


def _answer_block(evidence, passed=None, weight=0.8):
    prompt = evidence.put("Write a function that keeps a floor on a number.")
    answer = evidence.put("def hold(n):\n    return max(1, n)\n")
    features = {} if passed is None else {"passed": passed}
    return TrainingBlock(block_id="out-abc", domain="code", subject="hold.py", intent="what small answered",
                         positive={"model": "small", "prompt": prompt, "answer": answer}, negative="",
                         weight=weight, features=features, provenance={"model": "small", "kind": "build"})


def test_an_answer_blocks_digests_become_the_words_and_its_grade_the_label(tmp_path):
    evidence = Evidence(tmp_path / "evidence")
    block = _answer_block(evidence, passed=True)
    assert is_answer_block(block) and grade_of(block) is True
    tags = side_tags(block, "positive", evidence)
    says = {t["name"]: _words(t) for t in tags if _words(t)}
    assert "floor on a number" in says["prompt"] and "max(1, n)" in says["answer"]
    assert not any(len(str(t["name"])) > 60 for t in tags), "no digest is read as a word"
    assert [(label, weight) for _t, label, weight in sides(block, evidence)] == [(RIGHT, 0.8)]
    failed = _answer_block(evidence, passed=False)
    assert [label for _t, label, _w in sides(failed, evidence)] == [WRONG]


def test_an_ungraded_answer_block_and_an_empty_side_teach_nothing(tmp_path):
    evidence = Evidence(tmp_path / "evidence")
    block = _answer_block(evidence, passed=None)
    assert grade_of(block) is None and sides(block, evidence) == []
    assert side_tags(block, "negative", evidence) == []
    # Intention: the grade in provenance counts too, as text.
    block.provenance["passed"] = "True"
    assert grade_of(block) is True and [l for _t, l, _w in sides(block, evidence)] == [RIGHT]


def test_a_plain_block_keeps_its_right_and_its_wrong_sides():
    block = TrainingBlock(block_id="logic-1", domain="logic", subject="modus ponens", intent="a rule",
                          positive="if p then q; p; so q", negative="if p then q; q; so p",
                          weight=1.0, features={"depth": 2.0})
    got = sides(block, None)
    assert [l for _t, l, _w in got] == [RIGHT, WRONG]
    names = {t["name"] for t in got[0][0]}
    assert "about.depth" in names and "domain=logic" in names and "positive" in names


def test_the_pairs_step_teaches_from_the_words_and_skips_the_ungraded(tmp_path, monkeypatch):
    """Intention: through BlockPairs.train_step the taught vectors carry the words, and no empty "wrong"."""
    from types import SimpleNamespace
    from warp2.store.store import store_home
    from warp2.train import block_pairs
    evidence = Evidence(store_home(tmp_path / "state") / "evidence")
    graded = _answer_block(evidence, passed=False)
    ungraded = _answer_block(evidence, passed=None)
    ungraded.block_id = "out-def"
    taught = {}

    class Book:
        def learn(self, part, vectors, labels, classes, kind, weights=None):
            taught[part] = (vectors, labels, weights)

        def save(self):
            pass

        def pair(self, *a, **k):
            return SimpleNamespace(check=lambda: {"normal": {"accuracy": 0.5}})
    ingestor = SimpleNamespace(pull_from_kg=lambda limit=0: [graded, ungraded], store=None)
    pairs = block_pairs.BlockPairs(tmp_path / "state", ingestor)
    monkeypatch.setattr(type(pairs), "book", property(lambda self: Book()))
    monkeypatch.setattr(pairs.sampler, "sample_swath", lambda blocks, count: list(blocks))
    monkeypatch.setattr(pairs.sampler, "update_block_history", lambda **k: None)
    pairs.train_step()
    vectors, labels, weights = taught["blocks: code"]
    assert labels == [WRONG] and len(vectors) == 1
    assert any("max(1, n)" in _words(t) for t in vectors[0])


def test_dehydrated_kg_entries_and_web_tags_on_a_block_stay_dehydrated_in_side_tags():
    """Intention (Andrew, 2026-11-12): blocks carrying dehydrated web tags or dehydrated KG tag trees keep their
    dehydrated tag structure in side_tags for the Eye's web head."""
    try:
        from projects.behemoth_eye.eye.heads.web import WebReader
    except ImportError:
        from behemoth_eye.eye.heads.web import WebReader
    wt = {"web_tag": "<wt:12>", "fixed": [(0, "status")], "alterations": [(1, "built"), (2, "hold.py")]}
    records = [["s", "hold.py"], ["t", "thing", 0], ["s", "ok"], ["t", "attribute", 2], ["t", 3, 1]]
    block = TrainingBlock(
        block_id="kg-1",
        domain="graph",
        subject="hold.py",
        intent="dehydrated kg training",
        positive=wt,
        negative={"tags": records, "act": ["ended", 4]},
        weight=1.0,
        features={"depth": 1.0},
    )
    pos_tags = side_tags(block, "positive")
    neg_tags = side_tags(block, "negative")
    wt_tag = next(t for t in pos_tags if t["name"] == "<wt:12>")
    assert [h["name"] for h in wt_tag["holds"]] == ["built", "hold.py"]
    ended_tag = next(t for t in neg_tags if t["name"] == "ended")
    assert ended_tag["holds"]
    reader = WebReader()
    grid_pos, meta_pos = reader.read(pos_tags)
    grid_neg, meta_neg = reader.read(neg_tags)
    assert grid_pos.shape[1] >= 4 and grid_neg.shape[1] >= 4
    assert "<wt:12>" in [n["name"] for n in meta_pos.extra["nodes"]]
