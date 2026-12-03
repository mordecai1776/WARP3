# WARP3/warp2/store/tests/test_composite_code.py
# Pathway   : WARP3/warp2/store/tests/test_composite_code.py
# Used by   : pytest.
# Uses      : warp2/store/cookbook.py, warp2/store/store.py, warp2/util.py.
# Description: Verify composition of proven recipes and propagation of drift.
# User intention: Reuse proven code without treating a changed dependency as proven.
from __future__ import annotations

import pytest

from warp2.store.cookbook import Cookbook, DRIFTED, NotProven, SERVING
from warp2.store.store import Store
from warp2.util import sha256_hex

CODE_A = b"def clamp(val, low, high):\n    return max(low, min(val, high))\n"
CODE_B = b"def scale(val, factor):\n    return val * factor\n"


def _prove(store, artifact: str, raw: bytes) -> None:
    store.assert_fact(artifact, "has", attr="verified_by", value=f"tests/test_{artifact}.py")
    store.assert_fact(artifact, "has", attr="verified_bytes",
                      value=f"{sha256_hex(raw)}:{sha256_hex(b'tests')}")


def test_compose_two_proven_recipes(tmp_path):
    store = Store(tmp_path / "state")
    book = Cookbook(store)

    _prove(store, "pkg/clamp.py", CODE_A)
    _prove(store, "pkg/scale.py", CODE_B)

    ra = book.promote("pkg/clamp.py", body=CODE_A, summary="clamp values")["recipe"]
    rb = book.promote("pkg/scale.py", body=CODE_B, summary="scale values")["recipe"]

    # Synthesize composite recipe
    comp = book.compose_recipes(ra, rb, summary="clamped scaling pipeline")
    comp_id = comp["recipe"]

    assert comp["new"] is True
    assert comp["state"] == SERVING
    assert comp["composes"] == [ra, rb]
    assert comp_id in book.recipes()

    # Verify Knowledge Graph facts
    composite_fact = store.current(subject=comp_id, attr="composite")
    assert composite_fact and composite_fact[0]["value"] == "true"

    composes_fact = store.current(subject=comp_id, attr="composes")
    assert composes_fact and composes_fact[0]["value"] == f"{ra},{rb}"

    derives = {f["object"] for f in store.current(subject=comp_id, relation="derives")}
    assert ra in derives and rb in derives

    depends = {f["object"] for f in store.current(subject=comp_id, relation="depends_on")}
    assert ra in depends and rb in depends

    # Verify code body is valid Python
    body = book.body(comp_id)
    assert body is not None
    assert b"def clamp" in body
    assert b"def scale" in body


def test_composite_recipe_drift_propagation(tmp_path):
    store = Store(tmp_path / "state")
    book = Cookbook(store)

    _prove(store, "pkg/clamp.py", CODE_A)
    _prove(store, "pkg/scale.py", CODE_B)

    ra = book.promote("pkg/clamp.py", body=CODE_A)["recipe"]
    rb = book.promote("pkg/scale.py", body=CODE_B)["recipe"]

    comp = book.compose_recipes(ra, rb)["recipe"]
    assert book.state(comp) == SERVING

    # Invalidate / drift component B by changing verified_bytes
    store.assert_fact("pkg/scale.py", "has", attr="verified_bytes", value="different_sha:test_sha")
    assert book.state(rb) == DRIFTED

    # Composite recipe MUST now also be DRIFTED
    assert book.state(comp) == DRIFTED


def test_compose_candidates_batches_serving_recipes(tmp_path):
    store = Store(tmp_path / "state")
    book = Cookbook(store)

    _prove(store, "pkg/a.py", CODE_A)
    _prove(store, "pkg/b.py", CODE_B)

    book.promote("pkg/a.py", body=CODE_A)
    book.promote("pkg/b.py", body=CODE_B)

    composed = book.compose_candidates(limit=3)
    assert len(composed) == 1
    assert composed[0]["state"] == SERVING

    # Running again without new recipes produces no duplicates
    again = book.compose_candidates(limit=3)
    assert len(again) == 0


def test_refuse_unproven_or_self_composition(tmp_path):
    store = Store(tmp_path / "state")
    book = Cookbook(store)

    _prove(store, "pkg/a.py", CODE_A)
    ra = book.promote("pkg/a.py", body=CODE_A)["recipe"]

    # Self-composition is refused
    with pytest.raises(ValueError):
        book.compose_recipes(ra, ra)

    # Unproven recipe is refused
    with pytest.raises(NotProven):
        book.compose_recipes(ra, "recipe:nonexistent")
