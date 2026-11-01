# WARP2/projects/behemoth_eye/eye/picture_head/tests/test_head_reality.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/tests/test_head_reality.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye), eye/picture_head (PictureHead, known,
#              reality, through); numpy.
#  Description:
#    The head's reality readings, each known or unknown: a picture the Eye
#    looks at has in its record each kind's numbers, its depth and its
#    temperature, and the data is untouched; anything never taught is said
#    unknown with why, never guessed; depth is known where the depth pair's
#    two drawings agree, with its near, middle and far distances; the
#    temperature pair, once taught measured temperatures, says them; what the
#    head could not tell is kept to learn from, but not on a quiet look; the
#    head keeps all of it.
#  User intention (Andrew, 2026-10-27): "Make sure things like depth and
#    temperature are in there as well"; "There should also be something for
#    those when they are unknown". BUILD_LOG 820.
# ============================================================================
from __future__ import annotations


def test_numpy_certainty_readings_keep_native_json_booleans():
    """Intention (Codex-205): known flags from trained NumPy certainty values serialize without a custom JSON
    converter; known/unknown and never-taught semantics remain identical to Python certainty values."""
    import json
    import numpy as np
    from projects.behemoth_eye.eye.picture_head.known import said
    for taught, certainty in ((True, 0.9), (True, 0.1), (False, 0.9)):
        result = said(np.float32(0.2), np.float32(certainty), taught)
        assert type(result["known"]) is bool
        assert result["known"] is (taught and certainty >= 0.75)
        assert json.loads(json.dumps(result)) == result

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads import Metadata, Origin  # noqa: E402
from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402
from behemoth_eye.eye.picture_head.known import said  # noqa: E402
from behemoth_eye.eye.picture_head.reality import TemperatureReality  # noqa: E402
from behemoth_eye.eye.picture_head.through import READ_BY_HEAD  # noqa: E402


def _picture(high=24, wide=32, turn=0):
    """Intention: a small colour picture."""
    return np.random.default_rng(turn).random((3, high, wide))


def _taken(eye, picture, source="camera/p.png"):
    """Intention: a picture as the Eye's picture head takes it in."""
    return eye.heads.take("picture", np.asarray(picture, dtype=np.float32),
                          Metadata("picture", origin=Origin(source=source, how="captured")))


class _Depth:
    """Intention: a stand-in depth pair drawing known maps: the same both times on the left half, apart on the right."""

    def draw_depth(self, eye, taken, seed=0):
        _, high, wide = taken.data.shape
        metres = np.full((high, wide), 2.0)
        metres[:, wide // 2:] = 2.0 if seed == 0 else 30.0
        return metres


def test_a_looked_at_picture_says_its_kinds_depth_and_temperature_and_its_data_is_untouched():
    """Intention: every reading is in the record; untaught ones are unknown with why (never a guessed value)."""
    eye = Eye(device="cpu")
    eye.picture_head.join("lens bending")
    picture = _picture()
    made = eye._through_head(_taken(eye, picture), reality=True, quiet=True)
    assert np.allclose(made.data, picture.astype(np.float32)), "only read: the picture is the same"
    read = made.metadata.origin.extra[READ_BY_HEAD]
    lens = read["kinds"]["lens bending"]["numbers"]
    assert set(lens) == {"main bend", "second bend", "middle down", "middle across", "tilt down", "tilt across"}
    assert all(not v["known"] and "value" not in v and v["why"] == "never taught" for v in lens.values())
    assert read["depth"] == {"known": False, "sure": 0.0, "why": "the Eye has no depth pair here"}
    assert read["temperature"]["known"] is False and "never taught" in read["temperature"]["why"]
    assert made.metadata.origin.source == "camera/p.png" and made.metadata.origin.how == "captured"


def test_a_value_is_known_only_when_its_pair_was_taught_and_its_halves_agree():
    """Intention: known needs both; otherwise it says why."""
    assert said(0.4, 0.9, True) == {"known": True, "sure": 0.9, "value": 0.4}
    assert said(0.4, 0.5, True)["why"] == "its two halves disagree" and not said(0.4, 0.5, True)["known"]
    assert said(0.4, 0.99, False)["why"] == "never taught"


def test_depth_is_known_where_the_depth_pairs_two_drawings_agree():
    """Intention: the share known, and the near, middle and far metres over only what is known."""
    eye = Eye(device="cpu")
    eye.picture_head.depth.source = lambda: _Depth()
    depth = eye.picture_head.read(eye, _picture(), None)["depth"]
    assert depth["known"] and abs(depth["known share"] - 0.5) < 0.05
    assert depth["near m"] == depth["middle m"] == depth["far m"] == 2.0


def test_the_temperature_pair_says_temperatures_once_taught_measured_ones():
    """Intention: untaught it says unknown; taught a picture's measured temperatures it says them, near the truth."""
    temperature = TemperatureReality("cpu")
    picture = _picture(16, 16, 3)
    assert not temperature.read(picture)["known"]
    for _ in range(150):
        temperature.teach(picture, np.full((16, 16), 300.0))
    got = temperature.read(picture)
    assert got["known"] and 150.0 < got["middle K"] < 600.0
    again = TemperatureReality.restore(temperature.kept(), "cpu")
    assert again.lessons == 150 and again.read(picture)["middle K"] == got["middle K"]


def test_what_the_head_could_not_tell_is_kept_to_learn_from_but_not_on_a_quiet_look(tmp_path):
    """Intention: an untaught reading is kept with the piece's source, by name; a quiet look keeps nothing; kept with
    the head."""
    eye = Eye(device="cpu")
    eye.picture_head.join("lens bending")
    eye._through_head(_taken(eye, _picture()), reality=True, quiet=True)
    assert eye.picture_head.unknowns.counts == {}
    eye._through_head(_taken(eye, _picture(), "camera/q.png"), reality=True, quiet=False)
    unknowns = eye.picture_head.unknowns
    assert unknowns.counts["depth"] == 1 and unknowns.counts["temperature"] == 1
    assert unknowns.counts["lens bending: main bend"] == 1
    assert unknowns.pieces["temperature"][-1]["source"] == "camera/q.png"
    again = PictureHead.restore(eye.picture_head.kept(), "cpu")
    assert again.unknowns.counts == unknowns.counts


def test_a_picture_the_eye_sees_goes_through_the_heads_reading():
    """Intention: Eye.see reads the picture through the head (its record has what the head read)."""
    eye = Eye(device="cpu")
    eye.picture_head.join("lens bending")
    seen = []
    original = eye.picture_head.read
    eye.picture_head.read = lambda *a, **k: seen.append(1) or original(*a, **k)
    eye.see(_taken(eye, _picture()), quiet=True)
    assert seen == [1]
