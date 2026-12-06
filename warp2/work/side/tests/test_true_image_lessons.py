# WARP3/warp2/work/side/tests/test_true_image_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_true_image_lessons.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py, warp2/ask/depth_frames.py,
#              warp2/ask/thread.py, warp2/ask/media.py; numpy, PIL.
#  Description:
#    Stage 1 in the warp: a turn teaches the lens-bending error concept a
#    lesson from a true frame, saves the concept, keeps the well's place and
#    what it measured, and puts shown | corrected | truth in the Pictures tab.
#    A second turn loads the same concept and trains it on (kept and
#    retrained, never rebuilt) and goes on in the frames where it was, with
#    its own place (not the depth step's). When the corrected picture beats
#    what was shown PASS_STREAK times in a row, the well moves to its next
#    step, the step is no longer untrained, and the next turn rechecks the
#    step it passed.
#  User intention (Andrew, 2026-10-26): "start with image to image through
#    distortion as training"; "You could mine from that well." "In order."
#    (2026-10-25) "Ok just to make sure it is saving and retraining the
#    concept model pairs and not just training and throwing it away".
#    BUILD_LOG 708.
# ============================================================================
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))


def _png(array) -> bytes:
    out = io.BytesIO()
    Image.fromarray(array).save(out, format="PNG")
    return out.getvalue()


class FakeHub:
    """Intention: two train scenes of two frames and one validation scene, 24 x 32 pixels with rings."""

    def get(self, url):
        if url.endswith("/train"):
            return [{"type": "directory", "path": "train/ai_b"}, {"type": "directory", "path": "train/ai_a"}]
        if url.endswith("/val"):
            return [{"type": "directory", "path": "val/ai_v"}]
        names = ["rgb_cam_00_fr0000.png", "depth_plane_cam_00_fr0000.png",
                 "rgb_cam_00_fr0001.png", "depth_plane_cam_00_fr0001.png"]
        return [{"type": "file", "path": f"x/{n}"} for n in names]

    def fetch(self, url):
        if "depth_plane" in url:
            return _png(np.full((24, 32), 3000, dtype=np.uint16))
        yy, xx = np.mgrid[0:24, 0:32]
        rings = (127 + 120 * np.sin(0.6 * np.hypot(yy - 12, xx - 16))).astype(np.uint8)
        return _png(np.stack([rings, (yy * 10).astype(np.uint8), (xx * 7).astype(np.uint8)], axis=2))


def _pin(monkeypatch, kind: str = "lens bending"):
    """Intention (BUILD_LOG 903): the well now picks its kind each turn by worst times front; a test of the ladder
    WITHIN a kind pins the kind, so the turns stay on it."""
    from warp2.work.side import true_image_choice
    monkeypatch.setattr(true_image_choice.KindChoice, "choose", lambda self, progress, now=None: kind)


def _step(tmp_path, monkeypatch):
    """Intention: the step with the fake hub, one lesson a turn."""
    from warp2.ask import depth_frames
    from warp2.work.side import true_image_lessons
    hub = FakeHub()

    def init(self, state, get=None, fetch=None):
        self.home = Path(state) / "visual_learning" / "real_world" / "hypersim"
        self.get, self.fetch = hub.get, hub.fetch
        self.place_file = self.home / "place.json"
    monkeypatch.setattr(depth_frames.HypersimFrames, "__init__", init)
    monkeypatch.setattr(true_image_lessons, "TURN_SECONDS", 0.0)
    from warp2.ask import all_pictures
    monkeypatch.setattr(all_pictures, "HUB_SOURCES", ())  # (BUILD_LOG 783: no real hub photos fetched in tests)
    monkeypatch.setattr(true_image_lessons, "UNTRAINED_TURN_SECONDS", 0.0)
    monkeypatch.setattr(true_image_lessons.ConceptFile, "load",
                        lambda self, _old=true_image_lessons.ConceptFile.load: _on_cpu(_old(self)))
    # (BUILD_LOG 876: these 24 x 32 test frames are far below what any bend shows in pixels; the step's ladder, streak
    # and pass rules are tested on them with the pixel floor off. The floor has its own tests, with it on.)
    from projects.behemoth_eye.eye.errors import training_size
    monkeypatch.setattr(training_size, "SHOWS_PX", 0.0)
    # (BUILD_LOG 878: these tests' frames are Hypersim's names, a render; the ladder, streak and pass tests are run with
    # every source's reality unknown, so all their lessons are the real head's. The routing has its own tests.)
    from projects.behemoth_eye.eye.picture_head import reality_gate
    monkeypatch.setattr(reality_gate, "source_reality", lambda frame: None)
    return true_image_lessons, true_image_lessons.TrueImageLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state"))


def _kept_in_the_book(path):
    """Intention (BUILD_LOG 2732; Andrew 2026-11-21 19:10, "then do so" - the Eye run from its book alone): the picture
    head is kept only small, in the Eye's tensor book beside its pairs (warp_eye._atomic_torch); no .pt file is written."""
    from projects.behemoth_eye.eye.held_small.door import has_home
    return has_home(path)


def _on_cpu(concept):
    """Intention: tests run on the processor, whatever the machine has."""
    import torch
    from projects.behemoth_eye.eye.errors.error_concept import ErrorConcept
    if next(concept.pair.normal.model.parameters()).device.type != "cpu":
        concept = ErrorConcept.restore(concept.kept(), device="cpu")
    return concept


def test_a_turn_teaches_saves_keeps_and_shows_the_true_image(tmp_path, monkeypatch):
    """Intention: one lesson taught, the concept written, the place and measures kept, the picture in the Pictures tab."""
    from warp2.ask.media import list_created_images
    from warp2.ask.thread import image_feed
    module, step = _step(tmp_path, monkeypatch)
    assert step.untrained()
    said = step.body()
    assert said["taught"] == 1 and said["lessons_in_all"] == 1 and said["rechecked"] is None
    assert said["kind"] == "lens bending" and said["smaller_by"] == 1 and said["strength"] == -0.35  # strongest first (BUILD_LOG 723)
    # (BUILD_LOG 816: the concept is the Eye's own, in its picture head, written beside the Eye every turn.)
    assert _kept_in_the_book(tmp_path / "state" / "models" / "eye" / "picture_head.pt"), "the concept is written every turn"
    shown = said["shown"]
    with Image.open(shown["image"]) as image:
        assert image.size == (3 * 32, 24), "shown | corrected | truth"
    feed = image_feed(tmp_path / "state").recent(5)
    assert feed and feed[-1]["image"] == shown["image"] and feed[-1]["subject"] == "true image"
    assert list_created_images(tmp_path / "state")[0]["image_path"] == shown["image"]
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["lessons"] == 1 and kept["results"][-1]["frame"] == "ai_a frame 0000"
    # (BUILD_LOG 714: the pair is split — positive the true picture, negative the error.)
    assert {"off_shown", "off_corrected", "off_error", "off_split"} <= set(kept["results"][-1])
    # (BUILD_LOG 719: leftovers join the groups only from steps already passed.)
    assert "suspects" not in kept, "a step still being learned leaves its own error, not a new one"


def test_the_lessons_take_pictures_from_every_source_in_turn(tmp_path, monkeypatch):
    """Intention (Andrew: "Lets change that for the errors to use them all because it should all be simulated data"; BUILD_LOG 726)."""
    module, step = _step(tmp_path, monkeypatch)
    folder = tmp_path / "state" / "datasets" / "local" / "blender" / "set"
    folder.mkdir(parents=True)
    yy, xx = np.mgrid[0:24, 0:32]
    Image.fromarray(np.stack([(yy * 9).astype(np.uint8), (xx * 7).astype(np.uint8), np.full((24, 32), 90, np.uint8)], axis=2)).save(folder / "b0.png")
    step.body()
    step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert [r["frame"] for r in kept["results"]] == ["ai_a frame 0000", "blender set/b0.png"]


def test_the_activation_layer_is_taught_every_lesson_kept_and_its_cascade_shown(tmp_path, monkeypatch):
    """Intention (Andrew: "make it just like the one for the other concept pairs ... get it in and running"; BUILD_LOG 748)."""
    _pin(monkeypatch, "head:activation")
    module, step = _step(tmp_path, monkeypatch)
    said = step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert {"right_shown", "right_truth"} <= set(kept["results"][-1]["activation"])
    # (BUILD_LOG 816: the layer is the picture head's, kept with the head beside the Eye.)
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    again = WarpEye.for_state(tmp_path / "state").eye.picture_head.activation
    assert again.kinds() == ["lens bending"] and again.lessons == 1
    assert "fired" in said["shown"]["activation"]
    step.body()
    WarpEye.forget(tmp_path / "state")
    assert WarpEye.for_state(tmp_path / "state").eye.picture_head.activation.lessons == 2, "kept and retrained, never rebuilt"


def test_each_lesson_row_says_how_long_each_part_took(tmp_path, monkeypatch):
    """Intention (Andrew: "yes"; BUILD_LOG 801): getting the picture, opening it, making the error, teaching the pair and the activation layer."""
    module, step = _step(tmp_path, monkeypatch)
    step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    seconds = [r for r in kept["results"] if r["why"] == "lesson"][-1]["seconds"]
    assert {"picture", "open", "make", "pair", "activation"} <= set(seconds) and all(v >= 0 for v in seconds.values())


def test_a_concept_kept_the_old_way_is_kept_beside_and_a_new_one_started(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 714): the origin-field concept from 708 is not thrown away; the split pair starts fresh."""
    import torch
    module, step = _step(tmp_path, monkeypatch)
    file = module.ConceptFile(tmp_path / "state")
    file.file.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"kind": "lens bending", "lessons": 7, "pair": {}}, file.file)
    concept = file.load()
    assert concept.lessons == 0 and file.file.with_name("lens_bending.before_true_split.pt").is_file()


def test_the_next_turn_retrains_the_same_concept_and_goes_on_in_its_own_place(tmp_path, monkeypatch):
    """Intention: kept and retrained — the second turn's concept has the first turn's steps; the frames go on; depth's place is untouched."""
    module, step = _step(tmp_path, monkeypatch)
    # Intention (BUILD_LOG 2732): the kind's own concept is the learner both turns (worst-first would try the head
    # learner on the second, leaving this concept only measured), so its being kept and retrained can be read.
    from warp2.work.side import true_image_choice
    monkeypatch.setattr(true_image_choice.KindChoice, "choose", lambda self, progress, now=None: "lens bending")
    step.body()
    step.body()
    # (BUILD_LOG 816: the concept is the Eye's own, in its picture head; read back from what was written beside the Eye.)
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    WarpEye.forget(tmp_path / "state")
    concept = WarpEye.for_state(tmp_path / "state").eye.picture_head.parts["lens bending"]
    assert concept.lessons == 2 and concept.pair.normal.batches == 2
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert [r["frame"] for r in kept["results"]] == ["ai_a frame 0000", "ai_a frame 0001"]
    assert not (tmp_path / "state" / "visual_learning" / "real_world" / "hypersim" / "place.json").exists()


def test_lessons_start_small_and_grow_to_full_size_before_a_step_passes(tmp_path, monkeypatch):
    """Intention (Andrew: "have a system to keep training with the larger things as it gets better"; BUILD_LOG 716).

    With rungs the 24 x 32 frame can take (1/4, 1/2, full): each streak goes
    up a rung; at the 1/8 rung the frame waits at 1/4, its smallest (BUILD_LOG
    738: it no longer skips ahead); the step passes only at the top rung, full
    size; the next step starts small.
    """
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    real = error_concept.ErrorConcept.teach
    seen = []

    def better(self, lesson, most=4096, seed=0, learn=True):
        seen.append(lesson.truth.shape[1:])
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    sizes = [step.body()["size"] for _ in range(8)]
    assert seen[:4] == [(6, 8)] * 4 and seen[4:6] == [(12, 16), (12, 16)] and (24, 32) in seen[6:8]
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert len(kept["sizes_passed"]) == 3 and len(kept["steps_passed"]) == 1 and kept["rung"] == 0
    assert [p["size"] for p in kept["sizes_passed"]] == ["1/8", "1/4", "1/2"], "the size passed is the rung's own"
    assert sizes[0] == "1/4" and step.body()["size"] == "1/4", "the next step starts small again"


def test_a_step_passes_after_its_streak_then_is_rechecked(tmp_path, monkeypatch):
    """Intention: beating what was shown PASS_STREAK times moves the well on; it stays untrained while its kind has steps left, and the next turn rechecks."""
    from projects.behemoth_eye.eye.errors import error_concept
    _pin(monkeypatch)
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    real = error_concept.ErrorConcept.teach

    def better(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_corrected"] = said["off_shown"] * 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    # Intention (BUILD_LOG 738): a step passes only at the ladder's top rung, so the well starts there.
    kept = module.WellPlace(step._home() / "progress.json")
    progress = kept.read()
    progress["rung"] = 3
    kept.write(progress)
    step.body()
    said = step.body()
    assert said["steps_passed"] == 1 and said["strength"] == 0.35 and said["streak"] == 0
    # (BUILD_LOG 754: still untrained — lens bending has more steps to pass.)
    assert step.untrained()
    again = step.body()
    assert again["rechecked"] is not None and again["rechecked"]["strength"] == -0.35 and -0.35 <= again["rechecked"]["strength_drawn"] <= -0.2  # (BUILD_LOG 783)
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["suspects"]["groups"][0]["seen"] == 1, "the recheck's leftover joins the groups (BUILD_LOG 719)"


def test_a_turn_is_longer_while_untrained(tmp_path, monkeypatch):
    """Intention (Andrew: "yes" to more training time while untrained; BUILD_LOG 719, 754): ten minutes while the kind it is on has
    steps left (one step passed is not enough), two once every step of it has passed."""
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "UNTRAINED_TURN_SECONDS", 600.0)
    monkeypatch.setattr(module, "TURN_SECONDS", 120.0)
    assert step.untrained() and step.turn_seconds() == 600.0
    kept = module.WellPlace(step._home() / "progress.json")
    progress = kept.read()
    progress["steps_passed"].append({"kind": "lens bending", "smaller_by": 1, "strength": -0.35})
    kept.write(progress)
    assert step.untrained() and step.turn_seconds() == 600.0, "one of lens bending's steps is not all of them"
    from projects.behemoth_eye.eye.errors.lesson_well import LessonWell
    steps = LessonWell().steps
    progress["steps_passed"] = [{"kind": "lens bending", "smaller_by": by, "strength": s}
                                for by in steps.shown_at for s in steps.by_kind["lens bending"]]
    kept.write(progress)
    assert not step.untrained() and step.turn_seconds() == 120.0


def test_an_older_design_is_kept_beside_without_covering_one_already_kept(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 715): a concept of an older design goes to its own design_<n> file; the 708 one already kept beside stays as it was."""
    import torch
    module, step = _step(tmp_path, monkeypatch)
    file = module.ConceptFile(tmp_path / "state")
    file.file.parent.mkdir(parents=True, exist_ok=True)
    earlier = file.file.with_name("lens_bending.before_true_split.pt")
    torch.save({"kind": "lens bending", "lessons": 7, "pair": {}}, earlier)
    torch.save({"kind": "lens bending", "lessons": 12, "design": "an older design", "pair": {}}, file.file)
    concept = file.load()
    assert concept.lessons == 0
    assert torch.load(earlier, weights_only=False)["lessons"] == 7
    assert torch.load(file.file.with_name("lens_bending.design_1.pt"), weights_only=False)["lessons"] == 12


def test_every_row_carries_its_model_design_and_own_step_count(tmp_path, monkeypatch):
    """Intention (Codex-167, Muse-638; BUILD_LOG 720): each lesson row and each held-apart row says, at scoring time, which design scored it and that model's own steps."""
    from projects.behemoth_eye.eye.errors.error_concept import DESIGN
    module, step = _step(tmp_path, monkeypatch)
    # Intention (BUILD_LOG 2732): both turns teach the same learner, the kind's own concept, so its step count can be
    # read climbing 1, 2. Left to choose, worst-first (true_image_choice.py, BUILD_LOG 903/904) tries the untried head
    # learner on the second turn; the kind's concept is then only measured and rightly still says 1.
    from warp2.work.side import true_image_choice
    monkeypatch.setattr(true_image_choice.KindChoice, "choose", lambda self, progress, now=None: "lens bending")
    said = step.body()
    step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    rows = kept["results"]
    assert [r["learner"] for r in rows] == ["lens bending", "lens bending"], "the one learner both turns"
    assert [r["design"] for r in rows] == [DESIGN, DESIGN]
    assert [r["steps"] for r in rows] == [1, 2], "the model's own steps after the lesson, written in the row"
    assert said["shown"]["design"] == DESIGN and kept["shown"][0]["design"] == DESIGN


def test_the_held_apart_is_measured_again_without_the_band_no_fix_can_reach(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 735): beside the headline, the same picture measured on the true pixels the shown one holds."""
    module, step = _step(tmp_path, monkeypatch)
    part = module.FixablePart()
    assert part.mask("lens bending", 0.0, 24, 32).all(), "no bend, nothing out of reach"
    strong = part.mask("lens bending", -0.35, 24, 32)
    assert strong[12, 16] and not strong[0, 0], "the centre is held, a corner is not, at a strong barrel bend"
    shown = step.body()["shown"]
    assert {"off_shown_fixable", "off_corrected_fixable", "fixable_share"} <= set(shown)
    assert 0.0 < shown["fixable_share"] < 1.0, "the strongest barrel bend leaves part of the truth out of reach"
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["shown"][-1]["off_shown_fixable"] == shown["off_shown_fixable"], "kept in the same row as the headline"


def test_a_pass_is_filed_at_once_with_what_the_held_apart_check_said(tmp_path, monkeypatch):
    """Intention (Muse-654, BUILD_LOG 740): each pass carries the held-apart word; it never blocks the pass."""
    module, _ = _step(tmp_path, monkeypatch)
    word = module.HeldApartWord()
    shown = [{"lessons": 5, "size": "1/4", "off_shown": 0.06, "off_corrected": 0.05},
             {"lessons": 9, "size": "1/4", "off_shown": 0.06, "off_corrected": 0.07},
             {"lessons": 12, "size": "1/2", "off_shown": 0.07, "off_corrected": 0.06}]
    assert word.of(shown, "1/4")["word"] == "passed on training, not confirmed on held-apart"
    assert word.of(shown, "1/4")["lessons"] == 9, "the newest row at that size"
    assert word.of(shown, "1/2")["word"] == "confirmed on held-apart"
    assert word.of(shown, "1/1")["word"] == "passed on training, held-apart not yet checked at this size"
    assert word.of(None, "1/1")["word"].endswith("not yet checked at this size")


def test_the_size_passes_in_a_live_run_carry_the_held_apart_word(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 740): the passes written to progress.json each hold a held_apart word."""
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    real = error_concept.ErrorConcept.teach

    def better(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    for _ in range(8):
        step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["sizes_passed"] and all("word" in p["held_apart"] for p in kept["sizes_passed"])
    assert all("word" in p["held_apart"] for p in kept["steps_passed"])


def test_the_held_apart_word_only_speaks_of_a_row_under_the_same_conditions(tmp_path, monkeypatch):
    """Intention (Codex-174; BUILD_LOG 743): the word matches strength, shrink and model as well as size, and
    carries the row's frame, strength and model, so it never summarizes a row taken under other conditions."""
    module, _ = _step(tmp_path, monkeypatch)
    word = module.HeldApartWord()
    shown = [{"lessons": 5, "size": "1/4", "strength": 0.35, "smaller_by": 2, "design": "d1", "frame": "a",
              "off_shown": 0.06, "off_corrected": 0.05},
             {"lessons": 9, "size": "1/4", "strength": -0.35, "smaller_by": 2, "design": "d1", "frame": "b",
              "off_shown": 0.06, "off_corrected": 0.07}]
    said = word.of(shown, "1/4", strength=0.35, smaller_by=2, design="d1", kind="lens")
    assert said["lessons"] == 5 and said["word"] == "confirmed on held-apart", "the other strength is skipped"
    assert said["frame"] == "a" and said["strength"] == 0.35 and said["design"] == "d1" and said["size"] == "1/4"
    assert word.of(shown, "1/4", strength=0.35, design="d2")["word"].endswith("not yet checked at this size")
    assert word.of(shown, "1/4")["lessons"] == 9, "with no conditions given, the newest row at the size"


def test_three_other_never_taught_frames_are_measured_beside_the_named_one(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 746; Muse-657/659): a fixed set of the next validation scenes' first frames, never the
    named one, each frame's own numbers filed with their average beside the named line, and the agreement said."""
    module, step = _step(tmp_path, monkeypatch)
    old_get, old_fetch = FakeHub.get, FakeHub.fetch

    def get(self, url):
        if url.endswith("/val"):
            return [{"type": "directory", "path": f"val/ai_v{n}"} for n in ("", "1", "2", "3", "4")]
        return old_get(self, url)

    def fetch(self, url):
        if "/ai_v2/" in url:
            raise OSError("hub said no")
        return old_fetch(self, url)
    monkeypatch.setattr(FakeHub, "get", get)
    monkeypatch.setattr(FakeHub, "fetch", fetch)
    shown = step.body()["shown"]
    beside = shown["beside"]
    names = [r["frame"] for r in beside["frames"]]
    assert len(names) == module.BESIDE_FRAMES == 3
    assert names[0].startswith("ai_v1 frame") and names[1].startswith("ai_v2") and names[2].startswith("ai_v3 frame")
    assert not any(n.startswith("ai_v ") for n in names), "the named frame is never one of the three"
    assert beside["frames"][1]["had"] is False, "a frame that could not be had is said, not hidden"
    assert beside["averaged_over"] == [names[0], names[2]], "the average is labelled with the frames that went in"
    for key in ("off_shown", "off_corrected", "off_shown_fixable", "off_corrected_fixable"):
        assert all(key in r for r in beside["frames"] if r["had"]), "each frame's own numbers are filed"
        assert abs(beside[f"avg_{key}"] - np.mean([r[key] for r in beside["frames"] if r["had"]])) < 1e-4
    assert beside["agrees"] in (True, False) and beside["said"]
    assert shown["frame"].startswith("ai_v frame"), "the named line is still the named frame, not the average"
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["shown"][-1]["beside"] == beside, "kept in the same row as the named line"
    again = step.body()
    if "shown" in again:
        assert [r["frame"] for r in again["shown"]["beside"]["frames"]] == names, "a fixed set, not rotating"


def test_a_disagreement_beside_the_named_line_is_said_plainly(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 746): when the other frames' average and the named line differ in sign, it says so."""
    module, _ = _step(tmp_path, monkeypatch)
    rows = [{"frame": "a", "had": True, "off_shown": 0.05, "off_corrected": 0.06,
             "off_shown_fixable": 0.04, "off_corrected_fixable": 0.05}]
    said = module.HeldApartBeside().summed(rows, {"off_shown": 0.07, "off_corrected": 0.06})
    assert said["agrees"] is False and said["said"].startswith("DISAGREE")
    none = module.HeldApartBeside().summed([{"frame": "b", "had": False}], {"off_shown": 0.07, "off_corrected": 0.06})
    assert none["agrees"] is None and none["averaged_over"] == []


def test_beside_says_each_frame_gain_and_smaller_gain_elsewhere_even_when_signs_agree(tmp_path, monkeypatch):
    """Intention (Muse-661; BUILD_LOG 750): each beside frame's gain is said in plain words even when the
    average agrees, and a same-sign gain under half the named one is named as a finding; a mixed set is SPLIT."""
    module, _ = _step(tmp_path, monkeypatch)
    rows = [{"frame": "a (never taught)", "had": True, "off_shown": 0.10, "off_corrected": 0.098,
             "off_shown_fixable": 0.1, "off_corrected_fixable": 0.098},
            {"frame": "b (never taught)", "had": True, "off_shown": 0.10, "off_corrected": 0.094,
             "off_shown_fixable": 0.1, "off_corrected_fixable": 0.094}]
    said = module.HeldApartBeside().summed(rows, {"off_shown": 0.10, "off_corrected": 0.08})
    assert said["agrees"] is True
    assert "named better by 20%" in said["said"] and "a better by 2%" in said["said"] and "b better by 6%" in said["said"]
    assert "SMALLER GAIN ELSEWHERE" in said["said"] and "SPLIT" not in said["said"]
    mixed = [dict(rows[0], off_corrected=0.12), dict(rows[1], off_corrected=0.05)]
    split = module.HeldApartBeside().summed(mixed, {"off_shown": 0.10, "off_corrected": 0.08})
    assert "a worse by 20%" in split["said"] and "SPLIT" in split["said"]

def test_each_size_passed_gets_its_own_held_apart_reading_and_the_move_is_unchanged(tmp_path, monkeypatch):
    """Intention (Muse-674/676, BUILD_LOG 765): before the rung moves up, the held-apart frame is measured at the
    size just passed, so no size is left "not yet checked"; the rungs still move exactly as before."""
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    monkeypatch.setattr(module, "PREVIEW_EVERY", 10 ** 9)
    real = error_concept.ErrorConcept.teach

    def better(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    for _ in range(8):
        step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert [p["size"] for p in kept["sizes_passed"]] == ["1/8", "1/4", "1/2"], "the rungs move as before"
    assert kept["rung"] == 0 and len(kept["steps_passed"]) == 1, "the step still passes at full size"
    for passed in kept["sizes_passed"]:
        assert not passed["held_apart"]["word"].endswith("not yet checked at this size"), passed
        assert passed["held_apart"]["lessons"] == passed["lessons"], "measured at the pass itself"


def test_the_full_size_step_pass_gets_its_own_held_apart_reading_at_the_pass(tmp_path, monkeypatch):
    """Intention (Muse-681, BUILD_LOG 770): when a step passes at full size, the held-apart frame is measured at
    1/1 at that same lesson and filed in that pass's own entry; the step still moves on exactly as before."""
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    monkeypatch.setattr(module, "PREVIEW_EVERY", 10 ** 9)
    real = error_concept.ErrorConcept.teach

    def better(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    for _ in range(8):
        step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["rung"] == 0 and len(kept["steps_passed"]) == 1, "the step still passes and moves on as before"
    passed = kept["steps_passed"][0]
    assert passed["held_apart"]["size"] == "1/1", passed
    assert not passed["held_apart"]["word"].endswith("not yet checked at this size"), passed
    assert passed["held_apart"]["lessons"] == passed["lessons"], "measured at the full-size pass itself"


def test_each_pass_carries_its_misses_tallied_by_frame(tmp_path, monkeypatch):
    """Intention (Muse-684, BUILD_LOG 773): a size pass and a full-size step pass each carry a tally of the lessons
    at that size and step that did not beat what they were shown — how many, on how many frames, the most on one
    frame — read from the kept rows; the move itself is unchanged."""
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch)
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    monkeypatch.setattr(module, "PREVIEW_EVERY", 10 ** 9)
    real = error_concept.ErrorConcept.teach
    calls = {"n": 0}

    def sometimes(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        calls["n"] += 1
        said["off_shown"], said["off_corrected"] = (1.0, 2.0) if calls["n"] % 3 == 1 else (1.0, 0.5)
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", sometimes)
    for _ in range(12):
        step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["steps_passed"], "a step still passes and moves on"
    for passed in (kept.get("sizes_passed") or []) + kept["steps_passed"]:
        misses = passed["misses"]
        assert misses["size"] == passed.get("size", "1/1"), passed
        assert misses["missed"] >= 1 and misses["lessons_read"] > misses["missed"], misses
        assert 1 <= misses["most_on_one_frame"] <= misses["missed"] and misses["frames_missed"] >= 1, misses
        assert misses["median_off_shown_missed"] == 1.0 and misses["median_off_shown_beat"] == 1.0, misses


def test_step_misses_reads_only_lessons_at_the_same_size_and_conditions():
    """Intention (BUILD_LOG 773): rechecks, other sizes and other strengths never enter a pass's miss tally."""
    from warp2.work.side.true_image_lessons import StepMisses
    rows = [{"why": "lesson", "size": "1/1", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "a",
             "off_shown": 0.1, "off_corrected": 0.2},
            {"why": "lesson", "size": "1/1", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "a",
             "off_shown": 0.3, "off_corrected": 0.4},
            {"why": "lesson", "size": "1/1", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "b",
             "off_shown": 0.5, "off_corrected": 0.1},
            {"why": "recheck", "size": None, "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "c",
             "off_shown": 0.1, "off_corrected": 0.9},
            {"why": "lesson", "size": "1/2", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "d",
             "off_shown": 0.1, "off_corrected": 0.9},
            {"why": "lesson", "size": "1/1", "kind": "k", "strength": -0.1, "smaller_by": 1, "frame": "e",
             "off_shown": 0.1, "off_corrected": 0.9}]
    said = StepMisses().of(rows, "1/1", 3, kind="k", strength=0.2, smaller_by=1)
    assert said["lessons_read"] == 3 and said["missed"] == 2 and said["frames_missed"] == 1, said
    assert said["most_on_one_frame"] == 2 and said["frame_most_missed"] == "a", said
    assert said["median_off_shown_missed"] == 0.2 and said["median_off_shown_beat"] == 0.5, said
    rows[0]["rung"] = rows[1]["rung"] = 2
    said = StepMisses().of(rows, "1/1", 3, kind="k", strength=0.2, smaller_by=1)
    assert said["lessons_read"] == 1 and said["missed"] == 0, "a row that says its rung is matched on it"


def test_each_miss_tally_says_its_window_of_kept_rows():
    """Intention (BUILD_LOG 776, Codex-186): every miss tally says how many rows were kept and the most ever kept,
    so a tally read from a cut-off window is never taken for the whole history."""
    from warp2.work.side.true_image_lessons import KEEP_RESULTS, StepMisses
    row = {"why": "lesson", "size": "1/1", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "a",
           "off_shown": 0.1, "off_corrected": 0.2}
    said = StepMisses().of([row] * 3, "1/1", 3, kind="k", strength=0.2, smaller_by=1)
    assert said["kept_rows"] == 3 and said["kept_rows_cap"] == KEEP_RESULTS and said["window_full"] is False, said
    said = StepMisses().of([row] * KEEP_RESULTS, "1/1", 3, kind="k", strength=0.2, smaller_by=1)
    assert said["kept_rows"] == KEEP_RESULTS and said["window_full"] is True, said


def test_each_miss_tally_carries_the_already_clean_count_beside_the_old_counts():
    """Intention (BUILD_LOG 786, Muse-690/692): beside beats and misses, how many rows were already clean — shown
    error at or under the 5th/10th/20th percentile of the same rows AND not made worse — with old counts unchanged."""
    from warp2.work.side.true_image_lessons import AlreadyClean, StepMisses

    def row(shown, corrected):
        return {"why": "lesson", "size": "1/1", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "a",
                "off_shown": shown, "off_corrected": corrected}
    rows = [row(0.01, 0.01), row(0.02, 0.03)] + [row(0.1 + i / 100, 0.05) for i in range(18)]
    said = StepMisses().of(rows, "1/1", 3, kind="k", strength=0.2, smaller_by=1)
    assert said["lessons_read"] == 20 and said["missed"] == 2, "the old counts are unchanged"
    clean = said["already_clean"]
    assert clean["p5"] == {"cut": 0.01, "already_clean": 1, "of_them_missed": 1, "of_them_beat": 0}, clean
    assert clean["p10"]["cut"] == 0.02 and clean["p10"]["already_clean"] == 1, "made worse stays a miss, not clean"
    assert clean["p20"]["cut"] == 0.11 and clean["p20"]["already_clean"] == 3, clean
    assert clean["p20"]["of_them_beat"] == 2 and clean["p20"]["of_them_missed"] == 1, clean
    assert AlreadyClean().of([])["p5"] == {"cut": None, "already_clean": 0, "of_them_missed": 0, "of_them_beat": 0}


def test_each_miss_tally_splits_its_rows_by_how_far_off_the_shown_picture_was():
    """Intention (BUILD_LOG 790, Muse-698): beside the old counts, the rows in four bands by before-lesson error
    (cut at its own 25th/50th/75th percentile), each with rows, beats, misses and how many were made worse."""
    from warp2.work.side.true_image_lessons import MissesBySize, StepMisses

    def row(shown, corrected):
        return {"why": "lesson", "size": "1/1", "kind": "k", "strength": 0.2, "smaller_by": 1, "frame": "a",
                "off_shown": shown, "off_corrected": corrected}
    rows = [row(0.001 * (i + 1), 0.002 * (i + 1)) for i in range(4)] + [row(0.1 + i / 100, 0.05) for i in range(12)]
    said = StepMisses().of(rows, "1/1", 3, kind="k", strength=0.2, smaller_by=1)
    assert said["lessons_read"] == 16 and said["missed"] == 4, "the old counts are unchanged"
    bands = said["by_size"]
    assert [band["rows"] for band in bands] == [4, 4, 4, 4], bands
    assert bands[0] == {"from": 0.001, "to": 0.004, "rows": 4, "beat": 0, "missed": 4, "made_worse": 4}, bands
    assert all(band["missed"] == 0 and band["beat"] == 4 for band in bands[1:]), "worsening stops above the first band"
    assert MissesBySize().of([]) == []


def test_each_preview_carries_a_true_nought_reading_taught_and_never_taught_side_by_side(tmp_path, monkeypatch):
    """Intention (Muse-698/701; BUILD_LOG 795): the concept is shown frames with no bend — the frames it was taught bent
    this turn and frames never taught, side by side — and how far it moves each is kept, with that frame's own bent
    error beside it. A reading only: the lesson count, streak and well place are what they would be without it."""
    module, step = _step(tmp_path, monkeypatch)
    said = step.body()
    nought = said["shown"]["true_nought"]
    taught = [r for r in nought["frames"] if r["taught_bent"]]
    never = [r for r in nought["frames"] if not r["taught_bent"]]
    assert taught and never, "both sets, side by side"
    assert taught[0]["frame"] == "ai_a frame 0000", "the frame taught bent this turn, now unbent"
    assert never[0]["frame"].startswith("ai_v frame"), "the held-apart frame, never taught"
    for r in nought["frames"]:
        assert r["moved"] >= 0.0 and r["bent_off_shown"] is not None
        assert "activation" in r and r["activation"]["off_after"] >= 0.0, "clean delivery kept beside direct movement"
    assert abs(nought["avg_moved_taught_bent"] - np.mean([r["moved"] for r in taught])) < 1e-4
    assert abs(nought["avg_moved_never_taught"] - np.mean([r["moved"] for r in never])) < 1e-4
    assert nought["said"].startswith("shown with no bend")
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["shown"][-1]["true_nought"] == nought and kept["lessons"] == 1, "a reading only, kept with the preview"
    from warp2.ask.thread import image_feed
    assert "True nought: shown with no bend" in image_feed(tmp_path / "state").recent(5)[-1]["said"]


def test_true_nought_keeps_size_and_move_per_unit_of_bend_for_each_set():
    """Intention (Muse-701/703; BUILD_LOG 798): the reading keeps the preview's size, and each set's average move per
    unit of its own bent error, so taught and never-taught can be compared at matched bend size. A frame with no bent
    error is left out of that ratio, never divided by nought."""
    from warp2.work.side.true_image_lessons import TrueNought
    rows = [{"frame": "a", "taught_bent": True, "moved": 0.04, "bent_off_shown": 0.02},
            {"frame": "b", "taught_bent": True, "moved": 0.03, "bent_off_shown": 0.03},
            {"frame": "c", "taught_bent": False, "moved": 0.02, "bent_off_shown": 0.04},
            {"frame": "d", "taught_bent": False, "moved": 0.01, "bent_off_shown": None}]
    out = TrueNought().summed(rows, "1/2")
    assert out["size"] == "1/2"
    assert out["moved_per_bent_taught_bent"] == 1.5
    assert out["moved_per_bent_never_taught"] == 0.5
    assert TrueNought().summed([])["moved_per_bent_never_taught"] is None


def test_true_nought_distinguishes_direct_movement_clean_delivery_and_unmeasured():
    """Intention (Codex-194): a route that rests preserves clean truth even if the direct concept bends it;
    a route that fires records delivered error, and an absent layer never masquerades as measured rest."""
    from warp2.work.side.true_image_lessons import TrueNought

    class Concept:
        """Intention: a fixed direct alteration exposes whether clean routing actually delivers it."""
        def correct(self, picture, high, wide):
            """Intention: change a copy, preserving the measured input."""
            return picture + 0.25

    class Route:
        """Intention: exercise both measured rest and measured firing without learning."""
        def __init__(self, fires):
            """Intention: choose the route's fixed inference outcome."""
            self.fires = fires

        def cascade(self, picture, concepts):
            """Intention: deliver the direct change only when the route fires."""
            return {"picture": picture + 0.25 if self.fires else picture,
                    "fired": ["lens bending"] if self.fires else [], "settled": True}

    truth = np.zeros((3, 4, 5)); concept = Concept(); reading = TrueNought()
    rest = reading.row(concept, "clean", truth, False, 0.1, Route(False))
    fired = reading.row(concept, "clean", truth, False, 0.1, Route(True))
    assert rest["moved"] == fired["moved"] == 0.25
    assert rest["activation"] == {"fired": [], "settled": True, "off_after": 0.0}
    assert fired["activation"] == {"fired": ["lens bending"], "settled": True, "off_after": 0.25}
    assert "activation" not in reading.row(concept, "clean", truth, False, 0.1)
    assert not truth.any(), "measurements preserve the supplied clean truth"


def test_a_concept_of_the_design_before_readings_keeps_its_colour_pair_and_gains_a_reading(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 803; Andrew: "Each one should be done with a trainded model pair that feed into each other"):
    the kept concept of the design before readings is kept beside, and the new one carries its trained colour pair on and
    its lesson count, with a new reading pair feeding the origin pair."""
    import torch
    from projects.behemoth_eye.eye.errors.error_concept import CARRIES_FROM, ErrorConcept
    module, step = _step(tmp_path, monkeypatch)
    file = module.ConceptFile(tmp_path / "state")
    file.file.parent.mkdir(parents=True, exist_ok=True)
    older = ErrorConcept(device="cpu")
    kept = older.kept()
    kept.update({"design": CARRIES_FROM[0], "lessons": 41})
    kept.pop("reading")
    torch.save(kept, file.file)
    concept = file.load()
    assert concept.lessons == 41 and concept.reading.name == "error:lens bending:reading"
    assert ErrorConcept.same_design(concept.kept())
    assert torch.load(file.file.with_name("lens_bending.design_1.pt"), weights_only=False)["lessons"] == 41


def test_each_preview_reads_the_turns_coming_frames_unbent_before_and_after_teaching(tmp_path, monkeypatch):
    """Intention (Muse-705/707/710; BUILD_LOG 810): at the turn's start the next LOOK_AHEAD frames are read unbent from
    one frozen snapshot (before any is taught); the preview reads the same frames again. Frames taught this turn are
    "taught"; the rest "read, not reached". Keyed by frame, turn and size. A reading only: the lesson count and the
    saved place are what they would be without it."""
    module, step = _step(tmp_path, monkeypatch)
    said = step.body()
    ahead = said["shown"]["look_ahead"]
    assert module.LOOK_AHEAD == module.NOUGHT_TAUGHT, "the look-ahead count matches the taught rows"
    rows = ahead["rows"]
    assert len(rows) == module.LOOK_AHEAD and ahead["turn"] == 0 and ahead["size"]
    assert rows[0]["frame"] == "ai_a frame 0000" and rows[0]["state"] == "taught", "the one frame taught this turn"
    assert all(r["state"] == "read, not reached" for r in rows[1:]), "frames read ahead but not taught this turn"
    assert len({r["frame"] for r in rows}) == len(rows), "three different coming frames"
    for r in rows:
        assert r["before"] >= 0.0 and r["after"] >= 0.0 and abs(r["change"] - (r["after"] - r["before"])) < 1e-3
        assert r["turn"] == 0 and r["size"] == ahead["size"]
    assert ahead["said"].startswith("look-ahead, same frames unbent before and after")
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["lessons"] == 1 and kept["shown"][-1]["look_ahead"] == ahead
    place = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "frames_place.json").read_text())
    assert place["frame"] == 1, "the place moved by the one lesson only, never by the look-ahead"
    # The next turn teaches exactly the frame the look-ahead said would come next.
    step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["results"][-1]["frame"] == rows[1]["frame"]


def test_the_look_ahead_reads_control_frames_past_a_fixed_gap_marked_not_reached(tmp_path, monkeypatch):
    """Intention (Muse-713/714; settled by Claude by protocol, BUILD_LOG 817): beside the look-ahead, CONTROL_FRAMES
    frames from the same frozen snapshot, CONTROL_GAP frames on in the order the turn teaches from, are read unbent at
    the turn's start and again at the preview, each "control, not reached"; the place is not moved by them."""
    module, step = _step(tmp_path, monkeypatch)
    assert module.CONTROL_GAP == 200 and module.CONTROL_FRAMES == module.LOOK_AHEAD, "a fixed gap well past any turn"
    monkeypatch.setattr(module, "CONTROL_GAP", 2)
    monkeypatch.setattr(module, "CONTROL_FRAMES", 2)
    ahead = step.body()["shown"]["look_ahead"]
    controls = ahead["controls"]
    assert [r["frame"] for r in controls] == ["ai_b frame 0000", "ai_b frame 0001"], "the frames right after the gap"
    assert all(r["state"] == "control, not reached" for r in controls) and not ahead["control_reached"]
    for r in controls:
        assert r["before"] >= 0.0 and r["after"] >= 0.0 and abs(r["change"] - (r["after"] - r["before"])) < 1e-3
        assert r["turn"] == 0 and r["size"] == ahead["size"]
    assert ahead["control_gap"] == 2 and ahead["avg_change_control"] is not None
    assert "control, not reached (2, 2 frames on)" in ahead["said"]
    assert len(ahead["rows"]) == module.LOOK_AHEAD, "the look-ahead rows are as before"
    place = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "frames_place.json").read_text())
    assert place["frame"] == 1, "the place moved by the one lesson only, never by the controls"


def test_a_control_the_turn_reaches_is_re_marked_taught_and_said_plainly(tmp_path, monkeypatch):
    """Intention (Muse-714; BUILD_LOG 817): if the turn reaches and teaches a control frame it is re-marked "taught",
    left out of the control average, and the look-ahead says the turn ran past the gap — that is the finding."""
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "CONTROL_GAP", 0)
    monkeypatch.setattr(module, "CONTROL_FRAMES", 2)
    ahead = step.body()["shown"]["look_ahead"]
    assert [r["state"] for r in ahead["controls"]] == ["taught", "control, not reached"]
    assert ahead["control_reached"] and "ran past the gap" in ahead["said"]
    assert ahead["avg_change_control"] == ahead["controls"][1]["change"]


def test_a_look_ahead_that_cannot_be_had_never_stops_the_turn(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 810): if the coming frames cannot be read, the turn teaches as without it and says why."""
    module, step = _step(tmp_path, monkeypatch)

    def broken(self, *args, **kwargs):
        raise OSError("no look")
    monkeypatch.setattr(module.LookAhead, "read", broken)
    said = step.body()
    assert said["taught"] == 1 and said["shown"]["look_ahead"]["rows"] == []
    assert "no look" in said["shown"]["look_ahead"]["error"]


def test_the_lessons_teach_the_eyes_picture_head_and_carry_in_what_was_kept_before(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 816; Andrew: "it should all use concept pairs for all of these and these should act as the
    picture head"): the kind's concept is the Eye's picture head's — the concept kept in its old file before is carried
    in with what it learned (the file left as it is), each lesson teaches the head's is / is-not concept too, and the
    kinds that passed every step are marked so only they fix the pictures the Eye sees."""
    import torch
    from projects.behemoth_eye.eye.errors.error_concept import ErrorConcept
    from projects.behemoth_eye.eye.errors.lesson_well import LessonWell
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    module, step = _step(tmp_path, monkeypatch)
    file = module.ConceptFile(tmp_path / "state")
    file.file.parent.mkdir(parents=True, exist_ok=True)
    before = ErrorConcept(device="cpu")
    before.lessons = 30
    torch.save(before.kept(), file.file)
    # Intention (Andrew, 2026-10-29; BUILD_LOG 907): one learner a turn — the kind's concept this turn (the head's
    # is / is-not concept measured, held still), the head's concept the next (the kind's concept held still).
    _pin(monkeypatch, "lens bending")
    step.body()
    head = WarpEye.for_state(tmp_path / "state").eye.picture_head
    assert head.parts["lens bending"].lessons == 31, "carried in, then taught"
    assert torch.load(file.file, weights_only=False)["lessons"] == 30, "the old file is left as it was"
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert {"right_shown", "right_truth", "on_shown", "on_truth"} <= set(kept["results"][-1]["head_concept"])
    assert kept["results"][-1]["learner"] == "lens bending" and kept["results"][-1]["head_concept"]["learned"] is False
    assert head.book.pairs["lens bending"].pair.normal.batches == 0 and head.passed == set(), "held still"
    _pin(monkeypatch, "head:lens bending")
    step.body()
    head = WarpEye.for_state(tmp_path / "state").eye.picture_head
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["results"][-1]["learner"] == "head:lens bending" and kept["results"][-1]["learned"] is False
    assert head.book.pairs["lens bending"].pair.normal.batches >= 1, "the head's concept learned in its own turn"
    assert head.parts["lens bending"].lessons == 31, "the kind's concept held still"
    steps = LessonWell().steps
    every = [{"kind": "lens bending", "smaller_by": s, "strength": v}
             for v in steps.by_kind["lens bending"] for s in steps.shown_at]
    assert module.TrueImageLessonsStep._passed_kinds({"steps_passed": every}, LessonWell()) == ["lens bending"]
    assert module.TrueImageLessonsStep._passed_kinds({"steps_passed": every[:-1]}, LessonWell()) == []


def test_each_look_ahead_group_files_its_pooled_change_from_unrounded_values():
    """Intention (Muse-716/717, BUILD_LOG 827): each group (taught, read-not-reached, control) carries the pooled
    change — sum of changes over sum of befores, from unrounded values — beside its raw mean; rows are unchanged."""
    from warp2.work.side.true_image_lessons import LookAhead, PooledChange

    class Concept:
        scale = 0.0

        def correct(self, truth, high, wide):
            return truth * (1.0 + self.scale)

    concept, look = Concept(), LookAhead()
    truths = {name: np.full((3, 2, 2), value, dtype=np.float64) for name, value in
              (("a", 0.10001), ("b", 0.30003), ("c", 0.20002))}
    concept.scale = 0.1
    held = {"turn": 7, "size": "1/2",
            "rows": [{"frame": n, "truth": truths[n], "before": look.moved(concept, truths[n]),
                      "before_raw": look.raw(concept, truths[n])} for n in ("a", "b")],
            "controls": [{"frame": "c", "truth": truths["c"], "before": look.moved(concept, truths["c"]),
                          "before_raw": look.raw(concept, truths["c"])}]}
    concept.scale = 0.05
    out = look.joined(concept, held, {"a"})
    assert out["pooled_change_taught"] == round((0.10001 * 0.05 - 0.10001 * 0.1) / (0.10001 * 0.1), 4) == -0.5
    assert out["pooled_change_not_reached"] == -0.5 and out["pooled_change_control"] == -0.5
    # Intention (Codex-204): the producer keeps the exact calculation operands alongside each ratio, so exports
    # can reproduce it without mistaking sums of rounded rows for the original calculation.
    for key in ("taught", "not_reached", "control"):
        operands = out[f"pooled_inputs_{key}"]
        assert operands["n"] == 1
        assert round(operands["sum_change"] / operands["sum_before"], 4) == out[f"pooled_change_{key}"]
    assert out["pooled_inputs_taught"]["sum_before"] != round(out["pooled_inputs_taught"]["sum_before"], 4)
    assert "pooled_change" not in out["rows"][0] and out["avg_change_taught"] is not None
    assert PooledChange().of([]) is None and PooledChange().of([(0.0, 0.1)]) is None
    assert PooledChange().inputs([])["n"] == 0
    assert PooledChange().inputs([(0.0, 0.1)])["sum_before"] == 0.0
    old = {"frame": "a", "before": 0.2}
    assert look.pair(old, 0.1) == (0.2, 0.1)


def test_a_cut_turn_keeps_its_saved_lessons_and_is_filed_as_its_own_marker_row(tmp_path, monkeypatch):
    """Intention (Muse-721/724; BUILD_LOG 830): a turn writes what it learned part-way, so a turn cut off (a restart)
    keeps the lessons that reached disk and the next turn goes on from them. The cut turn gets its own marker row: N is
    the lessons saved (checkable against the saved count) and "started, save unknown" is its own count beside N. The
    next finished turn says the concept had already moved, and its own end takes the open mark off."""
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "UNTRAINED_TURN_SECONDS", 1000.0)
    monkeypatch.setattr(module, "CHECKPOINT_SECONDS", 0.0)
    real, calls = module.TrueImageLessonsStep._teach, []

    def teach_then_cut(self, concept, lesson, progress, why):
        calls.append(why)
        if len(calls) == 3:
            raise KeyboardInterrupt("the runner was stopped mid-lesson")
        return real(self, concept, lesson, progress, why)
    monkeypatch.setattr(module.TrueImageLessonsStep, "_teach", teach_then_cut)
    try:
        step.body()
    except KeyboardInterrupt:
        pass
    home = tmp_path / "state" / "visual_learning" / "true_image"
    kept = json.loads((home / "progress.json").read_text())
    assert kept["lessons"] == 2, "the two lessons taught before the cut reached disk (the old code lost them all)"
    assert kept["turn_open"]["turn"] == 0 and kept["turn_open"]["saved_at"], "the turn is still marked open"
    assert _kept_in_the_book(tmp_path / "state" / "models" / "eye" / "picture_head.pt"), "the concepts were saved part-way"
    monkeypatch.setattr(module.TrueImageLessonsStep, "_teach", real)
    monkeypatch.setattr(module, "UNTRAINED_TURN_SECONDS", 0.0)
    said = step.body()
    assert said["lessons_in_all"] == 3, "the next turn goes on from the saved lessons"
    marker = said["after_cut"]
    assert marker["turn"] == 0 and marker["state"] == "cut, no after read"
    assert marker["lessons_saved"] == 2 and marker["started_save_unknown"] == 1
    assert "already moved by the cut turn's 2 saved lessons" in marker["said"]
    assert said["shown"]["look_ahead"]["after_cut"]["lessons_saved"] == 2
    assert "started, save unknown: 1" in said["shown"]["look_ahead"]["said"]
    kept = json.loads((home / "progress.json").read_text())
    assert "turn_open" not in kept, "a turn that ended takes its own open mark off"
    assert kept["cut_turns"][-1]["lessons_saved"] == 2 and len(kept["cut_turns"]) == 1
    assert "after_cut" not in step.body(), "a turn after a turn that ended is not a turn after a cut"



def _kind_keeps(progress: dict, **kept) -> None:
    """Intention (BUILD_LOG 1072, 1080): each kind keeps its own rung and streak in its place row (progress.json
    places[kind]) and the turn takes them back from there, so a test that sets the turn's rung or streak sets them in
    every kept kind's row too - else the kind's own row (filed by the turn before) puts its own back."""
    for row in (progress.get("places") or {}).values():
        if isinstance(row, dict):
            row.update(kept)

def test_a_lesson_whose_error_barely_showed_neither_adds_to_nor_breaks_the_streak(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-28 03:16, plan step 2; BUILD_LOG 845): a lesson whose error changed its picture
    less than the step's own lowest quarter is taught and kept, marked `nothing_to_see`, and leaves the streak as it
    was; a lesson that showed counts as before."""
    from projects.behemoth_eye.eye.errors import error_concept
    _pin(monkeypatch)
    module, step = _step(tmp_path, monkeypatch)
    step.body()
    kept = module.WellPlace(step._home() / "progress.json")
    progress = kept.read()
    first = progress["results"][-1]
    # Intention (BUILD_LOG 945): the kept rows beat and miss by turns, so the step's evidence is neither a pass nor a
    # set-aside — this test is about the streak, which the verdict leaves alone when the evidence is still going.
    progress["results"] = [dict(first, off_shown=1.0, off_corrected=0.9 if i % 2 else 1.1) for i in range(30)]
    progress["streak"] = 3
    _kind_keeps(progress, streak=3)
    kept.write(progress)
    real = error_concept.ErrorConcept.teach

    def worse_on_a_faint_change(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 0.000001, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", worse_on_a_faint_change)
    step.body()
    progress = kept.read()
    assert progress["results"][-1]["nothing_to_see"] is True
    assert progress["streak"] == 3, "a lesson with nothing to see does not break the streak"
    assert len(progress["results"]) == 31, "it is still taught and kept"

    def worse_where_it_showed(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 2.0, 3.0
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", worse_where_it_showed)
    step.body()
    progress = kept.read()
    assert progress["results"][-1]["nothing_to_see"] is False and progress["streak"] == 0


def test_every_held_apart_check_and_its_pass_word_carry_the_faint_reading(tmp_path, monkeypatch):
    """Intention (Muse-740; BUILD_LOG 848): each held-apart check files whether its frames are faint for the step and how
    the step's faint lessons fared; the pass word carries that reading beside it. A reading only — passes still move."""
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    real = error_concept.ErrorConcept.teach

    def better(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    for _ in range(8):
        step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["shown"] and all("said" in row["faint"] for row in kept["shown"]), "every check files the faint reading"
    words = [p["held_apart"] for p in kept["sizes_passed"] + kept["steps_passed"] if "lessons" in p["held_apart"]]
    assert words and all("faint" in w for w in words), "the pass word carries it"
    word = module.HeldApartWord().of([{"size": "1/2", "off_shown": 0.03, "off_corrected": 0.02,
                                       "faint": {"held_apart_faint": 0}}], "1/2")
    assert word["faint"] == {"held_apart_faint": 0}


def test_a_losing_step_asks_the_dataset_generation_system_for_its_kinds_pictures(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-28: "wiring the dataset generation system to this part of the eye"; BUILD_LOG 863):
    at the end of a turn whose step keeps losing, its kind asks for the pictures it shows best in; a failing ask is
    said and the turn's lessons are kept."""
    from warp2.work.side import picture_needs
    module, step = _step(tmp_path, monkeypatch)
    asked = []
    monkeypatch.setattr(picture_needs.PictureNeeds, "due", lambda self, progress, kind, strength, now=None: "city street")
    monkeypatch.setattr(picture_needs.PictureNeeds, "ask",
                        lambda self, progress, kind, topic, now=None: asked.append((kind, topic)) or
                        {"kind": kind, "topic": topic, "pictures": 4})
    said = step.body()
    assert asked == [("lens bending", "city street")] and said["asked_for_pictures"]["pictures"] == 4

    def broken(self, progress, kind, topic, now=None):
        raise OSError("no network")
    monkeypatch.setattr(picture_needs.PictureNeeds, "ask", broken)
    said = step.body()
    assert "no network" in said["asked_for_pictures"]["error"] and said["taught"] >= 1


# Intention (BUILD_LOG 871): a replace a scanner briefly blocks ("Access is denied") does not lose the well's
# progress or the step — fails on the code before 871, which replaced once and raised.
def test_the_well_progress_survives_a_briefly_blocked_replace(tmp_path, monkeypatch):
    """Intention: the first two replaces are refused as on Windows; the progress is still written whole."""
    import os
    from warp2.work.side import true_image_lessons as lessons
    real, refused = os.replace, []

    def blocked(source, target):
        if len(refused) < 2:
            refused.append(target)
            raise PermissionError(13, "Access is denied")
        return real(source, target)

    monkeypatch.setattr(os, "replace", blocked)
    kept = lessons.WellPlace(tmp_path / "progress.json")
    kept.write({"streak": 3})
    assert len(refused) == 2 and kept.read() == {"streak": 3}


def test_a_faint_bend_is_taught_on_a_picture_big_enough_to_show_it_and_says_how_far_it_moved(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-28: "then lets do all of them"; BUILD_LOG 876): each lesson row says how far the bend
    moved pixels; a bend that moves none by SHOWS_PX even at full size is nothing to see (it neither adds to nor
    breaks the streak)."""
    from projects.behemoth_eye.eye.errors import training_size
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(training_size, "SHOWS_PX", 4.0)
    said = step.body()
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    row = kept["results"][-1]
    assert 0 < row["moves_px"] < 4.0, "a 24 x 32 frame: the bend moves its pixels less than the floor even at full size"
    assert row["nothing_to_see"] is True and row["size"] == "1/1", "shown whole, and nothing to see"
    assert said["streak"] == 0


def test_a_lesson_on_a_render_is_the_not_real_heads_and_keeps_the_real_heads_streak(tmp_path, monkeypatch):
    """Intention (Andrew, 2026-10-28: "shovel it to an alternate version of the head that can handle that with its own
    concepts, its own errors, and its own functions"; BUILD_LOG 878): a Hypersim frame (a render) is taught to the
    not-real head's own kind; its row says so; it neither adds to nor breaks the streak; the reality gate learns it."""
    from projects.behemoth_eye.eye.picture_head import reality_gate
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    # Intention (BUILD_LOG 907): one learner a turn — the kind's concept first (the not-real head's own), then a head
    # turn, in which the reality gate (the head's shared reading) learns.
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(reality_gate, "source_reality", lambda frame: False if str(frame).startswith("ai_") else None)
    progress_file = tmp_path / "state" / "visual_learning" / "true_image" / "progress.json"
    said = step.body()
    kept = json.loads(progress_file.read_text())
    row = kept["results"][-1]
    assert row["head"] == "not real"
    assert said["streak"] == 0
    head = WarpEye.for_state(tmp_path / "state").eye.picture_head
    assert "lens bending" in head.other.parts and head.other.parts["lens bending"].lessons == 1
    assert not head.gate.taught(), "the gate held still in the kind's turn"
    _pin(monkeypatch, "head:lens bending")
    step.body()
    kept = json.loads(progress_file.read_text())
    row = kept["results"][-1]
    assert row["head"] == "not real" and row["reality"]["real"] is False
    head = WarpEye.for_state(tmp_path / "state").eye.picture_head
    assert head.gate.taught()
    assert head.other.parts["lens bending"].lessons == 1, "the kind's concept held still in the head's turn"


def test_the_shown_row_names_the_head_it_measured_and_the_frame_s_reality(tmp_path, monkeypatch):
    """Intention (Muse-775; BUILD_LOG 884): every preview row says which head was measured and what the measured frame's
    source says it is, so the scores can be read per head; the not-real head's own pair is named "not real"."""
    module, step = _step(tmp_path, monkeypatch)
    shown = step.body()["shown"]
    assert shown["head"] == "real" and shown["frame_reality"] == "unknown"
    kept = json.loads((tmp_path / "state" / "visual_learning" / "true_image" / "progress.json").read_text())
    assert kept["shown"][-1]["head"] == "real", "kept in the same row"
    from projects.behemoth_eye.eye.picture_head import reality_gate
    monkeypatch.setattr(reality_gate, "source_reality", lambda frame: False if str(frame).startswith("ai_") else None)
    mine, theirs = object(), object()
    heads = SimpleNamespace(eye=lambda: SimpleNamespace(picture_head=SimpleNamespace(
        _other=SimpleNamespace(parts={"blur": mine}))))
    assert module.MeasuredHead().of(heads, mine, "ai_001 frame 3") == {"frame_reality": "not real", "head": "not real"}
    assert module.MeasuredHead().of(heads, theirs, "div2k 7")["head"] == "real"
    assert module.MeasuredHead().of(None, theirs, "x")["head"] == "unknown"


def test_the_shown_row_names_the_lens_shape_that_bent_it(tmp_path, monkeypatch):
    """Intention (Muse-781; BUILD_LOG 895): a lens-bending preview row says which of the two lens shapes (BUILD_LOG 886)
    bent its picture, by the lens maker's own draw: "wide" exactly when the lens's second term is the wide spread."""
    import zlib
    import numpy as np
    from projects.behemoth_eye.eye.errors.makers import SECOND, LensBending
    module, step = _step(tmp_path, monkeypatch)
    shown = step.body()["shown"]
    if shown["kind"] == module.KIND:
        assert shown["lens_shape"] in ("real", "wide")
    else:
        assert "lens_shape" not in shown
    said = set()
    for strength in LensBending.strengths:
        shape = module.LensShape().of(module.KIND, strength)["lens_shape"]
        said.add(shape)
        k1, k2 = LensBending().lens(strength)[:2]
        wide = k1 * np.random.default_rng(zlib.crc32(f"lens|{k1:.9f}".encode("utf-8"))).uniform(-SECOND, SECOND)
        assert (shape == "wide") == bool(np.isclose(k2, wide)), (strength, shape, k2, wide)
    assert said <= {"real", "wide"}
    assert module.LensShape().of("blur", 0.3) == {}


def test_a_step_the_pair_does_not_help_is_set_aside_and_the_well_moves_on(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 945; Andrew: "we need to not block it from learning higher concepts just because it hasn't
    proven something"): a step whose corrected picture is worse than what was shown lesson after lesson is set aside
    (written down with its beats and lessons) and the well moves to the kind's next step; a step that beats what was
    shown more often than not over many lessons passes without ten in a row."""
    from projects.behemoth_eye.eye.errors import error_concept
    _pin(monkeypatch)
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 4)          # the bar: one in 16
    monkeypatch.setattr(module, "PREVIEW_EVERY", 10 ** 9)
    step.body()
    kept = module.WellPlace(step._home() / "progress.json")
    progress = kept.read()
    first = progress["results"][-1]
    before = dict(progress["place"])
    # Intention: eight lessons of this step at its rung, every one worse than shown — set aside.
    progress["results"] = [dict(first, off_shown=1.0, off_corrected=1.5, at=float(i)) for i in range(8)]
    progress["streak"] = 0
    kept.write(progress)
    real = error_concept.ErrorConcept.teach

    def worse(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 1.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", worse)
    step.body()
    progress = kept.read()
    aside = progress.get("set_aside") or []
    assert aside and aside[-1]["kind"] == first["kind"] and aside[-1]["beats"] == 0 and aside[-1]["lessons"] >= 8
    assert progress["results"][-1]["verdict"] == "set aside"
    assert progress["place"] != before, "the well moved on"
    assert progress["streak"] == 0 and progress["rung"] == 0
    # Intention: beating more often than not, over enough lessons, passes without a run of PASS_STREAK.
    from projects.behemoth_eye.eye.errors.lesson_well import LessonWell, Place
    here = progress["place"]
    kind_now, smaller_now, strength_now = LessonWell().steps.at(Place(here["kind"], here["size"], here["strength"]))
    progress["results"] = [dict(first, kind=kind_now, off_shown=1.0, off_corrected=0.5 if i % 4 else 1.5,
                                at=100.0 + i, rung=0, strength=strength_now, smaller_by=smaller_now) for i in range(40)]
    progress["streak"] = 0
    kept.write(progress)

    def better(self, lesson, most=4096, seed=0, learn=True):
        said = real(self, lesson, most=256, seed=seed, learn=learn)
        said["off_shown"], said["off_corrected"] = 1.0, 0.5
        return said
    monkeypatch.setattr(error_concept.ErrorConcept, "teach", better)
    step.body()
    progress = kept.read()
    assert progress["results"][-1]["verdict"] == "pass", progress["results"][-1]["verdict"]


def test_the_readings_before_teaching_never_eat_the_turns_teaching_time(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 949): the turn teaches for its whole time counted AFTER the look-ahead and recheck. Before,
    the clock started first, so a slow full-size look-ahead (27 minutes on 2026-10-30) left the turn one lesson."""
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "TURN_SECONDS", 100.0)
    monkeypatch.setattr(module, "UNTRAINED_TURN_SECONDS", 100.0)
    clock = {"now": 0.0}

    def tick():
        clock["now"] += 1.0
        return clock["now"]
    monkeypatch.setattr(module.time, "monotonic", tick)
    real_read = module.LookAhead.read

    def slow_read(self, *args, **kwargs):
        clock["now"] += 1000.0
        return real_read(self, *args, **kwargs)
    monkeypatch.setattr(module.LookAhead, "read", slow_read)
    said = step.body()
    assert said["taught"] > 1, "a slow reading left the turn one lesson"
    assert said["read_seconds"] >= 1000.0


def test_the_turn_works_at_the_biggest_size_this_machine_can_train_at(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 954; Andrew: "work with what we have ... until we can fit it in"): a saved rung whose
    lessons measured too costly for the turn is lowered to the biggest rung that fits; the step can pass there."""
    from projects.behemoth_eye.eye.errors import error_concept, training_size
    _pin(monkeypatch, "lens bending")
    module, step = _step(tmp_path, monkeypatch)
    monkeypatch.setattr(module, "PASS_STREAK", 2)
    monkeypatch.setattr(training_size, "SMALLEST_SIDE", 6)
    monkeypatch.setattr(training_size.TrainingSize.__init__, "__defaults__", (training_size.FACTORS, 6))
    monkeypatch.setattr(module, "TURN_SECONDS", 1.0)
    monkeypatch.setattr(module, "UNTRAINED_TURN_SECONDS", 1.0)
    step.body()
    kept = module.WellPlace(step._home() / "progress.json")
    progress = kept.read()
    first = progress["results"][-1]
    # Intention: full size (rung 3) measured at 4000 s a lesson — two of them do not fit the turn; rung 2 at 0.01 s does
    # (the turn is 20 s for this judging; the readings' time is counted too, so it is set to nought here).
    progress["results"] = ([dict(first, rung=3, seconds={"pair": 4000.0}, at=float(i)) for i in range(4)]
                           + [dict(first, rung=2, seconds={"pair": 0.01}, at=10.0 + i) for i in range(4)])
    progress["rung"] = 3
    _kind_keeps(progress, rung=3)
    kept.write(progress)
    monkeypatch.setattr(module, "TURN_SECONDS", 20.0)
    monkeypatch.setattr(module, "UNTRAINED_TURN_SECONDS", 20.0)
    step._read_seconds = 0.0
    monkeypatch.setattr(module.LookAhead, "read", lambda self, *a, **k: {"rows": [], "controls": []})
    real = error_concept.ErrorConcept.teach
    monkeypatch.setattr(error_concept.ErrorConcept, "teach",
                        lambda self, lesson, most=4096, seed=0, learn=True: dict(real(self, lesson, most=256, seed=seed, learn=learn), off_shown=1.0, off_corrected=0.5))
    said = step.body()
    progress = kept.read()
    # Intention (BUILD_LOG 956): the turn record says what was taught (rung 2) and what was saved (rung 3).
    assert said["rung_saved"] == 3 and said["rung_taught"] == 2, "the record names the lowered rung it taught at"
    this_turn = [r for r in progress["results"] if r.get("at", 0) > 100.0 and r.get("why") == "lesson"]
    assert this_turn and this_turn[0]["rung"] == 2 and this_turn[0]["size"] == "1/2", "taught at the rung that fits, 1/2"
    assert progress["steps_passed"], "and the step passed there — 1/2 is this machine's top for now"
    assert progress["steps_passed"][-1]["size"] == "1/2"
