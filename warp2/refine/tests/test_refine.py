# WARP2/warp2/refine/tests/test_refine.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/tests/test_refine.py
#  Used by   : pytest.
#  Uses      : warp2/refine/{rows,merge,groups,proxy,value,ledger,refinery,
#              block}.py, warp2/train/runner.py (TrainingRunner.refined).
#  Description:
#    The refinery held to its promises: any row shape becomes one shape;
#    datasets cross without repeats, keeping every source and every answer; a
#    group that teaches the wrong thing is found and removed, one that helps
#    is kept and weighted; the block is measured against a random block; the
#    hub is read while it still teaches; the next run's settings come from
#    the record; training only follows a refinement that proved itself.
#  User intention (Andrew, 2026-09-23): refine datasets "into a weighted
#    training block ... compress the rest ... get rid of the parts ... that
#    train in the wrong way"; "cross datasets ... without repeats".
# ============================================================================
from __future__ import annotations

import json

from warp2.refine.groups import bits_for
from warp2.refine.ledger import DEFAULT, Ledger
from warp2.refine.merge import Merge
from warp2.refine.proxy import NgramLearner
from warp2.refine.refinery import Refinery
from warp2.refine.rows import row_of
from warp2.refine.value import GroupValue


def test_every_row_shape_becomes_one_shape():
    chat = row_of({"messages": [{"role": "user", "content": "add two numbers"},
                                {"role": "assistant", "content": "def add(a, b): return a + b"}]}, "hub:x")
    alpaca = row_of({"instruction": "add two numbers", "output": "def add(a, b): return a + b"}, "hub:y")
    raw = row_of({"weird": 3}, "local:z")
    assert chat["targets"] == alpaca["targets"] == ["def add(a, b): return a + b"]
    assert alpaca["input"] == chat["input"] and alpaca["id"] == chat["id"] and raw["input"] == '{"weird": 3}'
    assert row_of({}, "x") is None or row_of({}, "x")["input"] == "{}"


def test_datasets_cross_without_repeats_keeping_sources_and_answers():
    merged = Merge()
    one = row_of({"instruction": "sort a list of numbers", "output": "sorted(xs)"}, "hub:a")
    same = row_of({"instruction": "Sort a  list of numbers", "output": "sorted(xs)"}, "hub:b")
    other = row_of({"instruction": "sort a list of numbers", "output": "xs.sort()"}, "hub:c")
    said = merged.add([one, same, other])
    assert said["rows"] == 1 and said["exact"] == 2 and said["answers_added"] == 1
    row = merged.pool()[0]
    assert row["sources"] == ["hub:a", "hub:b", "hub:c"] and row["targets"] == ["sorted(xs)", "xs.sort()"]
    near = row_of({"instruction": "reverse the words of the sentence given to it by the caller and return them joined by single spaces please",
                   "output": "a"}, "hub:d")
    twin = row_of({"instruction": "reverse the words of the sentence given to it by the caller and return them joined by single spaces please!",
                   "output": "a"}, "hub:e")
    merged.add([near, twin])
    assert merged.said["near"] + merged.said["exact"] >= 3


def test_groups_grow_with_the_square_root_of_the_rows():
    assert bits_for(1) == 0 and bits_for(4) == 1 and bits_for(1024) == 5 and bits_for(1024, offset=1) == 6


def _rows(prefix, texts, source):
    return [row_of({"instruction": f"{prefix} {i}", "output": t}, source) for i, t in enumerate(texts)]


def test_a_group_that_teaches_the_wrong_thing_is_found():
    """Intention: a group unlike anything held out only pulls the learner away — its value is below nothing, a real group's above."""
    from warp2.refine.value import held_out
    good = _rows("sum", ["return the sum of the two numbers a and b"] * 80, "hub:good")
    noise = [r for r in (row_of({"text": f"qx vv kk zz jj ww pp {'q' * (i % 7 + 1)}"}, "hub:noise") for i in range(80))
             if not held_out(r)]
    learner = NgramLearner(2).over(" ".join([r["input"]] + r["targets"]) for r in good + noise)
    weighed = GroupValue(learner).weigh({"good": good, "noise": noise})
    assert weighed["groups"]["good"]["value"] > 0 > weighed["groups"]["noise"]["value"]


def test_the_next_settings_come_from_the_record(tmp_path):
    ledger = Ledger(tmp_path)
    assert ledger.choose("work") == DEFAULT
    ledger.write({"kind": "work", "settings": DEFAULT, "gain": 0.1})
    second = ledger.choose("work")
    assert second != DEFAULT
    ledger.write({"kind": "hub", "settings": DEFAULT, "gain": -1.0})
    assert ledger.choose("other") == DEFAULT


def _hub(pages):
    """Intention: a hub that answers from pages the test holds, so no network is used."""
    def get(url):
        if "api/datasets?" in url:
            return [{"id": "a/one"}, {"id": "b/two"}]
        if "/splits?" in url:
            return {"splits": [{"config": "default", "split": "train"}]}
        name = "a/one" if "a%2Fone" in url else "b/two"
        offset = int(url.split("offset=")[1].split("&")[0])
        rows = pages.get(name, [])[offset:offset + 100]
        return {"rows": [{"row": r} for r in rows]}
    return get


def test_the_hub_is_read_crossed_refined_and_kept(tmp_path):
    topic = [{"instruction": f"write a function number {i} that adds values",
              "output": f"def add_{i}(a, b):\n    return a + b"} for i in range(300)]
    pages = {"a/one": topic[:200], "b/two": topic[150:300]}
    store_facts = []

    class Store:
        def assert_fact(self, *args, **kwargs):
            store_facts.append((args, kwargs))

    made = Refinery(tmp_path, store=Store(), get=_hub(pages)).from_hub("adding numbers")
    assert made["merged"]["exact"] == 50 and made["rows"] == 300
    home = tmp_path / "refine" / "hub_adding numbers_any"
    assert (home / "block.jsonl").is_file() and (home / "cold.jsonl.gz").is_file()
    web = json.loads((home / "web.json").read_text(encoding="utf-8"))
    assert sum(len(g["rows"]) for g in web["groups"].values()) == 300
    assert any(len(sources) == 2 for sources in web["sources"].values())
    assert made["kept"] + made["cold"] + made["removed"] == 300
    assert any(args[0] == "dataset:hub:adding numbers|any" for args, _ in store_facts)


def test_training_follows_only_a_refinement_that_proved_itself(tmp_path):
    from warp2.refine.block import BlockFiles
    from warp2.refine.rows import row_id
    from warp2.train.runner import TrainingRunner
    examples = [{"instruction": f"job {i}", "response": "x"} for i in range(4)]
    ids = [row_id(e["instruction"]) for e in examples]
    files = BlockFiles(tmp_path, "work:skill")
    files.write([{"id": ids[0], "weight": 1.5}], [{"id": ids[1]}], [{"id": ids[2]}], {}, {"gain": 0.2,
                "block_is_enough": False})
    runner = TrainingRunner.__new__(TrainingRunner)
    runner.state_dir = tmp_path
    got = runner.refined("skill", examples)
    assert [e["instruction"] for e in got] == ["job 0", "job 1", "job 3"] and got[0]["refined_weight"] == 1.5
    files.write([{"id": ids[0], "weight": 1.5}], [], [], {}, {"gain": 0.2, "block_is_enough": True})
    assert [e["instruction"] for e in runner.refined("skill", examples)] == ["job 0"]
    files.write([], [], [{"id": ids[0]}], {}, {"gain": -0.1})
    assert runner.refined("skill", examples) == examples


def test_each_run_is_weighted_by_what_the_runs_before_reached(tmp_path):
    """Intention: run one follows the refinery; after it, a group whose jobs failed weighs more;
    the path ends at the set runs or the target; a new model starts from the saved state."""
    from warp2.refine.block import BlockFiles
    from warp2.refine.recipe import Recipe
    web = {"groups": {"ga": {"rows": [], "artifacts": ["a.py"]}, "gb": {"rows": [], "artifacts": ["b.py"]}}}
    BlockFiles(tmp_path, "work:skill").write([], [], [], web, {})
    recipe = Recipe(tmp_path, "skill")
    first = recipe.weights("m1", {"ga": 1.0, "gb": 1.0})
    assert first == {"ga": 1.0, "gb": 1.0}
    card = {"pass_rate": 0.25, "held_out": {"results": [
        {"task_id": "held:test:a.py", "gate_passed": True, "test_passed": True},
        {"task_id": "held:part:b.py::f", "gate_passed": False, "test_passed": False}]}}
    run = recipe.record("m1", first, card, rows=100)
    assert run["groups"] == {"ga": 1.0, "gb": 0.0} and run["took"] == {"rows": 100, "runs": 1}
    second = Recipe(tmp_path, "skill").weights("m1", {"ga": 1.0, "gb": 1.0})
    assert second["gb"] > second["ga"] and round(sum(second.values()) / 2, 4) == 1.0
    assert Recipe(tmp_path, "skill").weights("new-model", {"ga": 1.0, "gb": 1.0}) == first
    for _ in range(4):
        recipe.record("m1", second, card, rows=100)
    assert recipe.done("m1") and not recipe.done("new-model")
    said = recipe.what_it_takes()
    assert said["model"] == "m1" and said["path"][-1] == {"run": 5, "reached": 0.25, "rows": 500, "runs": 5}


def test_what_to_learn_next_is_found_weighed_and_comes_round_again(tmp_path):
    """Intention: "constantly looking for new things to learn" — candidates from what was asked,
    the open needs, the skills, the failing files; need times newness; nothing dropped for good."""
    from warp2.refine.ledger import Ledger
    from warp2.refine.wants import Wants, topic_of
    assert topic_of("What does the confidence calibration of a small model need?") == \
        "confidence calibration small model need"
    (tmp_path / "refine").mkdir()
    (tmp_path / "refine" / "wanted.json").write_text(json.dumps(["python unit tests"]), encoding="utf-8")
    wants = Wants(tmp_path)
    first = wants.next()
    assert first["topic"] == "python unit tests" and "asked for" in first["why"]
    assert any("the skill" in why for cell in wants.ranked() for why in cell["why"])
    for _ in range(3):
        Ledger(tmp_path).write({"name": "hub:python unit tests", "kind": "hub", "settings": {}, "gain": 0.0})
    again = Wants(tmp_path).ranked()
    assert again[0]["topic"] != "python unit tests"
    assert any(cell["topic"] == "python unit tests" and cell["weight"] > 0 for cell in again)


def _skill(tmp_path, name, texts, noise=0.01):
    """Intention: a refined skill on disk — rows to learn, rows held out to be judged by."""
    from warp2.refine.block import BlockFiles
    rows = [row_of({"instruction": f"{name} task {i}", "output": t}, name) for i, t in enumerate(texts)]
    kept = [dict(r, weight=1.0, group="g") for r in rows[:-4]]
    held = [dict(r, group="g", held_out=True, value=0.0) for r in rows[-4:]]
    BlockFiles(tmp_path, name).write(kept, held, [], {"groups": {}}, {"name": name, "noise": noise})


def test_skills_are_combined_one_at_a_time_and_only_when_none_is_hurt(tmp_path):
    """Intention: "work up to combining skills in one model in the same way it learns the datasets"."""
    from warp2.refine.combine import Combiner
    _skill(tmp_path, "work:gate_compliance", [f"def add_{i}(a, b): return a + b" for i in range(30)])
    _skill(tmp_path, "hub:adding", [f"def plus_{i}(a, b): return a + b" for i in range(60)])
    _skill(tmp_path, "hub:poems", [f"roses violets blue verse {i} moon" for i in range(60)], noise=0.0001)
    combiner = Combiner(tmp_path)
    first = combiner.step()
    assert first["did"] == "combined" and first["skills"] == ["hub:adding", "work:gate_compliance"]
    second = combiner.step()
    tried = combiner.record()[-1]
    assert second["skills"] == ["hub:adding", "hub:poems", "work:gate_compliance"]
    assert tried["accepted"] == (not any(v["hurt"] for v in tried["per_skill"].values()))
    lent = combiner.rows_for_training("work:gate_compliance", rows=10)
    assert lent and all(row["kind"] == "skill" and row["artifact"].startswith("skill:") for row in lent)
    assert len([r for r in lent if r["skill"] == "hub:adding"]) <= 20


def test_every_modality_is_read_and_what_cannot_be_read_is_asked_for(tmp_path):
    """Intention: "make sure it looks up datasets for all modalities and if it doesn't
    have the things for it it should try to make it"."""
    import io
    from PIL import Image
    from warp2.refine.modality import Readers, media_of, plain_src
    picture = io.BytesIO()
    Image.new("RGB", (8, 4), (250, 10, 10)).save(picture, format="PNG")
    raw = {"image": {"src": "https://x/a.png?Expires=1&Signature=q", "height": 4, "width": 8}, "label": 2,
           "audio": [{"src": "https://x/b.flac", "type": "audio/flac"}]}
    assert [m["kind"] for m in media_of(raw)] == ["image", "audio"]
    one = row_of(raw, "hub:a")
    again = row_of(dict(raw, image={"src": "https://x/a.png?Expires=2&Signature=r", "height": 4, "width": 8}), "hub:b")
    assert one["id"] == again["id"] and plain_src(raw["image"]["src"]) == "https://x/a.png"
    readers = Readers(tmp_path, fetch=lambda src: picture.getvalue())
    said = readers.tokens(one)
    assert "img0_300" in said and "img_aspect1" in said and "audio_flac" in said and "num_label_" in said
    assert readers.missing == {"audio": 1}

    asked = []

    class Store:
        def assert_fact(self, subject, relation, obj=None, attr=None, value=None, **kw):
            asked.append((subject, attr, value))

        def current(self, **kwargs):
            return []

    pages = {"a/one": [raw]}
    made = Refinery(tmp_path, store=Store(), get=_hub(pages)).from_hub("sounds", "audio")
    assert made["missing"].get("audio") and "audio" in made["modalities"]
    assert any(str(subject).startswith("need:") for subject, _a, _v in asked)
