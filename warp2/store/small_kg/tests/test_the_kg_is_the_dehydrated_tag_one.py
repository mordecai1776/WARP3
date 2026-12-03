# WARP3/warp2/store/small_kg/tests/test_the_kg_is_the_dehydrated_tag_one.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_the_kg_is_the_dehydrated_tag_one.py
#  Used by   : pytest.
#  Uses      : warp2/store/store.py, warp2/store/small_kg/{build,kg}.py,
#              warp2/tags/dehydrated/whole_lane.py.
#  Description:
#    The store answers from the record held small, and answers right. A store
#    is written (facts stated, ended, superseded, said again), its closed
#    segments held small and their originals taken away, the small KG built
#    from the small form alone, and more written after the build. Every
#    question is then asked of a fresh store and of a plain replay of the
#    lane's facts by the old view's rules: the answers must be the same. No
#    database file is made anywhere, a new build is turned to by a reader
#    that had the last one open, and a key is asked of a build only once.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one. All of its files should be stored through ... compression by
#    function."
# ============================================================================
from __future__ import annotations

import random

import pytest

from warp2.equation_book.keep import MAGIC
from warp2.store.small_kg.build import build
from warp2.store.small_kg.layout import build_folder, current_build
from warp2.store.store import Store

THINGS = [f"concept:{w}" for w in ("dog", "cat", "water", "fire", "code", "test")] + [f"file:{i}.py" for i in range(20)]
RELATIONS = ["derives", "contains", "depends_on", "supports"]


class Replayed:
    """Intention: the lane's facts replayed by the old view's rules - what every answer is checked against."""

    def __init__(self, lane) -> None:
        """Intention: every fact entry of the lane applied in order."""
        self.rows, live = [], {}
        for fact in lane.fact_entries():
            if fact.get("fact") == "assert":
                row = dict(fact["row"])
                if row["key"] in live:
                    continue
                row.update(id=len(self.rows) + 1, valid_to=None, reason=None)
                self.rows.append(row)
                live[row["key"]] = row
            elif fact.get("fact") == "invalidate" and fact.get("key") in live:
                ended = live.pop(fact["key"])
                ended["valid_to"], ended["reason"] = fact.get("at"), fact.get("reason")

    def live(self):
        """Intention: the standing rows, in order."""
        return [row for row in self.rows if row["valid_to"] is None and row["reason"] is None]

    def current(self, **wanted):
        """Intention: the standing rows with the wanted parts; for an attribute only the newest per subject."""
        found = [r for r in self.live() if all(str(r.get(k)) == str(v) for k, v in wanted.items() if v is not None)]
        if wanted.get("attr") is not None:
            newest = {}
            for r in self.live():
                if r.get("attr") == wanted["attr"]:
                    newest[r["subject"]] = max(newest.get(r["subject"], 0), r["id"])
            found = [r for r in found if newest.get(r["subject"]) == r["id"]]
        return found

    def related(self, subject, depth, backward):
        """Intention: the standing facts reached walking from a subject."""
        near, far = ("object", "subject") if backward else ("subject", "object")
        reached, seen, ring = set(), {subject}, [subject]
        for _step in range(depth):
            following = []
            for r in self.live():
                if r.get(near) in ring and r.get(far) is not None:
                    reached.add(r["id"])
                    if r[far] not in seen:
                        seen.add(r[far])
                        following.append(r[far])
            ring = following
        return sorted(reached)


def _write(store, rng, steps, keys):
    """Intention: a mixture of statements, ends, supersedes and repeats."""
    for _ in range(steps):
        subject, roll = rng.choice(THINGS), rng.random()
        if roll < 0.45:
            keys.append(store.assert_fact(subject, rng.choice(RELATIONS), obj=rng.choice(THINGS),
                                          confidence=rng.randint(1, 900)))
        elif roll < 0.8:
            keys.append(store.assert_fact(subject, "has", attr=rng.choice(["status", "kind", "name", "learned:x"]),
                                          value=rng.choice(["built", "project", "a b", 3, "",
                                                            "2026-11-10T04:53:11.121221+00:00"])))
        elif roll < 0.85 and keys:
            store.invalidate(rng.choice(keys), reason=rng.choice(["gone", "superseded", ""]))
        elif roll < 0.9 and keys:
            # Intention: an end told only by its key (as the old conversion wrote them) - it ends the fact all the same.
            resolve, store.lane.resolve = store.lane.resolve, None
            store.invalidate(rng.choice(keys), reason="told by key only")
            store.lane.resolve = resolve
        else:
            store.assert_fact(subject, "derives", obj=rng.choice(THINGS))
            store.assert_fact(subject, "derives", obj=rng.choice(THINGS))
    store.flush_repeats()


def _ids(rows):
    """Intention: the numbers and keys of rows, in order."""
    return [(int(r["id"]), r["key"]) for r in rows]


@pytest.fixture()
def written(tmp_path, monkeypatch):
    """Intention: a store written, held small, built, and written to again; (state, keys)."""
    import warp2.record.journal as journal
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 40000)
    state, rng, keys = tmp_path / "state", random.Random(11), []
    store = Store(state)
    _write(store, rng, 900, keys)
    from warp2.tags.dehydrated.whole_lane import WholeLane
    tags = state / "store" / "tags"
    assert WholeLane(tags, say=lambda _t: None, form=2).run()["done"] >= 2
    for original in (tags / "archive").glob("tags-*.jsonl"):
        original.unlink()   # Intention: as deep storage leaves it - the small form is the only one
    build(state, say=lambda _t: None, workers=1)
    _write(store, rng, 200, keys)
    store.close()
    return state, keys


def test_every_question_is_answered_as_the_lane_says(written):
    """Intention: a fresh store over the record held small answers every question as a replay of the lane does."""
    state, keys = written
    store = Store(state)
    replayed = Replayed(store.lane)
    assert store.kg.folded_facts > 0 and store.kg.edge.rows, "some facts folded, some on the edge"
    for subject in THINGS:
        assert _ids(store.current(subject=subject)) == _ids(replayed.current(subject=subject))
        assert _ids(store.history(subject)) == _ids([r for r in replayed.rows if r["subject"] == subject])
        for backward in (False, True):
            assert sorted(int(r["id"]) for r in store.related(subject, depth=2, backward=backward)) == \
                replayed.related(subject, 2, backward)
    for attr in ("status", "kind", "name"):
        assert _ids(store.current(attr=attr)) == _ids(replayed.current(attr=attr))
        assert sorted(store.attributed(attr), key=str) == sorted(
            ((r["subject"], r.get("value")) for r in replayed.live() if r.get("attr") == attr), key=str)
    assert _ids(store.current(attr="kind", value="project")) == _ids(replayed.current(attr="kind", value="project"))
    for relation in RELATIONS:
        assert sorted(store.pairs(relation)) == sorted(
            (r["subject"], r["object"]) for r in replayed.live() if r["relation"] == relation and r.get("object"))
    assert _ids(store.current(limit=40)) == _ids(replayed.live()[:40])
    assert _ids(store.facts(subject_begins="concept:", newest_first=True, limit=15)) == _ids(
        [r for r in reversed(replayed.live()) if r["subject"].startswith("concept:")][:15])
    assert store.count(subject_begins="file:") == sum(1 for r in replayed.live() if r["subject"].startswith("file:"))
    from warp2.store.small_kg.names import words_of
    def holds(row, group):
        """Intention: whether a row's subject, attr or value hold every word of the group."""
        return all(any(word in words_of(row.get(part)) for part in ("subject", "attr", "value")) for word in group)
    for asked, wanted in (("dog", [["dog"]]), ("file OR built", [["file"], ["built"]]),
                          ("concept water", [["concept", "water"]])):
        assert sorted(int(r["id"]) for r in store.search(asked, limit=10 ** 6)) == sorted(
            int(r["id"]) for r in replayed.live() if any(holds(r, group) for group in wanted))
    for key in keys[::9]:
        rows = [r for r in replayed.rows if r["key"] == key]
        assert store.has_key(key, live=True) == any(r["valid_to"] is None for r in rows)
        assert (store.stood(key) or {}).get("id") == (rows[-1]["id"] if rows else None)


def test_things_are_given_in_the_order_of_their_names_without_reading_them(written):
    """Intention (BUILD_LOG 2030o): the things by a beginning of their name, or by what they say, as numbers in
    name order with the ones newer than the fold beside them - the same things the plain questions give."""
    state, _keys = written
    store = Store(state)
    try:
        store.assert_fact("file:new-after-the-fold.py", "has", attr="kind", value="project")
        def names(answer):
            return [store.name_of(number) for number in answer["numbers"]] + answer["new"]
        for begins in ("", "file:", "concept:", "file:1", "nothing-begins-so"):
            mine = names(store.things_in_order(begins))
            assert sorted(mine) == sorted(s for s, _n in store.subject_counts((begins,), 10 ** 6)), begins
            folded = mine[:len(mine) - len(store.things_in_order(begins)["new"])]
            assert folded == sorted(folded)
        for value in ("project", "built", "never said"):
            said = {str(f["subject"]) for f in store.facts(attr="kind", value=value)}
            assert set(names(store.things_in_order(attr="kind", value=value))) == said, value
        assert "file:new-after-the-fold.py" in store.things_in_order(attr="kind", value="project")["new"]
        counted = {}
        for fact in store.facts(attr="kind"):
            counted[str(fact["value"])] = counted.get(str(fact["value"]), 0) + 1
        assert store.said_values("kind") == counted
    finally:
        store.close()


def test_nothing_is_kept_in_any_other_form(written):
    """Intention: no database file anywhere, and every file of the small KG kept by function."""
    state, _keys = written
    Store(state).current(subject=THINGS[0])
    assert not [p for p in state.parent.rglob("*") if p.suffix in (".sqlite3", ".db")]
    built = build_folder(state / "store")
    assert all(p.read_bytes()[:len(MAGIC)] == MAGIC for p in built.glob("*.json"))
    assert all(p.stat().st_size > 0 for p in built.glob("*.pack"))


def test_a_reader_turns_to_a_new_build(written):
    """Intention: a store open on the last build sees the new one at its next question, with the same answers."""
    state, _keys = written
    store = Store(state)
    before, first = _ids(store.current(subject=THINGS[1])), current_build(state / "store")
    import time
    time.sleep(1.1)   # Intention: a build is named by the second it was made
    build(state, say=lambda _t: None, workers=1)
    assert current_build(state / "store") != first
    assert _ids(store.current(subject=THINGS[1])) == before
    assert store.kg.build == current_build(state / "store")


def test_a_key_is_asked_of_the_build_once(written, monkeypatch):
    """Intention: the keys the edge asked the build about are noted under the build's name in the runtime folder
    (a cache, written plainly - 2026-11-22: keeping it by function took 600 s of every open); the next open asks
    for none of them again and answers the same."""
    from warp2.record.evidence import Evidence
    from warp2.store.small_kg.edge import KEYS_NOTE
    from warp2.store.small_kg.kg import SmallKG
    from warp2.tags.lane import open_lane
    state, keys = written
    home = state / "store"
    first = Store(state)
    from warp2.record.stop import runtime_dir
    note = runtime_dir() / "small_kg" / current_build(home) / KEYS_NOTE
    assert note.is_file() and note.read_bytes()[:1] == b"{"
    answers = [_ids(first.current(subject=subject)) for subject in THINGS]
    standing = [first.has_key(key, live=True) for key in keys]
    first.close()
    asked, asking = [], SmallKG.folded_standing
    monkeypatch.setattr(SmallKG, "folded_standing", lambda kg, wanted: asked.extend(wanted) or asking(kg, wanted))
    again = SmallKG(home, open_lane(home), Evidence(home / "evidence"))
    try:
        assert asked == []
        assert [_ids(again.current(subject=subject)) for subject in THINGS] == answers
        assert [again.has_key(key, live=True) for key in keys] == standing
    finally:
        again.close()
