# WARP3/warp2/record/tests/test_util.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_util.py
#  Used by   : pytest.
#  Uses      : warp2/util.py.
#  Description:
#    The four primitives, held to being the SAME four everywhere: one clock
#    format, one canonical form, one digest, one write that cannot tear.
#  User intention (Andrew):
#    Clean — one owner per thing. These tests are what stop a second
#    canonicaliser being added later without anyone noticing the digests moved.
# ============================================================================
from __future__ import annotations

import json

from warp2 import util


def test_the_clock_is_utc_and_carries_its_offset():
    stamp = util.now_iso()
    assert stamp.endswith("+00:00")
    assert "T" in stamp


def test_the_canonical_form_is_stable_across_key_order():
    a = {"b": 2, "a": 1}
    b = {"a": 1, "b": 2}
    assert util.canonical(a) == util.canonical(b)
    assert json.loads(util.canonical(a)) == {"a": 1, "b": 2}


def test_the_canonical_form_never_raises_on_something_json_cannot_hold():
    class Odd:
        pass

    # Intention: the recorder must not be the thing that crashes the run. An
    # unserialisable value becomes text, not an exception.
    assert util.canonical({"x": Odd()}).startswith("{")


def test_an_atomic_write_leaves_no_temporary_behind(tmp_path):
    target = tmp_path / "nested" / "file.json"
    util.atomic_write_bytes(target, b'{"ok":true}')
    assert target.read_bytes() == b'{"ok":true}'
    assert [p.name for p in target.parent.iterdir()] == ["file.json"]


def test_a_failed_write_does_not_replace_the_good_file(tmp_path, monkeypatch):
    target = tmp_path / "file.json"
    util.atomic_write_bytes(target, b"first")

    def _boom(*_a, **_k):
        raise OSError("disk went away")

    monkeypatch.setattr(util.os, "replace", _boom)
    try:
        util.atomic_write_bytes(target, b"second")
    except OSError:
        pass
    # Intention: either wholly there or not there at all. A half-written record
    # that looks whole is the failure this exists to prevent.
    assert target.read_bytes() == b"first"
    assert [p.name for p in target.parent.iterdir()] == ["file.json"]
