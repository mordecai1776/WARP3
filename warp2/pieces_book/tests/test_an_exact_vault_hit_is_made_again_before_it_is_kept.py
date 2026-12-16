# WARP3/warp2/pieces_book/tests/test_an_exact_vault_hit_is_made_again_before_it_is_kept.py
# Pathway   : warp2/pieces_book/tests/test_an_exact_vault_hit_is_made_again_before_it_is_kept.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/vault_way.py; warp2/vault/mined/{points,rule,yields}.py; numpy; stdlib itertools.
# Description: An exact vault hit (points.find) is kept only when the rule makes its number again at the place it
#   names; a broken look-up that hands back a wrong place is dropped and counted, never kept as a file's form.
# User intention: Andrew - keep everything, measure it, show it; the zeroed look-up of part 207943 (BUILD_LOG
#   3001) showed exact hits took the place straight from the look-up with no check (BUILD_LOG 3003).
"""An exact vault hit is made again by the rule before it is kept."""
import itertools

import numpy as np

from warp2.pieces_book import vault_way
from warp2.vault.mined import points, yields
from warp2.vault.mined.rule import paying


def _two_true_points():
    """Intention: two numbers the mine really makes, with their real places."""
    return list(itertools.islice(paying(15142, 1, 659), 2))


def _ask(monkeypatch, handed: dict):
    """Intention: ask vault_way.look for the handed numbers, with the vault's look-up handing back `handed`."""
    vault_way.use(None)
    vault_way.use("a-vault")
    monkeypatch.setattr(points, "mark", lambda home: ("m", 0))
    monkeypatch.setattr(points, "find", lambda home, values: dict(handed))
    monkeypatch.setattr(yields, "record_hits", lambda home, by_setting: None)
    before = vault_way.dropped()["exact"]
    vault_way.look(np.array(list(handed), dtype=np.int64))
    return vault_way.dropped()["exact"] - before


def test_a_true_hit_is_kept(monkeypatch):
    """Intention: a hit whose place makes its number is kept, as before."""
    (number, place), _ = _two_true_points()
    assert _ask(monkeypatch, {number: place}) == 0
    assert vault_way.where(number) == place
    vault_way.use(None)


def test_a_hit_with_a_wrong_place_is_dropped_and_counted(monkeypatch):
    """Intention: a look-up that pairs a number with another number's place is not kept (old code kept it)."""
    (number, _), (_, other_place) = _two_true_points()
    assert _ask(monkeypatch, {number: other_place}) == 1
    assert vault_way.where(number) is None
    vault_way.use(None)


def test_a_place_the_mine_makes_nothing_at_is_dropped(monkeypatch):
    """Intention: a zeroed or garbled place where the rule makes no number is dropped, not raised."""
    (number, place), _ = _two_true_points()
    garbled = place[:3] + (10 ** 6, place[4])
    assert _ask(monkeypatch, {number: garbled}) == 1
    assert vault_way.where(number) is None
    vault_way.use(None)
