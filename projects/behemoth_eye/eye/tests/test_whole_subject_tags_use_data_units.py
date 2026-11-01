# WARP2/projects/behemoth_eye/eye/tests/test_whole_subject_tags_use_data_units.py
# Pathway   : WARP2 / Eye / whole-piece lesson tags.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/warp_pictures.py; numpy; pytest; stdlib types and pathlib.
# Description: whole-piece labels cover all pixel/byte positions, without
#   confusing normalized fractions with the Eye's native point coordinates.
# User intention: a subject label names the whole picture and its words;
#   full-size pictures keep their real extent (standing Eye lesson intent).
from pathlib import Path
from types import SimpleNamespace
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from behemoth_eye.eye.warp_pictures import EyePictures


def test_picture_tag_covers_every_pixel_and_preserves_label_evidence():
    """Intention: a non-square picture is tagged across its whole pixel rectangle, not one corner."""
    taken = SimpleNamespace(data=np.zeros((3, 5, 13)))
    tag = EyePictures._subject_tag("cat", taken, 0.7, "concept_score")
    assert tag[0:2] == ("cat", "data")
    assert tag[4:] == (0.7, "concept_score")
    for center, span, count in zip(tag[2], tag[3], (5, 13)):
        assert center - span / 2 == -0.5
        assert center + span / 2 == count - 0.5
    assert taken.data.shape == (3, 5, 13)


def test_words_receive_a_one_dimensional_whole_byte_tag():
    """Intention: the words route supplies its own one-dimensional extent, never picture-shaped coordinates."""
    prompt = SimpleNamespace(data=np.zeros((1, 11)))
    calls = []
    pictures = EyePictures.__new__(EyePictures)
    pictures._prompt_piece = lambda tag, subject: prompt
    pictures.warp = SimpleNamespace(eye=SimpleNamespace(see=lambda taken, **kw: calls.append((taken, kw)) or "seen"))
    assert pictures._see_words("cat", "cat") == "seen"
    assert len(calls) == 1
    assert calls[0][1]["person_tags"] == [("cat", "data", (5.0,), (11.0,), 1.0, "subject")]


def test_training_route_attaches_all_picture_labels_in_pixel_units(tmp_path):
    """Intention: subject, example labels and scored concepts all reach see with the same full picture extent."""
    path = tmp_path / "picture.bin"
    path.write_bytes(b"fixture")
    taken = SimpleNamespace(data=np.zeros((3, 5, 13)))
    calls = []

    def observe(taken, **kwargs):
        """Intention: capture the real training route's labels and stop before any model learning."""
        calls.extend(kwargs["person_tags"])
        raise RuntimeError("stop before model training")

    pictures = EyePictures.__new__(EyePictures)
    pictures._picture = lambda path, longest: (taken, None)
    pictures._concept = lambda name: name
    pictures.subject_of = lambda tag: "cat"
    pictures._asked_by = lambda *args: {}
    pictures._taxonomy = SimpleNamespace(named_in=lambda *args: [])
    pictures._balancer = SimpleNamespace()
    pictures.warp = SimpleNamespace(keep=lambda *args, **kwargs: None,
                                   eye=SimpleNamespace(named=lambda name: name, see=observe,
                                                       teach=lambda *args, **kwargs: None))
    with pytest.raises(RuntimeError, match="stop before model training"):
        pictures.train_example({"image_path": str(path), "tag": "cat", "tags": ["striped"],
                                "concept_scores": {"cat ears": 0.8}}, whole=False)
    assert [tag[5] for tag in calls] == ["subject", "example_tag", "concept_score"]
    assert [tag[4] for tag in calls] == [1.0, 1.0, 0.8]
    assert all(tag[2:4] == ((2.0, 6.0), (5.0, 13.0)) for tag in calls)
