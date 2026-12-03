# WARP3/projects/behemoth_eye/eye/tests/test_a_book_concept_the_layer_lacks_is_joined.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_book_concept_the_layer_lacks_is_joined.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/keeping.py (rejoin_unnamed, save, file_stamp, REJOINED, APART, PAIRS),
#              eye/activation.py (ActivationLayer).
#  Description:
#    train_eye 19520 (2026-11-19, Codex-527..530): the saved concept book held 55 names the concept activation
#    layer had no place for, and teaching one raised ValueError in PopPair.index. (1) A loaded Eye joins every
#    book concept the layer lacks, keeps every class it had in its place, and writes one line naming them and the
#    process. (2) A save writes an activation file again when another process has written it since, so the
#    eye.pt it writes never goes beside another process's layer. Both fail on the old code (no rejoin_unnamed;
#    an unchanged fingerprint skipped the write).
#  User intention (Andrew, 2026-10-25): "Concept pairs are SAVED AND RETRAINED, not thrown away".
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.activation import ActivationLayer  # noqa: E402

NAME = "decide: give_update_test_coding_rules: give"


class _Book:
    """Intention: a concept book with the given names."""

    def __init__(self, names) -> None:
        self.pairs = {n: object() for n in names}


class _Eye:
    """Intention: the parts of an Eye the rejoin and the save read."""

    def __init__(self, book, layer_names) -> None:
        self.concepts = _Book(book)
        self.concept_activation = ActivationLayer("concepts", 4)
        for n in layer_names:
            self.concept_activation.join(n)
        self.written = {}


def test_a_book_concept_the_layer_lacks_is_joined_and_written_down(tmp_path: Path) -> None:
    """Intention: the missing name gets a place; the old places stay; one line says which and who."""
    eye = _Eye(["a", "b", NAME], ["a", "b"])
    before = list(eye.concept_activation.pair.classes)
    joined = keeping.rejoin_unnamed(eye, tmp_path)
    assert joined == [NAME]
    classes = eye.concept_activation.pair.classes
    assert classes[:len(before)] == before and NAME in classes
    assert eye.concept_activation.pair.index(NAME) == len(before)
    line = json.loads((tmp_path / keeping.REJOINED).read_text(encoding="utf-8").splitlines()[0])
    assert line["joined"] == [NAME] and line["pid"] and line["layer_classes_before"] == len(before)
    assert keeping.rejoin_unnamed(eye, tmp_path) == []


def test_an_activation_file_another_process_wrote_is_written_again(tmp_path: Path, monkeypatch) -> None:
    """Intention: the second save puts this Eye's layer back in its book, though its layer did not learn - another
    process's writing of it is never left in its place. 2026-11-21: the layer is kept only small; what is kept is
    watched through keep_beside_only."""
    eye = _Eye(["a"], ["a"])
    monkeypatch.setattr(keeping, "_apart",
                        lambda e: {"concept_activation": (e.concept_activation.pair, lambda: "ours")})
    monkeypatch.setattr(keeping, "_fingerprint", lambda pair: ("same",))
    monkeypatch.setattr(keeping, "kept", lambda e, apart=True: {})
    monkeypatch.setattr(keeping, "keep_home_only", lambda *a, **k: None)
    monkeypatch.setattr(keeping, "still_named", lambda e: {})
    stamps = iter(range(1, 100))
    held = {}

    def keep(target, data):
        """Intention: a stand-in book - what was kept, and a new stamp each time it is kept."""
        held[Path(target).name] = (data, next(stamps))

    monkeypatch.setattr(keeping, "keep_beside_only", keep)
    monkeypatch.setattr(keeping, "kept_beside", lambda target: Path(target).name in held)
    monkeypatch.setattr(keeping, "stamp_beside", lambda target: held.get(Path(target).name, (None, None))[1])
    eye.concepts.pairs = {}
    path = tmp_path / "eye.pt"
    keeping.save(eye, path)
    name = keeping.APART["concept_activation"]
    assert held[name][0] == "ours"
    held[name] = ("another process's layer", 99)
    keeping.save(eye, path)
    assert held[name][0] == "ours"
