# WARP3/projects/behemoth_eye/eye/picture_head/tests/test_picture_head.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/tests/test_picture_head.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye), eye/picture_head, eye/errors (ErrorConcept,
#              LessonWell), eye/warp_eye.py (WarpEye); numpy, torch.
#  Description:
#    The picture head is part of the Eye and made of concept pairs: a kind
#    joins as a concept of the head's book (the Eye's ConceptBook and
#    ConceptPair, reading the picture itself) with its reading and
#    true-picture pairs, and joins the head's activation layer; its is /
#    is-not pair learns to tell a shown picture from its true one; an
#    unpassed kind never changes what the Eye sees; passed kinds that the
#    layer chooses and that fire fix the picture into a new derived piece,
#    each fed what the one before made; a kind found from data is a hidden
#    concept; the head is kept beside the Eye and comes back; a picture
#    file's lens, camera and compression go in its record and are read.
#  User intention (Andrew, 2026-10-27): "it should all use concept pairs for
#    all of these and these should act as the picture head"; "just get it
#    done". BUILD_LOG 816.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.error_concept import ErrorConcept  # noqa: E402
from behemoth_eye.eye.errors.lesson_well import LessonWell, Place  # noqa: E402
from behemoth_eye.eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads import Metadata, Origin  # noqa: E402
from behemoth_eye.eye.picture_head import HeadFiring, PictureHead  # noqa: E402
from behemoth_eye.eye.picture_head.book import HeadBook  # noqa: E402
from behemoth_eye.eye.picture_head.through import MADE_TRUE  # noqa: E402


def _blobs(high, wide, turn):
    """Intention: soft coloured blobs at random places, a new picture each turn."""
    rng = np.random.default_rng(turn)
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    out = np.zeros((3, high, wide))
    for _ in range(30):
        cy, cx, size = rng.uniform(0, high), rng.uniform(0, wide), rng.uniform(1.5, 4)
        out += rng.uniform(-0.4, 0.4, 3)[:, None, None] * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * size * size))
    return np.clip(0.5 + out, 0.0, 1.0)


def _taken(eye, picture, source="camera/p.png"):
    """Intention: a picture as the Eye's picture head takes it in."""
    return eye.heads.take("picture", np.asarray(picture, dtype=np.float32),
                          Metadata("picture", origin=Origin(source=source, how="captured")))


class _Fixed:
    """Intention: a stand-in true-picture part that makes a known change, to follow what the head does with it."""

    def __init__(self, add):
        self.add, self.numbers = float(add), ("strength", "how much")

    def read_numbers(self, picture, metadata=None):
        return np.array([self.add, abs(self.add)])

    def correct(self, picture, high, wide):
        return np.clip(picture + self.add, 0.0, 1.0)


def test_a_kind_joins_as_a_concept_of_the_head_with_its_pairs_and_the_activation_layer():
    """Intention: the kind is a concept of the head's book (the Eye's own ConceptBook, kind "concept", defined), the head
    holds its reading and true-picture pairs, and the activation layer can choose it; a kept concept is carried in."""
    eye = Eye(device="cpu")
    head = eye.picture_head
    part = head.join("lens bending")
    assert isinstance(head.book, HeadBook) and head.book.pairs["lens bending"].kind == "concept"
    assert "lens" in head.book.pairs["lens bending"].definition
    assert isinstance(part, ErrorConcept) and part.reading.name == "error:lens bending:reading"
    assert "lens bending" in head.activation.kinds()
    carried = ErrorConcept("lens bending", device="cpu")
    carried.lessons = 41
    assert PictureHead("cpu").join("lens bending", parts=carried).lessons == 41


def test_its_is_or_is_not_pair_learns_to_tell_a_shown_picture_from_its_true_one():
    """Intention: taught the shown picture is the kind and the true one is not, it says "is" more on bent pictures it was
    never taught than on their true pictures."""
    from behemoth_eye.eye.errors.lesson_well import to_size
    head, well = PictureHead("cpu"), LessonWell()
    for i in range(60):
        head.teach(well.lesson(Place(strength=i % 2), _blobs(40, 48, i), f"f{i}"))
    right = 0
    concept = head.book.pairs["lens bending"]
    for i in range(10):
        lesson = well.lesson(Place(strength=i % 2), _blobs(40, 48, 900 + i), f"t{i}")
        shown = HeadFiring.strength(concept, HeadFiring.state(to_size(lesson.shown, 40, 48)))
        true = HeadFiring.strength(concept, HeadFiring.state(lesson.truth))
        right += int(shown > true)
    assert right >= 8


def test_an_unpassed_kind_never_changes_what_the_eye_sees():
    """Intention: until a kind has passed its lessons, a picture comes through the head as itself."""
    eye = Eye(device="cpu")
    eye.picture_head.join("lens bending")
    taken = _taken(eye, _blobs(24, 32, 1))
    assert eye.picture_head.through(eye, taken) is taken


def _two_passed(eye, monkeypatch):
    """Intention: two passed kinds with known changes, the layer choosing both; the head judges a picture nearer
    reality the nearer its mean is to 0.6 (a stand-in for its concepts' firing)."""
    from behemoth_eye.eye.picture_head.through import HeadThrough
    head = eye.picture_head
    # (BUILD_LOG 876: kinds that move no pixel, so the floor — too faint to show — does not apply to these tiny pictures.)
    for kind, add in (("white balance", 0.1), ("other", 0.2)):
        head.join(kind)
        head.parts[kind] = _Fixed(add)
    head.mark_passed(["white balance", "other"])
    monkeypatch.setattr(type(head.activation), "activates", lambda self, picture, fired=(): ["white balance", "other"])
    monkeypatch.setattr(HeadThrough, "away", lambda self, head, kinds, picture, told=None: abs(float(picture.mean()) - 0.6))
    return head


def test_the_loop_keeps_the_try_nearest_reality_each_round_and_sends_on_the_nearest(monkeypatch):
    """Intention (Andrew: "have it loop where it get the closest to reality sent the the next part of the eye"; BUILD_LOG
    CR): each round every chosen kind is tried, the nearest kept and the next round fed it; the piece taken is never
    changed; the one sent on is derived from it and says each round's tries and what each read; the Eye gets it."""
    eye = Eye(device="cpu")
    head = _two_passed(eye, monkeypatch)
    taken = _taken(eye, np.full((3, 8, 10), 0.3))
    made = head.through(eye, taken)
    assert np.allclose(taken.data, 0.3), "the piece taken is not changed"
    assert np.allclose(made.data, 0.6), "the nearer try first (+0.2), then the next round fed it (+0.1)"
    steps = made.metadata.origin.extra[MADE_TRUE]
    assert [s["kind"] for s in steps] == ["other", "white balance"]
    assert steps[0]["tried"] == {"white balance": 0.2, "other": 0.1} and steps[0]["away after"] == 0.1
    assert steps[1]["read"] == {"strength": 0.1, "how much": 0.1}
    assert made.metadata.origin.how == "derived" and made.metadata.origin.derived_from == ["camera/p.png"]
    assert eye._through_head(taken).metadata.origin.extra[MADE_TRUE] == steps, "the Eye's see and lesson go through it"


def test_a_try_that_is_not_nearer_reality_is_not_kept(monkeypatch):
    """Intention: when every try is farther from reality than the picture already is, the picture goes on as it is."""
    eye = Eye(device="cpu")
    head = _two_passed(eye, monkeypatch)
    taken = _taken(eye, np.full((3, 8, 10), 0.6))
    assert head.through(eye, taken) is taken


def test_the_layer_is_taught_to_run_a_kind_only_where_its_pair_helps():
    """Intention (Andrew: "we just need a way to give it the right activations"; BUILD_LOG 821): a lesson where the pair
    took the picture farther from the truth teaches rest for the shown picture too."""
    from behemoth_eye.eye.errors.error_activation import ErrorActivation
    from behemoth_eye.eye.errors.lesson_well import LessonWell, to_size
    lesson = LessonWell().lesson(Place(strength=0), _blobs(40, 48, 1), "f")
    shown = to_size(lesson.shown, 40, 48)
    helped, did_not = ErrorActivation(), ErrorActivation()
    for _ in range(30):
        helped.teach(shown, lesson.truth, "lens bending", helps=True)
        did_not.teach(shown, lesson.truth, "lens bending", helps=False)
    assert helped.activates(shown) == ["lens bending"]
    assert did_not.activates(shown) == []


def test_a_kind_found_from_data_is_a_hidden_concept_with_pairs_of_its_own():
    """Intention: found from data, not yet named — the book's next hidden concept, numbered as the Eye numbers them."""
    head = PictureHead("cpu")
    name = head.add_hidden(["suspect 1"])
    assert name == "hidden 1" and head.book.pairs[name].kind == "hidden" and name in head.parts
    assert name in head.activation.kinds()


def test_the_head_is_kept_beside_the_eye_and_comes_back(tmp_path):
    """Intention: written now, alone; an Eye opened on the folder again has it back, concepts, pairs and all."""
    from behemoth_eye.eye.warp_eye import WarpEye
    try:
        warp = WarpEye.for_state(tmp_path, "cpu")
        part = warp.eye.picture_head.join("lens bending")
        part.lessons = 7
        warp.eye.picture_head.mark_passed(["lens bending"])
        assert warp.save_picture_head() and (tmp_path / "models" / "eye" / "picture_head.pt").is_file()
    finally:
        WarpEye.forget(tmp_path)
    try:
        head = WarpEye.for_state(tmp_path, "cpu").eye.picture_head
        assert head.parts["lens bending"].lessons == 7 and head.passed == {"lens bending"}
        assert head.book.pairs["lens bending"].kind == "concept" and "lens bending" in head.activation.kinds()
    finally:
        WarpEye.forget(tmp_path)


def test_a_picture_file_says_its_lens_camera_and_compression_and_the_head_reads_them(tmp_path):
    """Intention: a JPEG with EXIF has its lens, camera and quality in its record; the head reads them as numbers; a
    file with none has a record as before."""
    from PIL import Image

    from behemoth_eye.eye.heads.readers import PictureReader
    from behemoth_eye.eye.picture_head.metadata_numbers import numbers_of
    picture = Image.fromarray((np.random.default_rng(2).random((32, 40, 3)) * 255).astype(np.uint8))
    exif = Image.Exif()
    exif[0x0110] = "Test Camera"
    inner = exif.get_ifd(0x8769)
    inner[0x920A] = 35.0
    inner[0xA434] = "Test 35mm"
    picture.save(tmp_path / "p.jpg", quality=70, exif=exif)
    picture.save(tmp_path / "p.png")
    _, meta = PictureReader().read(tmp_path / "p.jpg")
    camera = meta.extra["camera"]
    assert camera["camera"] == "Test Camera" and camera["lens"] == "Test 35mm" and camera["focal length"] == 35.0
    assert abs(camera["jpeg quality"] - 70) <= 3
    numbers = numbers_of(meta)
    assert len(numbers) == 12 and numbers[0] > 0.3 and numbers[5] > 0.7
    _, plain = PictureReader().read(tmp_path / "p.png")
    assert "camera" not in plain.extra and numbers_of(plain) is None


def test_a_big_picture_is_read_at_the_reading_size():
    """Intention: a 2K photo is read for firing at READ_LONGEST (the same as reading it brought to that size)."""
    from behemoth_eye.eye.errors.lesson_well import to_size
    from behemoth_eye.eye.picture_head.firing import READ_LONGEST
    big = np.random.default_rng(5).random((3, 600, 1200))
    assert np.allclose(HeadFiring.state(big), HeadFiring.state(to_size(big, 256, READ_LONGEST)))



def test_a_bend_too_faint_to_show_at_this_size_is_unknown_and_not_fixed(monkeypatch):
    """Intention (Andrew, 2026-10-28: "then lets do all of them"; BUILD_LOG 876): the lens read at a bend that would move
    no pixel of this picture by SHOWS_PX is said unknown ("too faint to show at this size") and the head leaves the
    picture as it is; the same bend on a big enough picture is tried."""
    from behemoth_eye.eye.picture_head.faint import moves_px, too_faint
    assert too_faint("lens bending", 0.1, 48, 64) and not too_faint("lens bending", 0.1, 1360, 2040)
    assert moves_px("white balance", 0.5, 100, 100) is None and not too_faint("white balance", 0.5, 10, 10)
    eye = Eye(device="cpu")
    head = eye.picture_head
    head.join("lens bending")
    head.parts["lens bending"] = _Fixed(0.1)
    head.mark_passed(["lens bending"])
    monkeypatch.setattr(type(head.activation), "activates", lambda self, picture, fired=(): ["lens bending"])
    from behemoth_eye.eye.picture_head.through import HeadThrough
    monkeypatch.setattr(HeadThrough, "away", lambda self, head, kinds, picture, told=None: abs(float(picture.mean()) - 0.6))
    taken = _taken(eye, np.full((3, 8, 10), 0.3))
    assert head.through(eye, taken) is taken, "too faint at 8 x 10: not fixed"
    real = PictureHead("cpu")
    part = real.join("lens bending")
    part.lessons = 1
    monkeypatch.setattr("behemoth_eye.eye.picture_head.head.halves",
                        lambda pair, state: (np.full((1, 6), 0.1), np.full((1, 6), 0.99)))
    small = real.read(eye, np.full((3, 48, 64), 0.3), None)["kinds"]["lens bending"]
    assert small["too faint"] is True
    assert all(v == {"known": False, "sure": 0.99, "why": "too faint to show at this size"} for v in small["numbers"].values())
    big = real.read(eye, np.full((3, 1360, 2040), 0.3), None)["kinds"]["lens bending"]
    assert "too faint" not in big and all(v["known"] for v in big["numbers"].values())


def test_pictures_from_the_same_lens_add_up_to_one_reading():
    """Intention (BUILD_LOG 876): each picture's known lens reading is added to its lens's pool; known once enough agree;
    kept with the head."""
    from behemoth_eye.eye.picture_head.faint import POOL_ENOUGH, LensPool
    pool = LensPool()
    for i in range(POOL_ENOUGH):
        pool.add("Test 35mm", [0.3 + 0.01 * i, -0.1])
    said = pool.said("Test 35mm", ["main bend", "second bend"])
    assert said["pictures"] == POOL_ENOUGH and said["numbers"]["main bend"]["known"]
    assert abs(said["numbers"]["main bend"]["value"] - 0.32) < 1e-6
    assert pool.said("Other lens", ["main bend"]) is None
    assert LensPool(pool.kept()).said("Test 35mm", ["main bend", "second bend"]) == said
    head = PictureHead("cpu")
    head.lenses = pool
    assert PictureHead.restore(head.kept(), "cpu").lenses.said("Test 35mm", ["main bend", "second bend"]) == said
