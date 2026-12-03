# WARP3/warp2/vault/mined/tests/test_out_of_core_shifted_parts_joins_and_guided_frontier.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/tests/test_out_of_core_shifted_parts_joins_and_guided_frontier.py
#  Used by   : pytest.
#  Uses      : warp2/vault/mined/{frontier,points,rule,shifts,yields}.py; warp2/pieces_book/{named,run,vault_way}.py; numpy.
#  Description:
#    PROVES THE THREE CONTINUAL-IMPROVEMENT UPGRADES:
#      1. Out-of-core operation: VAULT_NEAR, VAULT_PART and VAULT_SHIFT_PART
#         still compress and round-trip identically when free RAM is 0 and
#         points.everything() returns None (no RAM wall).
#      2. All reversible shifts on sub-parts (TURN, UP, TIMES, FROM_TEN) and
#         two-part decimal joins (VAULT_JOIN) compress and round-trip without
#         needing the vault on the reader side.
#      3. Exact integer bit-length above 2^53 (no float64 rounding).
#      4. Compression yield feedback guides frontier.next_group / after to
#         explore proven high-yield settings first without repeating them.
#  User intention (Andrew, 2026-11-20): "a compression system that continualy
#    improves by the mapping of a mathmatical space", taking only what is
#    needed out of storage as needed.
# ============================================================================
"""Tests for out-of-core vault lookups, shifted sub-parts, two-part joins, exact bit lengths, and guided frontier."""
from __future__ import annotations

import numpy as np

from warp2.pieces_book import vault_way
from warp2.pieces_book.cut import bytes_of
from warp2.pieces_book.named import NAMES, VAULT_JOIN, VAULT_NEAR, VAULT_PART, VAULT_SHIFT_PART
from warp2.pieces_book.run import give_back, keep_folder
from warp2.vault.mined import frontier, points, rule, shifts, yields

QUIET = lambda *_args, **_kw: None


def test_exact_bit_length_above_2_to_53():
    """Intention: _bits must match Python int.bit_length() even above float64's 2^53 precision limit."""
    vals = [0, 1, 2, 7, 8, (1 << 53) - 1, 1 << 53, (1 << 53) + 1, (1 << 62) - 1]
    got = points._bits(np.array(vals, dtype=np.int64)).tolist()
    assert got == [v.bit_length() for v in vals]


def test_out_of_core_nearest_and_parts_work_when_vault_exceeds_free_ram(tmp_path, monkeypatch):
    """Intention: when free_bytes() is too small to load the whole vault into RAM, VAULT_NEAR and VAULT_PART still
    work shard-by-shard from disk and round-trip identically."""
    home = tmp_path / "mined"
    base = [(n, p) for n, p in rule.paying(2, 2, 314159) if p[4] == 0 and 10 ** 16 < n < 10 ** 18]
    assert len(base) >= 3
    # Write as two separate shards to exercise multi-shard out-of-core merging.
    points.add(home, [n for n, _ in base[:2]], np.array([p for _, p in base[:2]], dtype=points.PLACE))
    points.add(home, [n for n, _ in base[2:]], np.array([p for _, p in base[2:]], dtype=points.PLACE))
    near_vals = [n - (k + 2) for k, (n, _) in enumerate(base[:3])]
    part_vals = [int(str(n)[1:17]) if str(n)[1] != "0" else int(str(n)[:16]) for n, _ in base[:3]]
    wanted = near_vals + part_vals
    rng = np.random.default_rng(17)
    fields = np.array([x for v in wanted * 2 for x in (int(rng.integers(1 << 30, 1 << 31)), v)], dtype=np.int64)
    path = tmp_path / "ooc.bin"
    path.write_bytes(bytes_of(fields))
    # Force points.everything() to return None (vault exceeds free RAM).
    monkeypatch.setattr(points, "free_bytes", lambda: 0)
    assert points.everything(home) is None
    vault_way.use(home)
    try:
        rows = keep_folder(tmp_path / "with", [path], QUIET, None, (), "varint", True)
        assert all(vault_way.near(v) is not None and vault_way.made_near(*vault_way.near(v)) == v for v in near_vals)
        assert all(vault_way.part(v) is not None and vault_way.made_part(*vault_way.part(v)) == v for v in part_vals)
    finally:
        vault_way.use(None)
    plain = keep_folder(tmp_path / "without", [path], QUIET, None, (), "varint", True)
    assert rows[0]["by_ways"].get(NAMES[VAULT_NEAR], 0) > 0
    assert rows[0]["by_ways"].get(NAMES[VAULT_PART], 0) > 0
    assert rows[0]["kept"] < plain[0]["kept"]
    assert give_back(tmp_path / "with", "ooc.bin", QUIET) == path.read_bytes()


def test_shifted_subparts_cover_turn_up_times_and_from_ten(tmp_path):
    """Intention: sub-parts after TURN, UP, TIMES and FROM_TEN shifts are kept as VAULT_SHIFT_PART and read back
    with no vault."""
    home = tmp_path / "mined"
    base = []
    for starter in range(1, 300):
        for n, p in rule.paying(0, 1, starter, (0, 64)):
            if 10 ** 16 < n < 10 ** 18 and str(n)[2] != "0":
                base.append((n, p))
                if len(base) >= 2:
                    break
        if len(base) >= 2:
            break
    assert len(base) >= 2
    points.add(home, [n for n, _ in base], np.array([p for _, p in base], dtype=points.PLACE))
    t0 = str(base[0][0])
    sub15 = int(t0[:15])
    wanted = [
        shifts.shifted(shifts.TURN, 2, sub15) + 3,
        shifts.shifted(shifts.UP, 3, sub15) - 2,
        shifts.shifted(shifts.TIMES, 3, sub15) + 1,
        shifts.shifted(shifts.FROM_TEN, 0, sub15) - 4,
    ]
    rng = np.random.default_rng(23)
    fields = np.array([x for v in wanted * 2 for x in (int(rng.integers(1 << 30, 1 << 31)), v)], dtype=np.int64)
    path = tmp_path / "shifted_parts.bin"
    path.write_bytes(bytes_of(fields))
    vault_way.use(home)
    try:
        rows = keep_folder(tmp_path / "with", [path], QUIET, None, (), "varint", True)
        for v in wanted:
            sp = vault_way.shift_part(v)
            assert sp is not None and vault_way.made_shift_part(*sp) == v
    finally:
        vault_way.use(None)
    plain = keep_folder(tmp_path / "without", [path], QUIET, None, (), "varint", True)
    assert rows[0]["by_ways"].get(NAMES[VAULT_SHIFT_PART], 0) > 0
    assert rows[0]["kept"] < plain[0]["kept"]
    assert give_back(tmp_path / "with", "shifted_parts.bin", QUIET) == path.read_bytes()


def test_two_part_join_builds_a_field_from_two_smaller_vault_parts(tmp_path):
    """Intention: a large field built by joining two sub-parts from cheap 1-digit-seed vault numbers is kept as
    VAULT_JOIN and read back identically without the vault."""
    home = tmp_path / "mined"
    # Find cheap 1-digit-seed paying points (>= 10 digits) so two places + compact specs beat an 18-digit literal.
    cheap = []
    for starter in range(1, 300):
        for n, p in rule.paying(0, 1, starter, (0, 32)):
            if n >= 10 ** 10 and rule.size(p) <= 13:
                cheap.append((n, p))
                if len(cheap) >= 4:
                    break
        if len(cheap) >= 4:
            break
    assert len(cheap) >= 2
    points.add(home, [n for n, _ in cheap], np.array([p for _, p in cheap], dtype=points.PLACE))
    a_part = int(str(cheap[0][0])[-9:])
    b_part = int(str(cheap[1][0])[-9:])
    if a_part < 10 ** 8:
        a_part = int(str(cheap[0][0])[:9])
    if b_part < 10 ** 8:
        b_part = int(str(cheap[1][0])[:9])
    joined_val = a_part * (10 ** 9) + b_part
    assert joined_val.bit_length() >= 58
    rng = np.random.default_rng(31)
    fields = np.array([x for v in [joined_val] * 4 for x in (int(rng.integers(1 << 30, 1 << 31)), v)], dtype=np.int64)
    path = tmp_path / "join.bin"
    path.write_bytes(bytes_of(fields))
    vault_way.use(home)
    try:
        rows = keep_folder(tmp_path / "with", [path], QUIET, None, (), "varint", True)
        jp = vault_way.join(joined_val)
        assert jp is not None and vault_way.made_join(*jp) == joined_val
    finally:
        vault_way.use(None)
    assert rows[0]["by_ways"].get(NAMES[VAULT_JOIN], 0) > 0
    assert give_back(tmp_path / "with", "join.bin", QUIET) == path.read_bytes()


def test_compression_hits_guide_the_frontier_to_high_yield_settings_first(tmp_path):
    """Intention: winning vault hits feed back into yields.json, and frontier.next_group / after visit high-yield
    settings first before sweeping the rest without repeating them."""
    home = tmp_path / "mined"
    base = [(n, p) for n, p in rule.paying(2, 2, 314159) if p[4] == 0 and 10 ** 16 < n < 10 ** 18]
    assert base
    points.add(home, [n for n, _ in base], np.array([p for _, p in base], dtype=points.PLACE))
    vault_way.use(home)
    try:
        vault_way.look(np.array([base[0][0], base[0][0] - 3], dtype=np.int64))
    finally:
        vault_way.use(None)
    recorded = yields.read(home)
    assert int(recorded["hits"].get("2", 0)) >= 1
    assert int(recorded["saved"].get("2", 0)) > 0
    # Also record a lower-yield setting 5.
    yields.record_hits(home, {5: (1, 1)})
    start = frontier.next_group({"level": 0, "digits": 1, "setting": 0, "starter": 0, "row": 0}, home)
    assert start["setting"] == 2
    assert start["priority"][:2] == [2, 5]
    # Advance past the last starter of setting 2 -> should go to setting 5, then 0, 1, 3 (skipping 2), 4, 6 (skipping 5).
    seen = [start["setting"]]
    cur = start
    for _ in range(6):
        cur = dict(cur, starter=rule.starters(cur["digits"]) - 1)
        cur = frontier.after(cur, home)
        seen.append(cur["setting"])
    assert seen == [2, 5, 0, 1, 3, 4, 6]
