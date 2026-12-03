# WARP3/projects/pop_growth_lab/tests/test_the_lab_is_a_mine_that_goes_on.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_the_lab_is_a_mine_that_goes_on.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (mine, mine_watch, best, path_run).
#  Description:
#    A reading is compared by noise that comes from the data (rows never shown; work's own spread between seeds);
#    a candidate is one setting changed and a smaller step changes less; the mine does one reading at a time -
#    the best first, then candidates, a whole seed before the next; a clear loss ends a candidate; the step
#    shrinks by square roots; the limit is where nothing is told apart, and it is worked out again when a seat
#    has more rows or a new seat comes (only the new is read); a real reading rests by itself; the mine writes
#    its next line, a watch at its limit; the watch puts the mine back on new data and gives way to a waiting run.
#  User intention (Andrew, 2026-11-27 23:02, 23:25, 23:41, 23:46): a continued mine, with mathematical limits as
#    its stopping point, worked out again when more data is found, adaptive.
# ============================================================================
"""The adaptive mine: one reading at a time, limits from the data, and it goes on."""
from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab import mine


def _reading(right=0.9, weights=50, work=1000):
    return {"right": right, "weights": weights, "nodes": 2, "work": work, "batches": 20, "ended": "at rest"}


def _seats(*sized):
    from pop_growth_lab.lab.path_run import task_named
    return [mine.Seat(name, rows, (lambda: task_named("2_corner"))) for name, rows in sized]


def _lines(standing_seats, best=None, readings=()):
    """The mine's lines: the best read on every seat and seed, and the given candidate readings."""
    rows = [{"kind": "best", "generation": 0, "key": seat.key(seed), "reading": best or _reading()} for seat in standing_seats for seed in mine.SEEDS]
    return rows + [{"kind": "reading", "generation": 0, "step": step, "said": said, "key": key, "reading": reading} for step, said, key, reading in readings]


HELD = {"settings": {}, "history": []}


def test_a_reading_is_compared_by_noise_that_comes_from_the_data():
    base = _reading()
    inside = mine.compared(_reading(right=0.91), base, 100, 10.0)            # one row in a hundred: inside sqrt(p(1-p)/n) = 0.03
    assert not inside["told_apart"] and not inside["worse"] and not inside["better"] and not inside["lost"]
    assert mine.compared(_reading(right=0.91), base, 10000, 10.0)["better"]  # the same gain on 10,000 rows is told apart: more data, smaller noise
    lower = mine.compared(_reading(right=0.89), base, 100, 10.0)
    assert lower["worse"] and not lower["lost"]                              # worse but inside the noise: not a clear loss
    assert mine.compared(_reading(right=0.70), base, 100, 10.0)["lost"] and mine.compared(_reading(weights=51), base, 100, 10.0)["lost"]
    assert mine.compared(_reading(weights=49), base, 100, 10.0)["better"]
    assert not mine.compared(_reading(work=1005), base, 100, 10.0)["worse"] and mine.compared(_reading(work=1200), base, 100, 10.0)["lost"]
    assert mine.compared(_reading(work=800), base, 100, 10.0)["better"]      # less work past its own spread


def test_work_varies_by_itself_as_much_as_the_bests_own_seeds_differ():
    seat = _seats(("a", 100))[0]
    assert mine.work_spread({seat.key(1): _reading(work=1000)}, seat) == float("inf")                     # not known until every seed is read
    assert mine.work_spread({seat.key(1): _reading(work=1000), seat.key(2): _reading(work=1100)}, seat) == 100


def test_every_candidate_is_one_setting_changed_and_a_smaller_step_changes_less():
    from pop_growth_lab.lab.path_run import task_named
    from pop_growth_lab.lab.settings import all_settings, born_config
    task = task_named("2_corner")
    was = all_settings(born_config(task))
    first = mine.candidates(task, {})
    assert len(first) > 20 and all(name in was and value != was[name] for _said, name, value in first)
    second = mine.candidates(task, {}, mine.FIRST_STEP ** 0.5)
    assert 0 < len(second) <= len(first) and not any(isinstance(value, (bool, str)) for _s, _n, value in second)
    said, name, value = first[0]
    assert all_settings(mine.configured(task, {name: value}))[name] == value and mine.configured(task, {}) is None


def test_the_best_is_read_first_then_candidates_a_whole_seed_before_the_next_and_a_clear_loss_ends_one():
    seats = _seats(("a", 100), ("b", 100))
    nothing = mine.Standing([], HELD, seats).next()
    assert nothing["do"] == "best" and nothing["seat"].name == "a" and nothing["seed"] == mine.SEEDS[0]
    first = mine.candidates(seats[0].task(), {})
    said = first[0][0]
    began = mine.Standing(_lines(seats), HELD, seats).next()
    assert began["do"] == "candidate" and began["said"] == said and began["step"] == mine.FIRST_STEP and began["seat"].name == "a"
    one = mine.Standing(_lines(seats, readings=[(2.0, said, seats[0].key(1), _reading())]), HELD, seats).next()
    assert one["said"] == said and one["seat"].name == "b" and one["seed"] == 1                         # the other seat before the next seed
    lost = mine.Standing(_lines(seats, readings=[(2.0, said, seats[0].key(1), _reading(right=0.5))]), HELD, seats)
    assert lost.state_of(2.0, said)["lost"] and lost.next()["said"] == first[1][0]                      # it is done; the next candidate is taken


def test_a_candidate_nowhere_worse_and_somewhere_better_past_the_noise_is_the_new_best(tmp_path):
    seats = _seats(("a", 100))
    said, name, value = next(offer for offer in mine.candidates(seats[0].task(), {}) if not mine.is_null(offer[1]))   # a setting that can matter
    results, where = tmp_path / "mine.jsonl", tmp_path / "BEST.json"
    rows = _lines(seats, readings=[(2.0, said, seats[0].key(seed), _reading(weights=40)) for seed in mine.SEEDS])
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    done = mine.one_reading(seats, 1.0, results, where, say=lambda line: None)
    from pop_growth_lab.lab import best
    assert done["kind"] == "won" and best.read(where)["settings"][name]["value"] == value
    assert mine.Standing(mine.lines(results), best.read(where), seats).next()["do"] == "best"            # a new best: it is read afresh


def test_the_step_shrinks_by_square_roots_and_the_limit_is_where_nothing_is_told_apart_until_there_is_more_data():
    seats = _seats(("a", 100))
    task = seats[0].task()
    quiet = lambda step: [(step, said, seats[0].key(seed), _reading()) for said, _n, _v in mine.candidates(task, {}, step) for seed in mine.SEEDS]
    at_limit = mine.Standing(_lines(seats, readings=quiet(2.0)), HELD, seats).next()
    assert at_limit["do"] == "limit" and at_limit["step"] == 2.0 and "smaller steps can show nothing" in at_limit["why"]
    said = mine.candidates(task, {})[0][0]
    loud = [(2.0, s, k, _reading(right=0.5) if s == said else r) for _st, s, k, r in quiet(2.0)]        # one change was told apart (and lost)
    on = mine.Standing(_lines(seats, readings=loud), HELD, seats).next()
    assert on["do"] == "candidate" and on["step"] == pytest.approx(2 ** 0.5)                              # so the next, smaller step is gone round
    more = _seats(("a", 400))                                                                             # the same pair now holds more rows: a new seat
    again = mine.Standing(_lines(seats, readings=quiet(2.0)), HELD, more).next()
    assert again["do"] == "best" and again["seat"].rows == 400                                            # the limit no longer stands
    grown = _seats(("a", 100), ("new", 60))                                                               # a new dataset brought a new pair
    wider = mine.Standing(_lines(seats, readings=quiet(2.0)), HELD, grown)
    assert wider.next()["do"] == "best" and wider.next()["seat"].name == "new"                            # only the new seat is read
    assert wider.state_of(2.0, said)["read"] == len(mine.SEEDS)                                           # what was read on the old seat stands


def test_a_setting_that_cannot_matter_is_never_made_the_best_and_is_counted(tmp_path):
    from pop_growth_lab.lab import best
    seats = _seats(("a", 100))
    offered = mine.candidates(seats[0].task(), {})
    said, name, value = next(offer for offer in offered if mine.is_null(offer[1]))
    assert mine.is_null("data.image_size") and not mine.is_null("train.learning_rate")
    results, where = tmp_path / "mine.jsonl", tmp_path / "BEST.json"
    rows = _lines(seats, readings=[(2.0, said, seats[0].key(seed), _reading(weights=40)) for seed in mine.SEEDS])   # it "wins" by noise
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    assert mine.Standing(mine.lines(results), HELD, seats).next()["do"] == "won"
    done = mine.one_reading(seats, 1.0, results, where, say=lambda line: None)
    assert done["kind"] == "null won" and best.read(where)["settings"] == {}                 # said, not made the best
    after = mine.Standing(mine.lines(results), HELD, seats)
    assert after.state_of(2.0, said)["lost"] and after.next().get("said") != said             # and it is done
    assert "passed as better in 1" in mine.said_where(mine.lines(results), HELD, seats)


def test_a_real_reading_rests_by_itself_and_ends_at_once_when_it_has_spent_more_work_than_the_best():
    from pop_growth_lab.lab.path_run import task_named
    task = task_named("2_corner")
    reading = mine.read(task, 1, {}, cap=4.0)
    assert reading["ended"] in ("at rest", "the cap") and 0.0 <= reading["right"] <= 1.0 and reading["work"] > 0 and reading["weights"] > 0
    over = mine.read(task, 1, {}, cap=4.0, work_bound=0.0)
    assert over["ended"] == "more work than the best" and over["batches"] < reading["batches"]


def test_the_mine_writes_its_next_line_and_at_its_limit_leaves_a_watch(tmp_path, monkeypatch):
    seats, results, where, steps = _seats(("a", 100)), tmp_path / "mine.jsonl", tmp_path / "BEST.json", tmp_path / "steps.txt"
    steps.write_text("# the list\r\n", encoding="utf-8", newline="")
    done = mine.main(0.5, 1.0, say=lambda line: None, seats=seats, results=results, best_path=where, steps=steps)
    assert done[0]["kind"] == "best" and (tmp_path / "MINE.md").exists()
    assert steps.read_text(encoding="utf-8").splitlines()[-1].endswith("|pop_growth_lab.lab.mine|0.5|1")
    task = seats[0].task()
    rows = _lines(seats, readings=[(2.0, said, seats[0].key(seed), _reading()) for said, _n, _v in mine.candidates(task, {}) for seed in mine.SEEDS])
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    done = mine.main(60.0, 1.0, say=lambda line: None, seats=seats, results=results, best_path=where, steps=steps)
    assert len(done) == 1 and done[0]["kind"] == "limit" and "|pop_growth_lab.lab.mine_watch|60|1" in steps.read_text(encoding="utf-8").splitlines()[-1]
    assert "The mine is at its limit" in (tmp_path / "MINE.md").read_text(encoding="utf-8")


def test_the_watch_puts_the_mine_back_when_there_is_more_data_and_gives_way_to_a_waiting_run(tmp_path):
    from pop_growth_lab.lab import mine_watch
    seats, results, steps, done = _seats(("a", 100)), tmp_path / "mine.jsonl", tmp_path / "steps.txt", tmp_path / "done.txt"
    task = seats[0].task()
    rows = _lines(seats, readings=[(2.0, said, seats[0].key(seed), _reading()) for said, _n, _v in mine.candidates(task, {}) for seed in mine.SEEDS])
    results.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    steps.write_text("# the list\r\n", encoding="utf-8", newline="")
    rested = []
    def rest(seconds):
        rested.append(seconds)
        steps.write_text(steps.read_text(encoding="utf-8") + "a new run|pop_growth_lab.lab.plug_run|10|1\r\n", encoding="utf-8", newline="")
    ended = mine_watch.main(60.0, 1.0, say=lambda line: None, results=results, best_path=tmp_path / "BEST.json", steps=steps, done=done, seats=seats, rest=rest)
    assert ended == "gave way" and len(rested) == 1 and "|pop_growth_lab.lab.mine_watch|60|1" in steps.read_text(encoding="utf-8").splitlines()[-1]
    done.write_text("a new run|pop_growth_lab.lab.plug_run|10|1\n", encoding="utf-8")
    ended = mine_watch.main(60.0, 1.0, say=lambda line: None, results=results, best_path=tmp_path / "BEST.json", steps=steps, done=done,
                            seats=_seats(("a", 400)), rest=rest)                                          # the pair holds more rows now
    assert ended == "the data changed" and steps.read_text(encoding="utf-8").splitlines()[-1].endswith("|pop_growth_lab.lab.mine|60|1")
