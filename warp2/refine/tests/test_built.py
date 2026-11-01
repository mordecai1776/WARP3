# WARP2/warp2/refine/tests/test_built.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/tests/test_built.py
#  Used by   : pytest.
#  Uses      : warp2/refine/refinery.py (from_hub, build), warp2/refine/
#              built.py (Built), warp2/store/store.py (a store in a temp
#              folder, never the live one).
#  Description:
#    When the hub has nothing for a topic, a dataset is built from the
#    examples the warp has — its research in the KG and its own work — only
#    those about the topic; research is asked for more; what is kept goes
#    into the training web in the KG once; new examples brought by general
#    work make it due again, and only they are added to the web.
#  User intention (Andrew, 2026-09-25): "if it cant find one then it should
#    go and try to build one form as many examples as it can find. Those
#    should all try to be updated through general work and they should be
#    stored through the training web in the kg".
# ============================================================================
from __future__ import annotations

import json

from warp2.refine.built import Built, name_of
from warp2.refine.refinery import Refinery
from warp2.store.store import Store

TOPIC = "galaga enemy waves"


def _nothing_on_the_hub(url):
    """Intention: a hub that has no dataset for anything."""
    return []


def _work(state, rows):
    """Intention: the warp's own verified examples, as its training set is written."""
    home = state / "datasets" / "gate_compliance"
    home.mkdir(parents=True, exist_ok=True)
    (home / "train.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _finding(store, n, question, summary):
    """Intention: a research finding as look.py writes one."""
    store.assert_fact(f"finding:{n}", "has", attr="kind", value="finding")
    store.assert_fact(f"finding:{n}", "has", attr="question", value=question)
    store.assert_fact(f"finding:{n}", "has", attr="summary", value=summary)


def _warp(tmp_path):
    """Intention: a state folder with on-topic and off-topic work and research."""
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state)
    on = [{"instruction": f"write wave {i} of galaga enemy waves with {i} ships diving",
           "response": f"def wave_{i}():\n    return spawn_enemy_wave(ships={i}, pattern='dive')"} for i in range(40)]
    off = [{"instruction": f"sort list number {i}", "response": f"def sort_{i}(xs):\n    return sorted(xs)"}
           for i in range(40)]
    _work(state, on + off)
    for n in range(6):
        _finding(store, n, f"how do galaga enemy waves enter the screen, case {n}",
                 f"galaga enemy waves fly in loops then form rows; case {n}")
    _finding(store, 99, "why do farmland birds decline", "hedgerow loss in the UK")
    return state, store


def test_no_dataset_to_pull_so_one_is_built_and_put_in_the_training_web(tmp_path):
    state, store = _warp(tmp_path)
    print(f"\n  [..] the hub has nothing for '{TOPIC}'")
    made = Refinery(state, store=store, get=_nothing_on_the_hub).from_hub(TOPIC)
    assert made["name"] == name_of(TOPIC, "")
    assert made["built"]["examples"] >= 40 and made["rows"] < 80, "only the examples about the topic"
    sources = {s for r in Built(state, store).gather(TOPIC) for s in r["sources"]}
    assert any(s.startswith("kg:finding:") for s in sources) and "kg:finding:99" not in sources
    blocks = (state / "training" / "blocks" / "blocks.jsonl").read_text(encoding="utf-8").splitlines()
    assert made["built"]["into_web"] == len(blocks) == made["built"]["examples"]
    assert store.current(subject=f"block:{json.loads(blocks[0])['block_id']}", attr="subject")
    assert store.current(relation="derives", obj=f"dataset:{name_of(TOPIC, '')}"), "a need for more examples"
    print(f"  [OK] built from {made['built']['examples']} examples (research and work, off-topic left out); "
          f"{made['kept']} kept to train on, all {made['built']['into_web']} put in the training web; research asked for more")


def test_general_work_that_brings_new_examples_updates_it(tmp_path):
    state, store = _warp(tmp_path)
    refinery = Refinery(state, store=store, get=_nothing_on_the_hub)
    first = refinery.build(TOPIC)
    assert refinery.build(TOPIC)["built"]["into_web"] == 0, "nothing new, nothing written again"
    assert Built(state, store).grown() == []
    for n in range(10, 16):
        _finding(store, n, f"what score do galaga enemy waves give, case {n}",
                 f"each galaga enemy wave scores more when shot diving; case {n}")
    grown = Built(state, store).grown()
    assert grown and grown[0]["now"] > grown[0]["was"]
    again = refinery.build(TOPIC)
    assert again["built"]["examples"] > first["built"]["examples"]
    assert again["built"]["into_web"] == again["built"]["examples"] - first["built"]["examples"]
    print(f"\n  [OK] research added {grown[0]['now'] - grown[0]['was']} examples; the dataset was due again "
          f"and {again['built']['into_web']} new block(s) went into the web, the old ones not written twice")


def test_nothing_anywhere_leaves_a_need_not_an_empty_dataset(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state)
    made = Refinery(state, store=store, get=_nothing_on_the_hub).from_hub("underwater basket weaving")
    assert made["rows"] == 0 and made["built"]["examples"] == 0
    assert store.current(relation="derives", obj=f"dataset:{name_of('underwater basket weaving', '')}")
    assert name_of("underwater basket weaving", "") in Built(state, store).record()
    print("\n  [OK] no examples anywhere: nothing refined, research asked, and it is on the record to try again")


def test_the_refine_step_builds_again_what_general_work_has_added_to(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from warp2.refine import sources as sources_mod
    from warp2.work.side.refine import RefineStep
    state, store = _warp(tmp_path)
    Refinery(state, store=store, get=_nothing_on_the_hub).build(TOPIC)
    for n in range(20, 24):
        _finding(store, n, f"how fast do galaga enemy waves dive, case {n}", f"galaga enemy waves dive faster later; case {n}")
    monkeypatch.setattr(sources_mod.Sources, "hub_names", lambda self, words, modality="": [])
    # Intention: the work is already refined, so the work branch is not the one taken.
    corpus = state / "datasets" / "gate_compliance" / "train.jsonl"
    from warp2.refine.block import BlockFiles
    made = BlockFiles(state, "work:gate_compliance").home
    made.mkdir(parents=True, exist_ok=True)
    (made / "manifest.json").write_text("{}", encoding="utf-8")
    import os
    os.utime(corpus, (1, 1))
    told = []
    shared = SimpleNamespace(state=state, loop=SimpleNamespace(store=store), tell=told.append)
    # Intention (2026-10-03): growth is weighed against the heaviest new want;
    # with nothing wanted, the grown dataset goes first.
    monkeypatch.setattr(RefineStep, "_wanted_next", lambda self: {})
    said = RefineStep(shared).body()
    assert said["name"] == name_of(TOPIC, "") and "new example" in said["why"][0]
    print(f"\n  [OK] the refine step took the grown dataset first: {said['why'][0]}")


def test_a_heavier_new_want_goes_before_a_little_grown_dataset(tmp_path, monkeypatch):
    """Intention (2026-10-03, measured: the same three topics were built 58 times in a day)."""
    from types import SimpleNamespace
    from warp2.work.side.refine import RefineStep
    step = RefineStep(SimpleNamespace(state=tmp_path, loop=SimpleNamespace(store=None), tell=print))
    step._grown_turn = [{"name": "x", "topic": "x", "modality": "", "was": 150, "now": 152}]
    step._wanted_turn = {"topic": "cat pictures", "weight": 1.0, "why": ["asked for"]}
    assert not step._grown_first()
    step._wanted_turn = {"topic": "read often", "weight": 0.01, "why": ["asked for"]}
    assert step._grown_first()
    step._wanted_turn = {}
    assert step._grown_first()
    step._grown_turn = []
    assert not step._grown_first()


def test_the_dataset_weighed_is_the_one_that_grew_most_by_share(tmp_path):
    """Intention (2026-10-04, review): ordered by how many were added, a small dataset that doubled was never compared."""
    from types import SimpleNamespace
    from warp2.work.side.refine import RefineStep
    step = RefineStep(SimpleNamespace(state=tmp_path, loop=SimpleNamespace(store=None), tell=print))
    step._grown_turn = [{"name": "big", "topic": "big", "modality": "", "was": 1000, "now": 1100},
                        {"name": "small", "topic": "small", "modality": "", "was": 10, "now": 20}]
    step._wanted_turn = {"topic": "a want", "weight": 0.3, "why": ["asked for"]}
    assert step._most_grown()["name"] == "small" and step._grown_first()
