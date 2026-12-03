# WARP3/warp2/store/tests/test_formed_input.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_formed_input.py
#  Used by   : pytest.
#  Uses      : warp2/store/formed.py, warp2/store/context.py.
#  Description:
#    Holds the model boundary to one rule: it fits, and it says what it lost
#    fitting.
#  User intention (Andrew):
#    WARP measured on 2026-08-16 that whether the artifact could reach the
#    model intact was "the real cause of every failed revise, not model
#    weakness" — while the seated 7B scored 16/17 on the very tasks it was
#    failing. Its average model input was 74 KB and its largest 1.26 MB.
# ============================================================================
from __future__ import annotations

from warp2.store.formed import BUDGET, form, of_slice, render, tag


def _many(count: int, size: int = 300, weight=lambda i: float(i)):
    return [tag(f"thing-{index:03d}", "x" * size, why="the thing itself",
                weight=weight(index)) for index in range(count)]


def test_what_fits_comes_back_whole(tmp_path):
    """Intention: the ordinary case must not be paying for the hard one."""
    made = form(_many(3, size=20), budget=4000)
    assert made["whole"] is True and made["dropped"] == []
    assert made["says"] == "all of it fits"
    assert len(made["text"]) == made["characters"] <= 4000


def test_it_never_hands_over_more_than_the_budget(tmp_path):
    """Intention: a bound that is sometimes exceeded is not a bound — and a
    74 KB average input against a window that could not hold it was read as the
    model being weak for a month."""
    made = form(_many(200, size=400), budget=3000)
    assert made["characters"] <= 3000
    assert len(render(made["tags"])) <= 3000


def test_it_says_what_it_lost_and_that_is_the_whole_point(tmp_path):
    """Intention: COMPACTION IS LOSSY OUT LOUD. The answer is not "here is your
    input" — it is "here is your input, and here is what did not survive"."""
    made = form(_many(50, size=400), budget=2000)
    assert made["whole"] is False
    assert made["dropped"]
    assert "THE MODEL IS NOT SEEING EVERYTHING" in made["says"]
    # And each loss says what it was and why it was there in the first place.
    assert all(one["name"] and one["why"] and one["lost"] for one in made["dropped"])


def test_the_lightest_go_first(tmp_path):
    """Intention: what the slice already judged least relevant is what leaves.
    Forming is a change of shape, not a second opinion about what matters."""
    made = form(_many(30, size=400), budget=2500)
    kept = {one["name"] for one in made["tags"]}
    gone = {one["name"] for one in made["dropped"]}
    assert "thing-029" in kept          # heaviest survived
    assert "thing-000" in gone          # lightest did not


def test_a_tag_is_dropped_whole_rather_than_cut_to_a_stub(tmp_path):
    """Intention: a tag cut in half keeps its cost and loses its meaning; a tag
    dropped whole leaves the rest valid and still self-describing, which
    truncated prose never is."""
    made = form(_many(40, size=400), budget=2000)
    for one in made["tags"]:
        assert one["says"] and one["name"] and one["why"]
    # What is handed over is still valid, parseable, self-describing JSON.
    import json
    assert json.loads(made["text"]) == made["tags"]


def test_sub_tags_go_before_the_thing_they_hang_on(tmp_path):
    """Intention: a tag's own line is small and its sub-tags are the weight.
    Keeping the header keeps the fact that the thing exists, which is often the
    whole use of it."""
    heavy = tag("big", "a", why="the thing itself", weight=9.0,
                holds=[{"name": f"child-{index}", "says": "y" * 300}
                       for index in range(20)])
    made = form([heavy] + _many(2, size=50), budget=1200)
    kept = {one["name"]: one for one in made["tags"]}
    assert "big" in kept and kept["big"]["holds"] == []
    assert any("sub-tag" in one["lost"] for one in made["dropped"])


def test_the_same_input_forms_the_same_way_twice(tmp_path):
    """Intention: a packing that varies between runs makes every result about
    that run rather than about the work."""
    tags = _many(40, size=400, weight=lambda i: 1.0)     # all ties
    first, again = form(tags, budget=2000), form(tags, budget=2000)
    assert first["text"] == again["text"]
    assert first["dropped"] == again["dropped"]


def test_it_says_which_whole_this_is_a_part_of(tmp_path):
    """Intention: the exact digest is what a caller keeps so the part it holds
    can be traced back to everything there was."""
    tags = _many(40, size=400)
    small, large = form(tags, budget=2000), form(tags, budget=900_000)
    assert small["exact"] == large["exact"]      # the same whole
    assert small["was"] == large["was"]
    assert small["characters"] < large["characters"]


def test_a_context_slice_becomes_a_model_input(tmp_path):
    """Intention: the slice already knows the weight of every fact and why it
    is there, so forming it is a change of shape and not a second judgement."""
    sliced = {"focus": "pkg/thing.py",
              "items": [{"subject": "pkg/thing.py", "attr": "kind",
                         "value": "file", "weight": 1.0, "why": "the thing itself"}],
              "recipes": [{"recipe": "recipe:abc", "about": ["pkg/thing.py"],
                           "summary": "floor at one", "bytes": 40, "served": 0}]}
    made = of_slice(sliced)
    assert made["focus"] == "pkg/thing.py"
    assert made["whole"] is True
    names = [one["name"] for one in made["tags"]]
    assert "pkg/thing.py" in names and "recipe:abc" in names
    # Proven code outweighs a fact: it is the one thing already checked.
    weights = {one["name"]: one["weight"] for one in made["tags"]}
    assert weights["recipe:abc"] > weights["pkg/thing.py"]


def test_the_default_budget_is_small_on_purpose(tmp_path):
    """Intention: the failure this answers is being handed too much, and a
    budget that is generous by default is not a budget."""
    assert int(BUDGET) <= 32_000
    assert form(_many(400, size=400))["characters"] <= int(BUDGET)
