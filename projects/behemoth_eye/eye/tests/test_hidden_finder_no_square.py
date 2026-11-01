# WARP2/projects/behemoth_eye/eye/tests/test_hidden_finder_no_square.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_hidden_finder_no_square.py
#  Used by   : pytest; WARP2/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/hidden_finder.py; torch.
#  Description:
#    The hidden finder gives the same usual likeness, the same spread and the
#    same groups as the plain square-table way, without ever building a
#    table of every place against every place, and without restacking every
#    group for every place.
#  User intention (Andrew, 2026-10-16): "you may change the code on your
#    own" — found 2026-10-29: one chat lesson's look had 63,717 unexplained
#    places; the square table was 16 GB and the runner sat in it over an hour.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import hidden_finder as hf  # noqa: E402
from behemoth_eye.eye.hidden_finder import HiddenFinder  # noqa: E402


def _square_way(rows):
    """Intention: the plain reference — every likeness in one table."""
    unit = rows / rows.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    sims = unit @ unit.T
    off = sims[~torch.eye(rows.size(0), dtype=torch.bool)]
    return off.mean().item(), off.std().item()


def _rows(seed, n=40, width=12):
    g = torch.Generator().manual_seed(seed)
    thing = torch.randn(width, generator=g)
    near = thing + 0.1 * torch.randn(n // 2, width, generator=g)
    return torch.cat([near, torch.randn(n - n // 2, width, generator=g), torch.zeros(1, width)])


def test_usual_likeness_matches_the_square_table():
    for seed in range(4):
        rows = _rows(seed)
        mean, spread = hf._off_diagonal_likeness(rows)
        want_mean, want_spread = _square_way(rows)
        assert abs(mean - want_mean) < 1e-5 and abs(spread - want_spread) < 1e-5


def test_no_square_table_and_no_restack_per_place(monkeypatch):
    calls = []
    real = hf._alike

    def watched(a, b):
        calls.append((a.shape, b.shape))
        return real(a, b)

    monkeypatch.setattr(hf, "_alike", watched)
    stacks = []
    real_stack = torch.stack

    def counted(things, *a, **k):
        stacks.append(len(things))
        return real_stack(things, *a, **k)

    monkeypatch.setattr(hf.torch, "stack", counted)
    finder = HiddenFinder()
    rows = _rows(0, n=60)
    finder.offer("one", rows)
    finder.offer("two", _rows(1, n=60))
    square = [c for c in calls if c[0][0] > 1 and c[1][0] > 1 and c[0][0] == c[1][0]]
    assert square == [], f"a place-by-place table was built: {square}"
    # Before: one stack of all groups for every place (about 120 stacks here).
    assert sum(1 for s in stacks if s > 1) < 10, stacks


def _reference_offer(groups, rows, beyond):
    """Intention: the old per-place loop — restack and compare every place — returning each group's mean and count."""
    for row in rows:
        best, where = -2.0, None
        if groups:
            means = torch.stack([m for m, _ in groups])
            unit = means / means.norm(dim=-1, keepdim=True).clamp(min=1e-12)
            r = row / row.norm().clamp(min=1e-12)
            sims = unit @ r
            where = int(sims.argmax())
            best = float(sims[where])
        if where is not None and best > beyond:
            m, c = groups[where]
            c += 1
            groups[where] = (m + (row - m) / c, c)
        else:
            groups.append((row.clone(), 1))
    return groups


def test_the_same_groups_as_the_old_loop():
    finder = HiddenFinder()
    first, second = _rows(2, n=50), _rows(3, n=50)
    finder.offer("one", first)
    beyond = finder._beyond_usual()
    want = _reference_offer([], first, beyond)
    assert [g.count for g in finder.groups] == [c for _, c in want]
    for g, (m, _) in zip(finder.groups, want):
        assert torch.allclose(g.mean, m, atol=1e-6)
    before = [(g.mean.clone(), g.count) for g in finder.groups]
    finder.offer("two", second)
    want = _reference_offer(before, second, finder._beyond_usual())
    kept = sorted(c for _, c in want)
    got = sorted(g.count for g in finder.groups)
    assert set(got) <= set(kept) and len(got) <= len(kept)
