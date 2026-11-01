# WARP2/warp2/vault/tests/test_capture.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/vault/tests/test_capture.py
#  Used by   : pytest.
#  Uses      : warp2/vault/capture.py, warp2/vault/reader.py, warp2/vault/verify.py.
#  Description:
#    Holds the write side to the only thing that matters about it: what the
#    read-only reader gets back is byte-identical to what went in — and the
#    vault can say what has drifted since.
#  User intention (Andrew):
#    Whole trees archived, verified, restorable. WARP's capture worked
#    perfectly, once, on 2026-07-17, and was never compared to anything again.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.vault.capture import capture, drifted
from warp2.vault.reader import Vault, VaultError
from warp2.vault.verify import verify_objects, verify_references


def _tree(tmp_path):
    source = tmp_path / "source"
    (source / "pkg" / "deep").mkdir(parents=True)
    (source / "pkg" / "thing.py").write_text("def hold(n):\n    return max(1, n)\n",
                                             encoding="utf-8")
    (source / "pkg" / "deep" / "notes.md").write_text("# notes\n", encoding="utf-8")
    (source / "big.bin").write_bytes(bytes(range(256)) * 400)
    (source / "__pycache__").mkdir()
    (source / "__pycache__" / "junk.pyc").write_bytes(b"skip me")
    return source


def test_what_goes_in_comes_back_byte_for_byte(tmp_path):
    """Intention: the whole promise of an archive, and the only test of it that
    means anything — the READ-ONLY reader, unchanged, gets back exactly what
    the writer put there."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    made = capture(vault, source, name="tree")
    assert made["errors"] == []
    assert made["files"] == 3          # __pycache__ was not walked into

    held = Vault(vault)
    try:
        assert held.read("tree", "pkg/thing.py") == (source / "pkg" / "thing.py").read_bytes()
        assert held.read("tree", "big.bin") == (source / "big.bin").read_bytes()
        assert held.counts()["errors"] == 0
        back = held.restore("tree", "pkg/deep/notes.md", tmp_path / "out" / "notes.md")
        assert back.read_bytes() == (source / "pkg" / "deep" / "notes.md").read_bytes()
    finally:
        held.close()


def test_the_verifier_written_for_the_old_vault_passes_this_one(tmp_path):
    """Intention: one format, one place. A writer with its own copy of the pack
    format is a second definition, and the day they diverge is the day the only
    copy of something becomes unreadable."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    capture(vault, source, name="tree")
    held = Vault(vault)
    try:
        checked = verify_objects(held, seconds=20.0)
        assert checked["failed"] == []
        assert checked["checked"] > 0 and checked["ok"] == checked["checked"]
        assert checked["done"] is True
        # And every captured file's chunks are actually in the index.
        assert verify_references(held, "tree", seconds=20.0)["missing"] == []
    finally:
        held.close()


def test_the_same_bytes_are_stored_once(tmp_path):
    """Intention: CONTENT-ADDRESSED, and this is what makes a re-capture cheap
    enough to actually do. WARP's 691,585 entries became 645,951 objects —
    45,634 saved — and its capture still ran only once."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    (source / "copy_of_thing.py").write_text("def hold(n):\n    return max(1, n)\n",
                                             encoding="utf-8")
    made = capture(vault, source, name="tree")
    assert made["already_had"] >= 1
    held = Vault(vault)
    try:
        assert held.read("tree", "copy_of_thing.py") == held.read("tree", "pkg/thing.py")
    finally:
        held.close()


def test_capturing_again_stores_only_what_changed(tmp_path):
    """Intention: "archive again" has to be minutes rather than a day, or it is
    never done a second time — which is exactly what happened."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    capture(vault, source, name="tree")
    again = capture(vault, source, name="tree")
    assert again["objects"] == 0            # nothing new to store
    assert again["stored"] == 0
    assert again["files"] == 3              # but everything is still accounted for


def test_a_capture_says_what_it_could_not_read_rather_than_stopping(tmp_path):
    """Intention: a tree with one unreadable file must still be archived, and
    the file that could not be read must be named. WARP recorded zero errors
    over 691,585 entries and kept the column for exactly this."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    locked = source / "locked.bin"
    locked.write_bytes(b"secret")
    locked.chmod(0o000)
    try:
        made = capture(vault, source, name="tree")
    finally:
        locked.chmod(0o644)
    if made["errors"]:                       # root can read anything; skip if so
        assert made["errors"][0]["path"] == "locked.bin"
    held = Vault(vault)
    try:
        assert held.read("tree", "pkg/thing.py")     # the rest is still there
    finally:
        held.close()


def test_the_vault_can_say_what_has_drifted_since(tmp_path):
    """Intention: THE PART WARP NEVER BUILT. Its capture ran once, correctly,
    and was never compared to anything again — and a capture nobody compares
    against the source is a claim that ages silently."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    capture(vault, source, name="tree")
    assert drifted(vault, "tree")["says"] == "tree still matches what was captured"

    (source / "pkg" / "thing.py").write_text("def hold(n):\n    return n\n",
                                             encoding="utf-8")
    (source / "brand_new.txt").write_text("hello\n", encoding="utf-8")
    (source / "pkg" / "deep" / "notes.md").unlink()

    moved = drifted(vault, "tree")
    assert moved["changed"] == ["pkg/thing.py"]
    assert moved["new"] == ["brand_new.txt"]
    assert moved["gone"] == ["pkg/deep/notes.md"]
    assert "3 difference(s)" in moved["says"]


def test_drift_says_so_when_the_source_is_not_there_to_compare(tmp_path):
    """Intention: an archive outliving its source is the normal case, and
    "cannot compare" is a real answer rather than a failure."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    capture(vault, source, name="tree")
    said = drifted(vault, "tree", source=tmp_path / "gone")
    assert said["reachable"] is False and "not there to compare" in said["says"]
    with pytest.raises(VaultError):
        drifted(vault, "no-such-root")


def test_a_fingerprint_is_the_same_for_the_same_tree(tmp_path):
    """Intention: two captures of the same tree produce the same mark, so "has
    anything moved" is one comparison rather than a walk. WARP computed this
    and then never compared it to anything."""
    source, vault = _tree(tmp_path), tmp_path / "vault"
    first = capture(vault, source, name="tree")
    again = capture(vault, source, name="tree")
    assert first["fingerprint"] == again["fingerprint"]

    (source / "pkg" / "thing.py").write_text("changed\n", encoding="utf-8")
    assert capture(vault, source, name="tree")["fingerprint"] != first["fingerprint"]
