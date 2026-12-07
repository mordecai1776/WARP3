# WARP3/design/tests/test_andrews_design.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_andrews_design.py
#  Used by   : run_tests.py (PREFLIGHT_TESTS — the warp does not start if one
#              fails); CHECK_FIXES.bat.
#  Uses      : design/ANDREW_DESIGN.md (his words); projects/behemoth_eye/
#              pairs/pop_config.toml; eye/ladder/glimpse.py; eye/concept_cycle.py;
#              eye/eye.py; eye/concept_blocks.py; eye/activation.py;
#              eye/warp_eye.py; warp2/ask/picture_round.py;
#              warp2/ask/subconcepts.py; numpy.
#  Description:
#    The code checked against Andrew's design, in his exact words. One test
#    per thing he said that the code can be checked for. Fast and plain, so
#    it can run at every start. If a test fails, the code drifted from his
#    word: change the code, never the test.
#  User intention (Andrew, 2026-10-25): stop builders bending his words into
#    something else — "If any of you would have done as asked I could have
#    made this long ago." He said yes to his design living as tests the warp
#    must pass to start. BUILD_LOG 601.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EYE = ROOT / "projects" / "behemoth_eye" / "eye"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "projects"))


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _between(source: str, start: str, end: str) -> str:
    return source[source.index(start):source.index(end, source.index(start) + 1)]


def test_his_words_are_kept_as_the_design():
    """Intention: the design file exists and carries his words, not a summary."""
    words = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("It should never start off with more than a single node.",
                 "we should do rotated flowers of life from centralized points",
                 "three points with the flower on different angles gains a full picture",
                 "the feet the paw the paw pads".lower(),
                 "the subnetwork of any labeled concept pair should freeze when training",
                 "it only fires itself once",
                 "when the master uses the subnetwork, of any kind it should retrain that network",
                 "Everything should be kept. Even if it failed it learned."):
        assert said.lower() in words.lower(), said



def test_three_flower_points_at_different_angles_on_both_ends():
    """Andrew (muse-552): "three points with the flower on different angles gains a full picture"; muse-551: front and back."""
    import numpy as np
    from behemoth_eye.eye.heads.shapes import Shape
    from behemoth_eye.eye.ladder import flower
    from behemoth_eye.eye.ladder.glimpse import _grid
    from behemoth_eye.eye.ladder.looks import Look
    assert flower.FLOWERS == 3, "three is the aim: not two, not four"
    centres = flower.centres((8, 8), 1.0)
    assert len({tuple(np.round(c, 6)) for c in centres}) == 3, "three distinct flower points"
    look = Look(side="data", channel=0, center=(40.0, 40.0), step=(2.0, 2.0), rung=0)
    points, _ = _grid(look, Shape(2, False), flower=True)
    firsts = np.cumsum([0] + flower.shares(64)[:-1])
    folded = [np.sort(np.mod(np.arctan2(*(points[f + 1:f + 7] - points[f]).T), np.pi / 3)) for f in firsts]
    assert not np.allclose(folded[0], folded[1]) and not np.allclose(folded[1], folded[2]), "on different angles"
    assert "_grid(look, PICTURE, flower=True)" in _text(EYE / "painter.py"), "the way out lays the same points"
    # BUILD_LOG 2211: the way in reads them for pictures and a video's frames (flower.FLOWER_MODALITIES).
    assert "flower=sees_by_flower(side.modality)" in _text(EYE / "concept_cycle.py"), "the way in reads them"
    assert flower.sees_by_flower("picture") and flower.sees_by_flower("video"), "pictures and video frames"

def test_every_network_is_born_with_one_node():
    """Andrew (muse-540): "It should never start off with more than a single node." """
    for line in _text(ROOT / "projects" / "behemoth_eye" / "pairs" / "pop_config.toml").splitlines():
        if line.strip().startswith("initial_active_nodes"):
            assert int(line.split("=", 1)[1].strip()) == 1
            return
    raise AssertionError("initial_active_nodes is missing from pop_config.toml")


def test_pictures_are_seen_through_a_rotated_flower_of_life():
    """Andrew (muse-477): "we should do rotated flowers of life from centralized points"."""
    import numpy as np
    from behemoth_eye.eye.heads.shapes import Shape
    from behemoth_eye.eye.ladder.glimpse import _grid
    from behemoth_eye.eye.ladder.looks import Look
    look = Look(side="data", channel=0, center=(40.0, 40.0), step=(2.0, 2.0), rung=0)
    points, _ = _grid(look, Shape(2, False), flower=True)
    r = np.sqrt(((points[1:7] - points[0]) ** 2).sum(axis=1))
    assert np.allclose(r, r[0]) and r[0] > 0, "a flower: its centre, then a ring of six around it"
    closer = Look(side="data", channel=0, center=(40.0, 40.0), step=(1.0, 1.0), rung=0)
    inner, _ = _grid(closer, Shape(2, False), flower=True)
    a = np.sort(np.arctan2(points[1:7, 0] - points[0, 0], points[1:7, 1] - points[0, 1]))
    b = np.sort(np.arctan2(inner[1:7, 0] - inner[0, 0], inner[1:7, 1] - inner[0, 1]))
    assert not np.allclose(a, b, atol=1e-6), "each closer level is rotated"
    # BUILD_LOG 2211 (Andrew 2026-11-23 11:53): and each frame of a video the same way.
    assert "flower=sees_by_flower(side.modality)" in _text(EYE / "concept_cycle.py"), "the Eye reads pictures that way"
    assert "flower=True" in _text(EYE / "painter.py"), "and paints them that way"


def test_the_models_guess_types_and_parts_and_try_them():
    """Andrew (muse-476): guess "types of cats" and "the feet the paw the paw pads", from "a simple LLM", and try them."""
    from warp2.ask.subconcepts import Questions
    assert "kinds or types of cat" in Questions.types("cat")
    assert "parts of a cat" in Questions.parts("cat")
    parts = _between(_text(ROOT / "warp2" / "ask" / "picture_round.py"),
                     "    def _parts(self, state: dict)", "    def _practice(")
    assert "SubconceptTries" in parts and '"parts: skipped' not in parts, "the round guesses and tries; it does not skip"
    tries = _text(ROOT / "warp2" / "ask" / "subconcept_tries.py")
    assert "PictureDatasets" in tries and "_search(" in tries, "pull up a dataset, and if not, make one from search"


def test_the_pieces_come_before_the_kinds():
    """Andrew (muse-471): "whiskers ... lines ... curves ... edges" — built up from the pieces."""
    from warp2.ask.subconcepts import GuessBook
    book = GuessBook(Path("unused-state"))
    page = book.entry("cat")
    page["types"], page["parts"] = ["tabby", "siamese"], ["paw", "whiskers"]
    assert book.untried("cat")[0] == "paw"


def test_a_labeled_pairs_subnetwork_freezes_while_it_trains():
    """Andrew (muse-463): "the subnetwork of any labeled concept pair should freeze when training"."""
    eye = _text(EYE / "eye.py")
    for lesson, end in (("    def teach(", "    def small_pairs("), ("    def teach_looks(", "    def looks_at_and_away("),
                        ("    def teach_rows(", "    def hold(")):
        assert "SubnetworkHold" in _between(eye, lesson, end), lesson.strip()
    assert "SubnetworkHold" in _text(EYE / "concept_blocks.py")


def test_a_network_fires_once():
    """Andrew (muse-467): "it only fires itself once and gives that data to those 80 different places"."""
    pick = _between(_text(EYE / "activation.py"), "    def pick(", "return [name for name in eligible")
    assert "name not in fired" in pick


def test_the_master_retrains_what_it_uses():
    """Andrew (muse-468): "when the master uses the subnetwork, of any kind it should retrain that network"."""
    turn = _between(_text(EYE / "warp_eye.py"), "    def train_pending(", "    def _in_order(")
    assert "self.used_by_master.saw(seen)" in turn and "self.used_by_master.paid(concept)" in turn


def test_what_a_run_learns_is_kept():
    """Andrew (muse-503, 510): "Everything should be kept. Even if it failed it learned." / "A compact version is fine"."""
    cycle = _text(EYE / "concept_cycle.py")
    assert "_in_flight_capture_hook(" in cycle, "a run's learning is written down while it runs"


def test_concept_pairs_are_saved_and_retrained_not_thrown_away():
    """Andrew (2026-10-25): "make sure it is saving and retraining the concept model pairs and not just training and throwing it away"."""
    source = _text(ROOT / "warp2" / "ask" / "picture_round.py")
    weigh = _between(source, "    def _weigh(", "    def _teach(")
    blocks = _between(source, "    def _blocks(", "    def _parts(")
    assert "SubconceptPictures" in weigh, "the round trains its tried sub-concepts, not only its subject"
    assert "self.learning._checkpoint(model)" in blocks, "what the blocks trained is saved"
    assert "kin=kin" in blocks, "a subject and its sub-concepts are never taught as each other's 'is not'"


def test_pictures_are_learned_at_full_size_in_colour():
    """Andrew (2026-10-03, 2026-10-25): "it should be being trained with full size color pictures"."""
    eye = _text(EYE / "eye.py")
    lesson = _between(eye, "    def lesson(", "    def teach(")
    assert "levels_down(" in lesson, "a picture's concept lesson reads every level down to full size"
    pictures = _text(EYE / "warp_pictures.py")
    assert pictures.count("self._picture(path, FULL)") == 3, "every painter lesson keeps the picture full size"
    from behemoth_eye.eye.warp_pictures import FULL, EyePictures
    shown = EyePictures.__new__(EyePictures)
    shown.longest = 64
    assert shown._drawn((768, 576), FULL) == (768, 576), "never shrunk"
    reader = _text(EYE / "heads" / "readers.py")
    assert "every channel the file has" in reader, "every colour the file has"



def test_a_concept_network_has_no_fixed_block_and_is_tiny():
    """Andrew (Intent 10, 2026-10-25): no bare fixed blocks; "All the concept networks should be tiny"; "it should not have any of those set blocks"."""
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_net import PopNet
    net = PopNet("design_check_tiny", classes=2, kind=VECTOR, device="cpu")
    weights = sum(p.numel() for p in net.model.parameters())
    nodes = net.nodes()
    assert nodes == 1
    # One node reading its input: about the input width plus its output, never hundreds of thousands.
    assert weights <= 4 * (net.width + 8) * max(nodes, 1), f"{weights} weights for {nodes} node(s)"


def test_the_pop_up_growth_is_the_only_growth_and_does_one_of_each_per_step():
    """Andrew (2026-10-25): "The pop up network already has a groth system don't make some weird other thing"; "It should be able to promote a node merge nodes and grow one node each step"."""
    pairs = ROOT / "projects" / "behemoth_eye" / "pairs"
    assert not (pairs / "tiny_growth.py").exists(), "no second growth system beside the PopUp's"
    from behemoth_eye.pairs.one_node_at_a_time import ONE_EACH
    assert ONE_EACH == {"add_node", "push_node", "merge_groups"}, "grow, promote and merge: one each per step"
    guard = _text(pairs / "task_guard.py")
    assert "self.one.refuses(proposal, step)" in guard, "every PopUp change asks the guard, which holds it to one of each"


def test_the_cat_picture_waits_until_its_parts_are_learned():
    """Andrew (2026-10-25): "lets pause the cat image until we can learn enough parts to make it"."""
    inbox = ROOT / "state" / "centering_image" / "inbox"
    if not inbox.exists():
        return  # a fresh copy of the code has no requests
    waiting = [p for p in inbox.glob("*.json") if not p.with_suffix(".ack").exists()]
    cats = [p for p in waiting if '"subject": "cat"' in p.read_text(encoding="utf-8", errors="ignore")[:4000]]
    assert not cats, "the cat request is paused (state/centering_image/inbox/paused) until its parts are learned"


def test_depth_is_an_action_pair_taught_exact_depth_at_full_size_in_colour():
    """Andrew (2026-10-25): "have the depth map as a action network pair"; "exact depth map dataset ... at full color and resolution"; "just a matter of matching values"; "making pictures I can see in the picture tab"."""
    from behemoth_eye.eye.depth_painter import DepthPainter, PHOTO_CHANNELS
    from behemoth_eye.eye.painter import Painter
    assert issubclass(DepthPainter, Painter) and DepthPainter("cpu").pair.name == "action:depth", "an action pair, drawn the painter's way"
    assert PHOTO_CHANNELS == 3, "every colour of the photo is read"
    warp = _text(EYE / "warp_eye.py")
    assert 'self.eye.actions.need("depth"' in warp and "DEPTH_FILE" in warp, "one of the Eye's actions, kept with the Eye"
    frames = _text(ROOT / "warp2" / "ask" / "depth_frames.py")
    assert "Hypersim" in frames and "resize" not in frames, "exact depth, frames kept at their full size"
    lessons = _text(ROOT / "warp2" / "work" / "side" / "depth_lessons.py")
    # (2026-10-25, his later words: taught by per-pixel correction — correct_depth.)
    assert "correct_depth(" in lessons and "image_feed(" in lessons, "taught, and its drawings go to the Pictures tab"


def test_depth_is_corrected_per_pixel_by_error_going_through_the_set():
    """Andrew (2026-10-25): "per pixel correction weighted to error but let's have it continue to go through the set normally"."""
    painter = _text(EYE / "depth_painter.py")
    lesson = _between(painter, "    def correct_depth(", "    def draw_depth(")
    assert "pixel_weights=error" in lesson, "each pixel is taught by its own error"
    lessons = _text(ROOT / "warp2" / "work" / "side" / "depth_lessons.py")
    assert "correct_depth(" in lessons and "frames.next()" in lessons, "once per frame, the set gone through in order"


def test_untrained_training_goes_first():
    """Andrew (2026-10-26): "Set training as priaiorty if things are untrained"."""
    turns = _text(ROOT / "warp2" / "work" / "side" / "turns.py")
    take = _between(turns, "    def take(self, cadence", "    def _untrained_first(")
    assert "self._untrained_first(" in take, "the side turns ask for untrained training before their usual order"
    lessons = _text(ROOT / "warp2" / "work" / "side" / "depth_lessons.py")
    assert "    def untrained(self)" in lessons, "the depth lessons say when they are still untrained"


def test_every_error_is_its_own_concept_pair_and_new_ones_are_sussed_out():
    """Andrew (2026-10-26): "I said it should be trained like that and we need to cover all error types and we need to be able to sus out more"; "the positive should be the correct image, perfect, and the other one, negative, should be a point of origin"."""
    errors = EYE / "errors"
    makers = _text(errors / "makers.py")
    assert makers.count("(Maker):") >= 15 and "MAKERS = (LensBending()" in makers, "every kind of error, lens first"
    well = _text(errors / "lesson_well.py")
    assert "KINDS = tuple(maker.name for maker in MAKERS)" in well, "the well goes through every kind"
    concept = _text(errors / "error_concept.py")
    assert 'f"error:{self.kind}"' in concept, "each kind its own pair"
    assert "self.pair.normal.learn_values(" in concept and "self.pair.inverse.learn_values(" in concept, "both ways taught"
    # (BUILD_LOG 732, Andrew "yes to both": the negative is the point of origin, the positive the true picture.)
    assert "negative the point of origin, positive the true picture" in concept, "negative the point of origin, positive the true picture"
    assert 'f"error:{self.kind}:origin"' in concept and "self.origin.inverse.learn_values(" in concept, "the origin pair taught where pixels came from"
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "concept_for(lesson.kind)" in step, "each lesson taught to its own kind's pair"
    assert "suspects.offer(" in step and "Suspected new error" in step, "what is left wrong is grouped and new errors told"


def test_lessons_start_small_and_train_bigger_as_it_gets_better():
    """Andrew (2026-10-26): "then lets do that and have a system to keep training with the larger things as it gets better"; full size still where it ends ("trained on full size colour pictures")."""
    sizes = _text(EYE / "errors" / "training_size.py")
    assert "FACTORS = (8, 4, 2, 1)" in sizes, "small first, full size last"
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    # (BUILD_LOG 876: at its size, made bigger where a faint bend would not show — Andrew: "then lets do all of them".)
    assert "size.truth_at(frame, shown_by)" in step and "size.showing(rung" in step, "each lesson taught at its size"
    assert 'progress["rung"], progress["streak"] = rung + 1, 0' in step, "bigger once it beats what it was shown"
    # Andrew (2026-10-29 22:35): "why they're not running at full size ... shouldn't be the criteria that you should
    # base things around of. The reason why they trained at lesser size is so they could be trained at all ... We need
    # to work with what we have here ... we have to deal with what we have until we can fit it in." — the ladder's top
    # is the biggest size this machine can train at, by measured cost (BUILD_LOG 954); full size when it fits.
    assert "self._fits().is_top(" in step and "if verdict == PASS and not at_top:" in step, \
        "a step passes at the top that fits this machine"
    fits = _text(ROOT / "warp2" / "work" / "side" / "size_that_fits.py")
    assert "cost * self.lessons_needed <= self.turn_seconds" in fits, "the top is measured, not set"


def test_true_image_trains_longer_while_untrained_and_suspects_only_from_passed_steps():
    """Andrew (2026-10-26): "yes" — more training time while untrained, and the suspect check ignores what is still being learned."""
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "UNTRAINED_TURN_SECONDS if self.untrained() else TURN_SECONDS" in step, "longer turns while untrained"
    assert 'if why == "recheck":' in step, "suspects only from steps already passed"


def test_each_kind_goes_strongest_first():
    """Andrew (2026-10-26), on starting each error at its strongest: "Yes let's get it done"."""
    from behemoth_eye.eye.errors.lesson_well import Steps
    steps = Steps()
    for kind in steps.kinds:
        sizes = [abs(s) for s in steps.by_kind[kind]]
        assert sizes == sorted(sizes, reverse=True), kind


def test_the_error_lessons_use_every_picture_dataset():
    """Andrew (2026-10-26): "Lets change that for the errors to use them all because it should all be simulated data"."""
    pictures = _text(ROOT / "warp2" / "ask" / "all_pictures.py")
    for source in ('"blender"', '"references"', '"pulled"', '"curated incoming"', '"image references"', '"nyu"'):
        assert source in pictures, source
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    # (BUILD_LOG 755: the hub photos are passed in too.)
    assert "AllPictures(self.shared.state, self._home(), frames, hubs=hubs)" in step, "Hypersim, the hub photos and every local dataset, in turn"


def test_new_error_finding_is_built_but_kept_out_of_training():
    """Andrew (2026-10-26): "Now is there a system to determine new kinds of error yet?"; "yes but keep them out until we get the system a bit more trained"."""
    new = _text(EYE / "errors" / "new_errors.py")
    for part in ("class SuspectConcept", "class RealityCheck", "class SplittingSuspects"):
        assert part in new, part
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "new_errors" not in step, "kept out of the live training until Andrew says so"


def test_the_negative_is_the_point_of_origin_and_the_pixel_itself_is_read():
    """Andrew (2026-10-26): "negative, should be a point of origin"; "yes to both lets get this thing working" — the negative learns where each pixel came from, taught by the result; the pixel itself is among the flower's points."""
    concept = _text(EYE / "errors" / "error_concept.py")
    assert "OriginStep().step(" in concept, "the point of origin taught by the result"
    assert "np.vstack([[0.0, 0.0], offsets(POINTS, 0.0)])" in concept, "the pixel itself first among the flower's points"


def test_the_error_pairs_have_an_activation_layer_like_the_other_concept_pairs_and_it_trains():
    """Andrew (2026-10-26): "Ya make it just like the one for the other concept pairs, and we should be training it to go on and get it in and running"."""
    activation = _text(EYE / "errors" / "error_activation.py")
    assert "from ..activation import REST, ActivationLayer" in activation and "ActivationLayer(ROLE, WIDTH" in activation, "the Eye's own activation layer"
    assert "def cascade(" in activation, "runs what it activates, looking again until it settles"
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    # Intention (Codex-198): follow the native head's delegation; the old inline-save spelling no longer
    # identifies whether activation is taught and persisted, and blocked the live prestart gate.
    assert "told = head.teach(lesson, helps=" in step and "self._head.save()" in step, "each lesson taught through the head and kept"
    # (BUILD_LOG 878: to the head the lesson's source belongs to — the real head, or the not-real head.)
    # Intention (Codex227; BUILD_LOG907): native delegation must preserve the selected learner,
    # so a concept-only turn cannot accidentally co-train activation through a default argument.
    assert "said = head.head_for(real).teach(lesson, helps=helps, learn=learn)" in step, "native head receives the learner selection"
    assert "learn=KindChoice.head_learn(learner)" in step, "dispatch forwards the chosen head learner"
    assert "save_picture_head()" in step, "head persistence reaches the Eye's writer"
    head = _text(EYE / "picture_head" / "head.py")
    assert "self.activation.teach(shown, lesson.truth, lesson.kind, helps=helps," in head, "the shown kind and clean truth train activation"
    assert '"activation": self.activation.kept()' in head, "activation weights included in the saved head"


def test_true_image_keeps_its_priority_until_the_kind_it_is_on_has_passed():
    """Andrew (2026-10-27), on keeping the true-image lessons first until their kind of error has fully passed, not just one step: "Then do it"."""
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    body = _between(step, "    def untrained(self) -> bool:", "    def turn_seconds(self)")
    assert "len(steps.by_kind[kind]) * len(steps.shown_at)" in body, "untrained until every step of the kind it is on has passed"


def test_the_error_lessons_cover_more_of_the_real_world():
    """Andrew (2026-10-27), on whether the data covers the real world: "Then lets correct it" — clean high-resolution outdoor photos, strengths anywhere between the steps, a real lens."""
    pictures = _text(ROOT / "warp2" / "ask" / "all_pictures.py")
    assert '("div2k", "mAiello00/DIV2K", "DIV2K_train_HR")' in pictures, "clean 2K photos, mostly outdoors"
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "between=True" in step and "hubs=hubs" in step, "live lessons drawn between the steps, the hub photos in turn"
    makers = _text(EYE / "errors" / "makers.py")
    assert "k2 * r2 * r2" in makers and "p2 * (r2 + 2.0 * x * x)" in makers, "a second bend term and a tilt"


def test_big_lessons_are_measured_on_a_grid_so_training_keeps_its_pace():
    """Andrew (2026-10-27), on measuring each lesson on an even sample of pixels so the 2K photos do not slow training: "sure do so"."""
    concept = _text(EYE / "errors" / "error_concept.py")
    assert "rows, cols = _grid(high, wide, MEASURE)" in concept, "each lesson measured on an even grid"


def test_the_tag_proposals_ask_more_clearly_and_the_eye_writes_its_results_into_the_kg():
    """Andrew (2026-10-27): "go on and do both as long as you can do so without altering its form or function"."""
    asking = _text(ROOT / "warp2" / "tags" / "proposals.py")
    assert "Names already taken (do not propose any of these again)" in asking and "def ask_text(" in asking
    assert "rule_forms.check(family, rule, name)" in asking, "what code accepts is checked the same way"
    facts = _text(ROOT / "warp2" / "work" / "side" / "eye_facts.py")
    assert 'store.assert_fact(subject, "has", attr=attr, value=value)' in facts, "through the store's own writer, plain has facts"
    step = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "TrueImageFacts().write(" in step


def test_each_error_is_told_by_its_own_trained_pair_that_feeds_the_next():
    """Andrew (2026-10-27): "it should be able to ... tell the lense the camera the compression and any error and trace that
    back to reality and have that fed into the concept pairs"; "Each one should be done with a trainded model pair that
    feed into each other"."""
    concept = _text(EYE / "errors" / "error_concept.py")
    assert 'self.reading = PopPair(f"error:{self.kind}:reading"' in concept, "each error has its own reading pair"
    assert "self.reading.learn_values(states, wanted)" in concept, "taught as a pair from each lesson's exact numbers"
    assert "width=3 + len(self.numbers)" in concept, "the reading feeds the origin pair"
    makers = _text(EYE / "errors" / "makers.py")
    assert "def parameters(self, strength: float)" in makers, "each maker says how its error was made"


def test_the_picture_head_is_made_of_concept_pairs_and_every_picture_goes_through_it():
    """Andrew (2026-10-27): "This is off and does not fit the system it should all use concept pairs for all of these and
    these should act as the picture head"; chose: each a concept pair, defined, found hidden from data and activated like
    the rest, and together they are the picture head; "just get it done"."""
    book = _text(EYE / "picture_head" / "book.py")
    assert "class HeadBook(ConceptBook):" in book, "the head's concepts are the Eye's own ConceptBook and ConceptPair"
    head = _text(EYE / "picture_head" / "head.py")
    assert "self.activation = ErrorActivation(device)" in head, "an activation layer over them, the Eye's own kind"
    assert "def add_hidden(self, found_in: list) -> str:" in head, "new kinds found from data, like hidden concepts"
    eye = _text(EYE / "eye.py")
    assert "self.picture_head = PictureHead(device)" in eye, "part of the Eye"
    assert "taken = self._through_head(taken)" in eye and "taken = self._through_head(taken, reality=True" in eye, \
        "every picture the Eye sees or learns goes through it"
    lessons = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "self._head = HeadConcepts(self.shared.state)" in lessons, "the lessons teach the Eye's head"
    readers = _text(EYE / "heads" / "readers.py")
    assert "CameraRecord().of(picture)" in readers, "the option to read what the file says of its lens, camera and compression"



def test_the_picture_head_reads_depth_and_temperature_and_says_what_it_does_not_know():
    """Andrew (2026-10-27): "Make sure things like depth and temperature are in there as well" (chose: reality readings);
    "There should also be something for those when they are unknown"."""
    head = _text(EYE / "picture_head" / "head.py")
    assert "self.depth = DepthReality()" in head and "self.temperature = TemperatureReality(device)" in head
    assert "self.unknowns = Unknowns()" in head, "what it could not tell is kept to learn from"
    known = _text(EYE / "picture_head" / "known.py")
    assert "known = bool(taught) and sure >= 1.0 - UNSURE_BEYOND" in known, "known only when taught and its halves agree"


def test_the_head_loops_to_what_is_nearest_reality_with_the_right_activations():
    """Andrew (2026-10-27): "we just need a way to give it the right activations and have it loop where it get the
    closest to reality sent the the next part of the eye"; on scaling resolution: "Then do so"."""
    through = _text(EYE / "picture_head" / "through.py")
    assert "kind = min(tries, key=lambda k: tries[k][0])" in through and "if nearer >= away:" in through
    lessons = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert 'head.teach(lesson, helps=bool(said["off_corrected"] < said["off_shown"]),' in lessons
    makers = _text(EYE / "errors" / "makers.py")
    assert "*(Resize(method) for method in RESIZED), *(Upscaled(method) for method in RESIZED)" in makers


def test_corruption_of_the_media_is_in_and_what_it_destroyed_is_left_unknown():
    """Andrew (2026-10-27): "are corruption errors of different kinds if media in there as well?"; "We need to get that in
    there as well"; "we need to leave some parts unknown so we dont have it feed weird answers at times"."""
    makers = _text(EYE / "errors" / "makers.py")
    assert "BrokenData(), CutOff(), LostBlocks(), RowSlip(), ChannelMixup(), DeadAreas(), WrongWidth())" in makers
    concept = _text(EYE / "errors" / "error_concept.py")
    assert "colour[lost[where[:, 0].astype(int), where[:, 1].astype(int)]] = 0.0" in concept, "lost: left as shown"


def test_the_dataset_generation_system_feeds_the_picture_head_and_the_concept_pairs():
    """Andrew (2026-10-28): "look into wiring the dataset generation system to this part of the eye as well as the normal
    concept pairs"; "go on and do so"."""
    lessons = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "topic = needs.due(progress, kind, strength)" in lessons, "a losing step asks for its kind's pictures"
    pictures = _text(ROOT / "warp2" / "ask" / "all_pictures.py")
    assert '("needs", "visual_learning/needs", "**", None)' in pictures, "what came is taught from"
    concepts = _text(ROOT / "warp2" / "work" / "side" / "picture_concepts.py")
    assert "ConceptDatasets(" not in concepts, "the measuring step measures; the ask is its own step (BUILD_LOG 868)"
    assert "return concept_worth.refresh(learning, model, references)" in concepts, "measurement still stores its report"
    acquisition = _text(ROOT / "warp2" / "work" / "side" / "concept_datasets.py")
    assert "discover_and_create_needed" in acquisition and "ingest_into_visual_learning" in acquisition, \
        "dataset acquisition capability remains available independently of this diagnostic"
    # Intention (BUILD_LOG 868): and it is wired to the normal concept pairs — its own step, in the order, not
    # chosen by the measurement.
    step = _text(ROOT / "warp2" / "work" / "side" / "concept_datasets_step.py")
    assert "ConceptDatasets(self.shared.root, self.shared.state).feed(names=names)" in step, "the pairs are fed"
    assert "ConceptDatasets.thin(" in step and "weak(" not in step and "REPORT" not in step, "chosen by pictures"
    # Intention (BUILD_LOG 894): in the order wherever it sits (a step added after it moved its closing bracket).
    order = _between(_text(ROOT / "warp2" / "work" / "side" / "turns.py"), "ORDER = (", "\n\n")
    assert "ConceptDatasetsStep" in order, "the step is in the order"


def test_a_faint_error_is_counted_in_pixels_and_below_what_shows_it_is_unknown():
    """Andrew (2026-10-28): "we need to do some research on the subject and get a better read"; "then lets do all of them"
    (design/research/FAINT_LENS_BEND.md)."""
    sizes = _text(EYE / "errors" / "training_size.py")
    assert "SHOWS_PX = 4.0" in sizes and "def showing(" in sizes, "a lesson is shown where its error moves pixels"
    head = _text(EYE / "picture_head" / "head.py")
    assert '"why": "too faint to show at this size"' in head, "below the floor the head says unknown"
    assert "self.lenses.add(lens," in head, "pictures from one lens add up to one reading"


def test_reality_comes_first_and_what_is_not_real_goes_to_its_own_head():
    """Andrew (2026-10-28): "The main thing is that we need to sit there and build all of the concepts that we need in
    order to get reality and reality detection ... shovel it to an alternate version of the head that can handle that
    with its own concepts, its own errors, and its own functions"; its kinds learned, empty to start."""
    through = _text(EYE / "picture_head" / "through.py")
    assert 'if reality_said is not None and reality_said.get("answer") == "not real":' in through
    head = _text(EYE / "picture_head" / "head.py")
    assert 'self._other = PictureHead(self.device, real=False)' in head, "its own head, empty to start"
    lessons = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert 'said["reality"] = head.gate.teach(lesson.truth, real)' in lessons, "the gate learns from sources that say"


def test_the_readings_are_one_general_system_any_network_can_use_where_it_helps():
    """Andrew (2026-10-28): "we need to have it as a general data system where all the networks can feed off of it ...
    It should be something that's ran and then anything can use and can be trained to use if helpful through an
    activation system"; "like edges or different alterations that can happen, different signs that was taken as a
    picture or as a video"."""
    shelf = _text(EYE / "readings" / "shelf.py")
    assert "def run(self, picture, names=None, told=None)" in shelf, "each reading runs once per picture"
    use = _text(EYE / "readings" / "use.py")
    assert "ActivationLayer(f\"readings:{user}\"" in use, "an activation layer per network chooses its readings"
    readings = _text(EYE / "picture_head" / "head_readings.py")
    for name in ('Producer("edges"', 'Producer("taken as"', "Producer(FIRES + kind", 'Producer("straight lines"'):
        assert name in readings, name


def test_the_cycles_can_loop_in_the_order_learned_guarded_by_temperature():
    """Andrew (2026-10-28): "running in the proper order to gain the maximum efficiency, or rerunning if needed ...
    initial check, then run a different one, then run it again ... build that in to the concept network itself and the
    action pairs. We can guard this by the temperature mechanism, same as we did with the other two. We just need to
    make sure it can do loops." (The other two: settle until quiet, and the soft cut-offs.)"""
    loops = _text(EYE / "loops.py")
    assert "def soft(change: float, cut: float)" in loops and "COOLING" in loops, "the soft cut, cooling"
    for cycle in ("concept_cycle.py", "action_cycle.py"):
        source = _text(EYE / cycle)
        assert "Rerun(self.settings)" in source and "self.order.sort(" in source, cycle
    assert "Rerun(" in _text(EYE / "errors" / "error_activation.py")
    assert "MOST_PASSES" in _text(EYE / "picture_head" / "through.py")


def test_training_closest_to_what_needs_to_run_goes_first():
    """Andrew (2026-10-28): "What about all of the training it should be doing"; "it should train the closest thing to
    what needs to be run first"."""
    rings = _text(ROOT / "warp2" / "train" / "closeness.py")
    assert 'RINGS = (\n    ("learn_true_image",),' in rings, "the stage being built is closest"
    front = _text(ROOT / "warp2" / "train" / "front.py")
    assert "for verb in ring for ring in RINGS" in front or "for ring in RINGS for verb in ring" in front, \
        "the rings are the training front, read out flat"


def test_the_most_basic_concepts_first_the_worst_weighted_by_the_front_and_nothing_gated():
    """Andrew (2026-10-29): "set up the trainer to train the most basic concepts first ... It should constantly train
    everything, but you're constantly trying to train the thing that was worst in accordance with training the things
    that are closest to the front." / "we need to not block it from learning higher concepts just because it hasn't
    proven something. The fact that it hasn't proven something shouldn't be a barrier"."""
    from warp2.train.front import Front
    from warp2.train.worst_first import Candidate, WorstFirst
    from warp2.work.side.true_image_choice import KindChoice
    # The front weighs by place, from its own length — no set number.
    front = Front(["edges", "curves", "parts", "depth"])
    assert front.weight("edges") == 1.0 and front.weight("depth") == 0.25
    # Never measured is as bad as it gets: the unproven thing is tried, not skipped.
    pick = WorstFirst(front)
    assert pick.pick([Candidate("edges", 0.2, 5.0), Candidate("curves", None, 5.0)]) == "curves"
    # The worst at the front wins over the worst at the back.
    assert pick.pick([Candidate("edges", 1.0, 5.0), Candidate("depth", 1.0, 5.0)]) == "edges"
    # Everything keeps training: the thing that waited longest wins once its wait passes the mean.
    assert pick.pick([Candidate("edges", 1.0, 1.0), Candidate("depth", 0.0, 1000.0)]) == "depth"
    # The well: every kind is a candidate every turn — a ladder place never gates the kinds behind it.
    rows = [{"why": "lesson", "kind": "lens bending", "off_shown": 0.04, "off_corrected": 0.04, "at": 1.0,
             "head": "real"}]
    choice = KindChoice(("lens bending", "defocus blur", "compression"))
    names = [c.name for c in choice.candidates({"results": rows}, now=2.0)]
    assert [n for n in names if n in ("lens bending", "defocus blur", "compression")] == \
        ["lens bending", "defocus blur", "compression"]
    # Andrew (2026-10-29): "the head should run and learn the same as the concept pair system" — the head's parts are
    # learners in the same pool, each right behind its kind, the activation layer last.
    assert names[1] == "head:lens bending" and names[-1] == "head:activation"
    turns = _text(ROOT / "warp2" / "work" / "side" / "turns.py")
    assert "training = [step for step in mine if step.learning]" in turns, "every training step is in the pool"
    well = _text(ROOT / "warp2" / "work" / "side" / "true_image_lessons.py")
    assert "self._choice.choose(progress)" in well and "after.kind != place.kind" in well, \
        "the well picks its kind by worst times front and a pass moves on within the kind only"


def test_the_builders_are_scored_by_the_record_and_the_gate_sets_aside_the_lowest_first():
    """Andrew (2026-10-31): "We need to start giving scores for the hourly models that make changes and reduce ability
    based of of said scores." BUILD_LOG 1005."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "giving scores for the hourly models that make changes and reduce ability" in design
    for name in ("entries", "marks", "scores", "ability", "last_good", "triage"):
        assert (ROOT / "warp2" / "builders" / f"{name}.py").is_file(), f"warp2/builders/{name}.py is the {name}"
    scores = _text(ROOT / "warp2" / "builders" / "scores.py")
    assert "(held - int(marked)) / n" in scores and "(n / (n + 1.0))" in scores, "the score is a share weighed by evidence"
    ability = _text(ROOT / "warp2" / "builders" / "ability.py")
    assert "(1.0 - self.score(author)) / 2.0" in ability, "ability is a gradient of the score"
    gate = _text(ROOT / "warp2" / "control" / "preflight.py")
    assert "Triage(root" in gate and "_gate_once(root)" in gate, "a failed gate is tried again with changes set aside by score"
    watch = _text(ROOT / "warp2" / "integrity" / "source_watch.py")
    assert "LastGood(self.root, self.state).keep(" in watch and "Scores(self.root, self.state).refresh()" in watch


def test_the_eye_uses_its_parts_one_look_at_a_time():
    """Andrew (2026-11-03 22:17): "Also the eye should be using all of its parts one at a time to keep down on
    memory." BUILD_LOG 1154."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "the eye should be using all of its parts one at a time to keep down on memory" in design
    keeping = _text(EYE / "keeping.py")
    assert "def put_away_unused(eye, folder: Path, device: str)" in keeping, "parts not in this look are put away"
    assert "put_away_unused(eye, folder, device)" in keeping, "put away before another part is read"
    assert "self.look_began = next(_USE)" in _text(EYE / "eye.py"), "each look marks when it began"


def test_the_public_kg_and_eye_are_shared_and_the_share_trusts_nothing_unproven():
    """Andrew (2026-11-03 22:17): "The kg should have been separated out into public and private parts and the seed
    should get all the public and all of the ones connected should have the same updating public kg and the same goes
    for the eye." (23:33): "We also need to have it work in a zero trust way." BUILD_LOG 1155, 1156."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "separated out into public and private parts" in design
    assert "We also need to have it work in a zero trust way." in design
    from warp2.graph_play.sides import side_by_kind
    assert side_by_kind("concept:dog") == "public", "knowledge kinds are public"
    assert side_by_kind("eye:paw") == "public", "the Eye's knowledge is shared"
    assert side_by_kind("projects/behemoth_eye/x.py").startswith("private:"), "his projects stay his"
    assert side_by_kind("state/asked/x.json").startswith("private:"), "his state stays his"
    assert 'verb = "share_public_kg"' in _text(ROOT / "warp2" / "work" / "side" / "share.py"), "the share is a step"
    trust = _text(ROOT / "warp2" / "share" / "trust.py")
    assert "Ed25519PrivateKey" in trust and "def signed_by(" in trust and "def trust(self, machine" in trust, \
        "every chunk signed; only a machine he trusted by its key's fingerprint is read"
    feed = _text(ROOT / "warp2" / "share" / "feed.py")
    assert "def _quarantine(" in feed and '"refused"' in feed and '"kept"' in feed, \
        "a bad chunk is quarantined; a peer cannot make private public or end this machine's own facts"


def test_levels_of_control_and_a_family_never_pays_itself():
    """Andrew (2026-11-04 00:01): "First we need to make sure the system recognizes levels of control. The nexuses
    should be able to layer in levels. ... all within the same family it dose not produce coins and just dose so
    between nexus families." (00:03): "Basically we need internal coins and external coins". BUILD_LOG 1159/1160."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "the system recognizes levels of control. The nexuses should be able to layer in levels." in design
    assert "Basically we need internal coins and external coins" in design
    from warp2.nexus.levels import GOLEM, PERSONAL, EXTENSION, HIGHER, Standing, level_named
    assert GOLEM < PERSONAL < EXTENSION < HIGHER and level_named("5") == 5 and level_named("extension") == EXTENSION, \
        "the nexuses layer in levels, as deep as they come"
    from warp2.nexus.control import may_direct
    home = Standing("pc", "k1", "fam-a", PERSONAL)
    server = Standing("server", "k2", "fam-a", EXTENSION)
    phone = Standing("phone", "k3", "fam-a", GOLEM)
    stranger = Standing("other", "k4", "fam-b", HIGHER)
    assert may_direct(home, server) and may_direct(home, phone), "his own nexus directs its whole family"
    assert not may_direct(server, home), "a higher nexus never directs the personal nexus"
    assert not may_direct(phone, home) and not may_direct(phone, server), "a golem directs nothing"
    assert not may_direct(stranger, phone) and not may_direct(home, stranger), "no family directs another"
    coins = _text(ROOT / "warp2" / "nexus" / "coins.py")
    assert "kind = INTERNAL if same else EXTERNAL" in coins, "work inside a family is internal, between families external"
    assert "def internal(self, family: str, machine: str)" in coins and "def between(self, family: str, other: str)" in coins, \
        "the two kinds are read apart, never added together"


def test_a_concepts_parts_are_a_true_tree_with_no_hard_cap_anywhere():
    """Andrew (2026-11-05 18:57-19:11, BUILD_LOG 1277): "make the growth signal a bigger than average signal"; "no
    limits on how many subnetworks a concept can have going into it"; "The subconcept pairs should have subconcept
    pairs of their own, making a true tree. The activation system should be what determines whether it fires or
    not."; "There should never be a hard cap anywhere ever". Intention: his words kept, and the code checked for
    each one. BUILD_LOG 1280."""
    import importlib.util
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("let's make the growth signal a bigger than average signal",
                 "There should also be no limits on how many subnetworks a concept can have going into it.",
                 "The subconcept pairs should have subconcept pairs of their own, making a true tree.",
                 "There should never be a hard cap anywhere ever"):
        assert said in design, said
    spec = importlib.util.spec_from_file_location("_prerequisites_for_design", EYE / "prerequisites.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    book = module.PrerequisiteBook()
    parts = ["part%d" % n for n in range(40)]
    assert book.link("dog", parts) == parts, "no limit on how many parts a concept has"
    book.link("part0", ["toe", "dog"])
    tree = book.tree("dog")
    assert tree.index("toe") < tree.index("part0") and "dog" not in tree and len(tree) == 41, \
        "parts have parts of their own: a true tree, deepest first, a loop never followed"
    pick = _between(_text(EYE / "activation.py"), "    def pick(", "    def signed(")
    assert "MAX_ACTIVATED" not in pick and "[:" not in pick, "the activation rule alone says what fires, no cap"
    assert "def fires(" in _text(EYE / "activation.py"), "each part fires by the activation layer's own rule"
    assert "MOST_NAMES" not in _text(ROOT / "warp2" / "ask" / "subconcepts.py"), "no cap on names per answer"
    grown = _text(EYE / "grown.py")
    assert "def average(" in grown and "def since(" in grown, "the growth signal is a pair bigger than the Eye's average"


def test_the_models_are_held_small_as_dehydrated_tokens_each_tensor_kept_once():
    """Andrew, 2026-11-11: the models themselves stored "As dehydrated tokens" - "In the same way and function." -
    and "yes and get something in for when the other part is done". The Eye's tensor book keeps each distinct
    tensor once, by its tag, and gives it back exactly."""
    import importlib.util
    import tempfile
    import numpy as np
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("storing the actual models themselves. As dehydrated tokens.",
                 "In the same way and function.",
                 "yes and get something in for when the other part is done"):
        assert said in design, said
    home = EYE / "held_small"
    spec = importlib.util.spec_from_file_location("_held_small_for_design", home / "__init__.py",
                                                  submodule_search_locations=[str(home)])
    package = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = package
    spec.loader.exec_module(package)
    book_module = importlib.import_module(spec.name + ".book")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        book = book_module.TensorBook(folder)
        values = np.arange(12, dtype=np.float32).reshape(3, 4)
        first = book.put(values)
        again = book.put(values.copy())
        assert first == again and book.count() == 1, "a tensor that repeats is kept once, by its tag"
        back = book.get(first)
        assert back.dtype == values.dtype and back.shape == values.shape and np.array_equal(back, values), \
            "the tensor comes back exactly as it was put"
        book.close()
        book.index.close()  # Windows will not let go of an open index file


def test_nothing_is_kept_for_what_is_not_running_and_the_eye_reads_its_pairs_from_the_book():
    """Andrew, 2026-11-11: "The memory used should be adaptive not set"; "it should not hold water for things not
    running to be adaptive it should adapt to the current state to adapt to a future event isnt adaptive its cautious
    that is not the rule"; and, on the Eye loading its pairs from the tensor book, "lets go with you recommendation".
    Intention: his words kept, and the code checked for each one. BUILD_LOG 1548."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("The memory used should be adaptive not set",
                 "it should not hold water for things not running to be adaptive it should adapt to the current state",
                 "and differ from the norm was differ from the set group",
                 "The size and the shape of the clusters should have no limit.",
                 "it should also count ones that are close enough to the known chunk",
                 "the important thing is that ours are faster than normal files",
                 "lets go with you recommendation"):
        assert said in design, said
    owed = _between(_text(ROOT / "warp2" / "work" / "background_room.py"), "    def owed(", "    def _look_when_due(")
    assert "return self.most" not in owed and owed.rstrip().endswith("return 0"), \
        "a program that is not running now has nothing kept for it"
    assert "max(0, self.most - size)" in owed, "while it runs, only what it may still grow by is kept"
    keeping = _text(EYE / "keeping.py")
    # four since BUILD_LOG 1570: the three places a pair is written, and the master and activation layers held apart;
    # since 2026-11-21 ("then do so" - the Eye from its book alone) each is kept ONLY small, with no file
    assert keeping.count("keep_beside_only(target, ") == 4, "every place a pair is written keeps it only small"
    assert "torch.save(" not in keeping, "no pair, layer or Eye file is written whole any more"
    assert "keep_home_only(path, whole" in keeping and "saved = read_home(path)" in keeping, \
        "the Eye's own file is kept only small and read from the tensor book (BUILD_LOG 1570; 2026-11-21)"
    warp_eye = _text(EYE / "warp_eye.py")
    assert "lambda p: torch.save(" not in warp_eye.replace("_atomic(path, lambda p: torch.save(data, p))", ""), \
        "every torch file the warp's Eye writes goes through _atomic_torch, which keeps it small (BUILD_LOG 1570)"
    assert "saved = read_beside(path)" in keeping, "a pair is read from the tensor book while it matches its file"
    door = _text(EYE / "held_small" / "door.py")
    assert "!= stamp_of(target)" in door, "an older small form is never read in place of a newer pair file"
    mould = _text(ROOT / "projects" / "behemoth_eye" / "pairs" / "mould.py")
    assert 'key != "seed"' in mould, "two saved networks that differ only by seed share the mould"


def test_his_words_on_gains_epochs_and_evidence_first_are_kept():
    """Andrew, 2026-11-11 21:31-22:01: memory saved in the moment; separations "until it stops giving gains as a rule
    instead of just set points of separation"; in epochs that "move on to the next when the current is learned";
    learned = "Both, in that order"; and "test everything for the best way that can be by evedence before putting it
    in". Intention: his words kept. By his last words the rule itself is not put in until the evidence is. BUILD_LOG 1550."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("It works in chunks of time and not in the moment",
                 "until it stops giving gains as a rule instead of just set points of separation",
                 "if it works we should put this basic set rule everywhere",
                 "the separations should happen in epochs where they move on to the next when the current is learned",
                 "should be able to done forever",
                 "Both, in that order",
                 "dont go hog wild test everything for the best way that can be by evedence before putting it in"):
        assert said in design, said


def test_his_words_on_time_and_gain_mergers_fractals_and_the_one_pattern_of_many_are_kept():
    """Andrew, 2026-11-11 22:09-22:48: "the measure should be judged by time and gain"; "no epoch can ever be truly
    finished the best case is a higher overview that leads to a merger"; the fractal "by types of separation";
    datasets, images, audio, 3d, "all with time", "all in tag formats"; and "it is one from an infinite amount there
    is a base and yes that is what I set up". Intention: his words kept. Nothing of the rule is in the warp before
    the evidence (his 22:01 words). BUILD_LOG 1552."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("the measure should be judged by time and gain",
                 "the case where set group gains all and the rest is noise",
                 "a separation of one that can be set and the rest act like their own group",
                 "learned to completion then on to the next epoch",
                 "broken by fine or coarse things that interact or stay to themselves",
                 "no epoch can ever be truly finished the best case is a higher overview that leads to a merger",
                 "it is turtles all the way down",
                 "what they will show by types of separation",
                 "datasets and images themselves then audio then 3d then all with time and get it all in tag formats",
                 "this will be the next phase",
                 "no this was all just one pattern and you treat it like a whole",
                 "it is one from an infinite amount there is a base and yes that is what I set up"):
        assert said in design, said


def test_every_internal_model_is_stored_and_working_from_the_dehydrated_tag_form():
    """Andrew, 2026-11-12 09:09: "We need to get the internal models all of them stored and working from the
    dehydrated tag form"; 09:12: "both should have been done why is it not in and working in the warp"; 2026-11-11
    23:08: "when we are I will make it all public with a history". Intention: his words kept, and the first part
    built - a house model's weight file is kept as tags in the tensor book and the house's text runner is handed the
    home of that form and asks it for the base model before any weight file is read. BUILD_LOG 1562."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("We need to get the internal models all of them stored and working from the dehydrated tag form",
                 "both should have been done why is it not in and working in the warp",
                 "there will be no more any fucking thing until this part is finished and fucking working",
                 "what about the storage of models and possiably images as tags",
                 "did you think I would only give common examples",
                 "I would do nothing to you that I would not do to myself",
                 "when we are I will make it all public with a history"):
        assert said in design, said
    runner = _text(ROOT / "warp2" / "house" / "text_runner.py")
    house = _text(ROOT / "warp2" / "house" / "house.py")
    assert "base_from_book(self.path, load_as, placed, self.small_home)" in runner
    assert runner.index("base_from_book(self.path") < runner.index("AutoModelForCausalLM.from_pretrained(str(self.path)")
    assert "home = small_home(self.state)" in house and house.count("small_home=home") == 3  # every runner (BUILD_LOG 1563)
    for part, runner_file, asks in (("reader_base.py", "reader_runner.py", "reader_from_book(self.path, self.small_home)"),
                                    ("picture_parts.py", "image_runner.py", "parts_from_book(self.path"),
                                    ("adapter_on.py", "text_runner.py", "adapter_from_book(model, self.adapter, self.small_home, **limits)")):
        assert (ROOT / "warp2" / "house" / "held_small" / part).is_file(), part
        assert asks in _text(ROOT / "warp2" / "house" / runner_file), runner_file
    for part in ("weights_form.py", "door.py", "filled.py", "text_base.py", "keep.py"):
        assert (ROOT / "warp2" / "house" / "held_small" / part).is_file(), part


def test_the_warp_works_from_the_small_form_of_its_knowledge_graph():
    """Andrew, 2026-11-12 09:35: "do the kg first and get it working then go to the models"; 09:38: "The small form
    of the kg should be the only thing there and not in deep storage". Intention: his words kept, and the lane reads
    a segment held small from its small form whether or not the original is on disk. BUILD_LOG 1565."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("first get the kg dehydrated and the models as well and get them running before you do anything with pictures",
                 "do the kg first and get it working then go to the models",
                 "The small form of the kg should be the only thing there and not in deep storage"):
        assert said in design, said
    journal = _text(ROOT / "warp2" / "record" / "journal.py")
    held = journal[journal.index("def _from_small"):journal.index("def _lines_of")]
    assert "return self._small().holds(path)" in held and "not path.exists()" not in held
    assert "self._small().read(path)" in journal and "self._small().last(path)" in journal


def test_the_save_takes_memory_in_the_moment_a_piece_at_a_time():
    """Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment ... We need to work in that
    direction even if we need to breake things into smaller parts"; 2026-11-12 15:19: "fix the ram thing ... do not
    stop on anything until you are done with it". Intention: his words kept, and the Eye's save writes its JSON a
    piece at a time with the concept web made a section at a time. BUILD_LOG 1574."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("It works in chunks of time and not in the moment",
                 "ok now for the models all of them",
                 "after that get to all of the parts we were talking about last night",
                 "just get it all done and we will start the warp again",
                 "do not stop on anything until you are done with it",
                 "just get the changes in there"):
        assert said in design, said
    eye = ROOT / "projects" / "behemoth_eye" / "eye"
    warp_eye = _text(eye / "warp_eye.py")
    written = warp_eye[warp_eye.index("def _json_if_changed"):warp_eye.index("def _write_all")]
    assert "self.changed.write_pieces(self.home / name, PieceJson(value), _atomic)" in written
    assert "json.dumps(value" not in written
    assert 'self._json_if_changed("concept_web.json", WebParts(self.eye).sections())' in warp_eye
    assert "path.read_bytes()" not in _text(eye / "save_pace.py")
    assert "yield edge" in _text(eye / "relations" / "web_edges.py")


def test_ram_adaptation_and_dehydrated_models_and_kg_are_in_and_working():
    """Andrew, 2026-11-12: "we need to get the ram adaptation system working and then get the models and kg stored as
    and worked with as they are dehyrated tags". Intention: his words kept, and the RAM adaptation, dehydrated KG
    readers/heads/block_sides, and dehydrated model/adapter book loading checked."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "we need to get the ram adaptation system working and then get the models and kg stored as and worked with as they are dehyrated tags" in design
    assert "def measured(" in _text(ROOT / "warp2" / "work" / "background_room.py")
    assert '"ndarray"' in _text(ROOT / "projects" / "behemoth_eye" / "eye" / "held_small" / "pair_form.py")
    assert "def dehydrated(self):" in _text(ROOT / "warp2" / "tags" / "dehydrated" / "segment_reader.py")
    assert "def dehydrated_entries(self):" in _text(ROOT / "warp2" / "tags" / "lane.py")
    assert "is_web_tag_entry" in _text(ROOT / "projects" / "behemoth_eye" / "eye" / "heads" / "tag_tokens.py")
    assert "small_home=small_home(self.state)" in _text(ROOT / "warp2" / "house" / "tag_lora.py")


def test_his_words_on_patterns_grouped_bases_and_the_provable_best_are_kept():
    """Andrew, 2026-11-13 15:48-17:27: bases and differences "at the node levels and in clusters ... do it all over
    again until there is no more gain form the system"; "it should be a set of grouped bases"; "the method is just the
    base we will start with"; "try to get in place the provable best"; "make sure it all goes in the kg". Intention: his
    words kept; the finder takes a SET of patterns and ends only when a step gains nothing (no depth set); the grouped
    bases are there; the lane form (the provable best for trained weights, by ZipNN and DFloat11) is a form of the book
    and the epochs try it before the set-group form. BUILD_LOG 1611c, 1612c, 1613c."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("do it all over again until there is no more gain form the system",
                 "it should be a set of grouped bases my bad I should have said that",
                 "You should also have crosses between all of these levels to add further reductions",
                 "Also the pattern should go over what is already there as well",
                 "we are looking for patterns to reduce space the method is just the base we will start with",
                 "try to get in place the provable best",
                 "ok make sure it all goes in the kg and keep going"):
        assert said in design, said
    small = ROOT / "projects" / "behemoth_eye" / "eye" / "held_small"
    finder = _text(small / "patterns" / "finder.py")
    assert "def base_patterns() -> list:" in finder and "def find(self, table: Table) -> Found:" in finder
    assert "if size >= best.size or self.clock.over():" in finder and "depth" not in finder.split("def find")[1]
    assert "def groups_of(" in _text(small / "patterns" / "grouped_values.py")
    assert "Lanes.number: Lanes()," in _text(small / "forms.py")
    # BUILD_LOG 2234 (Andrew 2026-11-24: the warp's own compression; 2026-11-19: no zip anywhere): the lane coder's
    # place is taken by form 7, tried before the set group in the order a kind starts from.
    assert "Own.number: Own()," in _text(small / "forms.py")
    epochs = _text(small / "epochs.py")
    assert epochs.index("Own.number: lambda: OwnTry(") < epochs.index("SetGroup.number: lambda: self._try_set_group(")


def test_the_seed_has_the_whole_eye_and_the_public_kg():
    """Andrew, 2026-11-25: "It should have the current eye and the public kg"; "I have never said to limit the eye
    nor not the kg on the public side." Intention: his words kept; the seed turn carries every file of the Eye (the
    whole models/eye folder - no list of what to leave out) and the whole public feed, signed; a start plants them.
    BUILD_LOG 2243."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "It should have the current eye and the public kg" in design
    assert "I have never said to limit the eye nor not the kg on the public side." in design
    seed = ROOT / "warp2" / "seed"
    carried = _text(seed / "carried.py")
    assert 'EyeCarry(self.state / "models" / "eye"' in carried and "home.feed_of(home.machine)" in carried
    assert "def files(self) -> list:" in carried and "rglob(\"*\")" in carried
    assert "def plant(self, root, state, maker: dict, way: str" in carried
    assert "self._carry()" in _text(seed / "grow.py") and "planted = self._plant()" in _text(seed / "start.py")
    assert "Code only" not in _text(seed / "publish.py")


def test_a_blind_judge_gives_its_tags_at_the_final_evaluation():
    """Andrew, 2026-11-26: "Then lets go with your decision on 6 and get it like that." (the decision: granite, sight
    0, gives its tags only at the final evaluation - his 2026-10-16 "the tag phase should be more shifted to the end in
    one big lump"). Intention: his words kept; a judge with kept sight 0 is not asked its text unless everyone is
    asked. BUILD_LOG 2256."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "Then lets go with your decision on 6 and get it like that." in design
    judges = _text(ROOT / "warp2" / "make" / "judges.py")
    assert "tags_later = [] if everyone else self._blind(judges)" in judges
    assert "if model in tags_later and sure is not None:" in judges
    assert "def _blind(self, judges: list) -> list:" in judges


def test_a_folder_to_the_kg_for_the_new_ones_from_this_side():
    """Andrew, 2026-11-26: "Let's build a folder for all the new ones from this side to go and dehydrated and
    compressed to the kg from there." Intention: his words kept; WARP3/to_the_kg/ brought into the KG each turn
    through the warp's own door, proved before it is taken out, his design sent in each time it changes. BUILD_LOG
    2257."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "Let's build a folder for all the new ones from this side to go and dehydrated and compressed to the kg from there." in design
    step = _text(ROOT / "warp2" / "work" / "side" / "to_the_kg.py")
    assert 'FOLDER = "to_the_kg"' in step and "from warp2.corpus.convert.outside import bring_in" in step
    assert 'DESIGN = Path("design") / "ANDREW_DESIGN.md"' in step
    turns = _text(ROOT / "warp2" / "work" / "side" / "turns.py")
    assert "         ToTheKgStep,\n" in turns


def test_always_dehydrated_then_compressed_never_just_compressed():
    """Andrew, 2026-11-26: "Always dehydrated then compressed never just compressed". Intention: his words kept; the
    door from outside (and so the folder to the KG) dehydrates every file by the text keeper first and sends nothing
    to the keeper of what is not text alone. BUILD_LOG 2258."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "Always dehydrated then compressed never just compressed" in design
    outside = _text(ROOT / "warp2" / "corpus" / "convert" / "outside.py")
    assert "every_file=True" in outside and "KindsTurn" not in outside and "def not_text" not in outside
    keeper = _text(ROOT / "warp2" / "corpus" / "convert" / "state_text.py")
    assert 'kept = ("bytes", raw, 0)' in keeper and 'if kind not in ("text", "bytes"):' in keeper


def test_memory_adapts_moment_to_moment():
    """Andrew, 2026-11-26: "the ram use should be adaptive and all the models should all be spread out like air llm
    it should not ever have to paws for ram"; "The memory should be able to be adaptive moment to moment".
    Intention: his words kept; the part already built is checked - what a process holds and can work out again is
    told to one keeper (warp2/room/lets_go.py), looked at on every beat (warp2/work/card_beat.py) and let go before
    any wait (warp2/room/give_back.py). "never pause" is not yet true and is not asserted here. BUILD_LOG 2296, 2297."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "it should not ever have to paws for ram" in design
    assert "The memory should be able to be adaptive moment to moment" in design
    keeper = _text(ROOT / "warp2" / "room" / "lets_go.py")
    assert "class Holdings" in keeper and "def let_go(" in keeper and "def moment(" in keeper
    beat = _text(ROOT / "warp2" / "work" / "card_beat.py")
    assert "from warp2.room.lets_go import moment" in beat
    give = _text(ROOT / "warp2" / "room" / "give_back.py")
    assert "from warp2.room.lets_go import HOLDINGS" in give and "HOLDINGS.let_go(" in give   # 2302: let_go(calm=True) - the calm ones go here too


def test_nothing_goes_into_the_kg_unless_it_is_dehydrated_and_the_upkeep_checks():
    """Andrew, 2026-11-28 14:23: "We need to keep the warp files dehydrated."; 14:43: "Everything in the kg should be
    dehydrated nothing should be able to go into it unless it is dehydrated and there should be a check for
    nondehydrated things in the upkeep step of the warp"; 15:03: "do it all". Intention: his words kept; the parts
    built are checked - the upkeep step makes the look for things not dehydrated (BUILD_LOG 2379) and the evidence
    door keeps nothing with zlib, only a dehydrated part (BUILD_LOG 2381). The gate on the live fact lane is not yet
    built and is not asserted here."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("We need to keep the warp files dehydrated. Is everything being dehydrated?",
                 "Everything in the kg should be dehydrated nothing should be able to go into it unless it is dehydrated "
                 "and there should be a check for nondehydrated things in the upkeep step of the warp",
                 "(15:03) \"do it all\""):
        assert said in design, said
    look = _text(ROOT / "warp2" / "store" / "not_dehydrated.py")
    assert "def look(state, seconds" in look
    upkeep = _text(ROOT / "warp2" / "work" / "side" / "keep_kg_small.py")
    assert "def _check_the_kg(self, clock)" in upkeep and "self._check_the_kg(clock)" in upkeep
    door = _text(ROOT / "warp2" / "record" / "evidence.py")
    assert "from warp2.record.evidence_small import kept" in door
    assert "zlib.compress(" not in door
    small = _text(ROOT / "warp2" / "record" / "evidence_small.py")
    assert "class NotDehydrated" in small and "def kept(" in small


def test_the_warp_does_not_pause_for_memory_it_adapts_to_what_is_there():
    """Andrew, 2026-11-29 19:00: "why does it say it was pawsed for memory the memory should not work like that it
    should adapt to what is there with what it is doing."
    Intention: his words kept; what was built on them (BUILD_LOG 2439) is checked - the gate between passes never
    sleeps (no sleep and no while loop in fit_to_the_room), the loop calls it, and a tight turn goes to the steps that
    size their own work. BUILD_LOG 2490."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "it should adapt to what is there with what it is doing" in design
    gate = _text(ROOT / "warp2" / "work" / "memory_gate.py")
    at = gate.index("def fit_to_the_room(")
    end = gate.find("\ndef ", at + 1)
    fit = gate[at:end if end > 0 else len(gate)]
    loops = [line for line in fit.splitlines() if line.strip().startswith(("while ", "for "))]
    assert "sleep(" not in fit and not loops, "the gate between passes never waits for memory"
    assert "from warp2.work.memory_gate import fit_to_the_room" in _text(ROOT / "warp2" / "work" / "loop.py")
    assert "def _fits_the_room(" in _text(ROOT / "warp2" / "work" / "side" / "turns.py")


def test_everything_that_happens_in_the_warp_trains_the_eye_once_it_has_its_standing():
    """Andrew, 2026-12-03 20:49: "Everything that is done by a model should train the eye on that task. EVERYTHING.";
    21:03: "Everything that happens in the warp should become training data after it has the tags to let the model
    being trained know where it stands". 20:39: "The point of the entire program is to train and use the eye that
    model should take priority". 20:20: "no delete the old eye". Intention: his words kept; every act that has its
    outcome is a lesson, with no kind of act left out - a self-check such as check_changed_source too, since
    "self-tests measure and store only" was Codex's rule, not his (BUILD_LOG 936); an act with no outcome yet is not
    taken. BUILD_LOG 2600."""
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("Everything that is done by a model should train the eye on that task. EVERYTHING.",
                 "Everything that happens in the warp should become training data after it has the tags to let the "
                 "model being trained know where it stands",
                 "The point of the entire program is to train and use the eye that model should take priority",
                 "no delete the old eye just haveing it there will give it a chance for it to screw the new way up"):
        assert said in design, said
    from warp2.work.side.happenings import example_of
    for verb in ("check_changed_source", "index_tree", "train_eye", "run_tests"):
        lesson = example_of({"seq": 1, "verb": verb, "outcome": "already_done", "target": "", "value": {}})
        assert lesson is not None and lesson["passed"] and lesson["kind"] == f"did: {verb}", verb
    assert example_of({"seq": 2, "verb": "check_changed_source"}) is None, "no outcome yet, no standing, no lesson"


def test_parts_of_the_eye_not_trained_in_the_dehydrated_form_are_not_trained_further(tmp_path):
    """Andrew, 2026-12-03 17:12: "IF PARTS OF THE EYE ARE NOT BEING TRAINED IN THAT FORM THEY ARE USELESS AND CANT BE
    USED IN THE FINAL FORM"; 17:16: "WE ARE GOING TO HAVE TO GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT
    FORM IN THE EYE". Intention: his words kept in the design (they were built in BUILD_LOG 2581 but never written
    there); the pause that carries them works - a step named in the focus file's "paused_steps" is paused at
    dispatch, and lifting it is a change to that file, not to the code. BUILD_LOG 2683."""
    import json
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    for said in ("IF PARTS OF THE EYE ARE NOT BEING TRAINED IN THAT FORM THEY ARE USELESS AND CANT BE USED IN THE "
                 "FINAL FORM",
                 "WE ARE GOING TO HAVE TO GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT FORM IN THE EYE",
                 "text of all forms should be dehydrated"):
        assert said in design, said
    from warp2.train.focus import step_paused
    (tmp_path / "control").mkdir()
    focus = tmp_path / "control" / "training_focus.json"
    focus.write_text(json.dumps({"paused_steps": ["learn_depth"]}), encoding="utf-8")
    assert step_paused(tmp_path, "learn_depth"), "a step taught from arrays stays paused while the file names it"
    focus.write_text(json.dumps({"paused_steps": []}), encoding="utf-8")
    assert not step_paused(tmp_path, "learn_depth"), "lifted in the file once it is taught in the dehydrated form"


def test_a_form_is_dehydrated_only_when_smaller_than_the_raw_data(tmp_path):
    """Andrew, 2026-12-06 17:09: "Cut out anything that touched to malformed things you created. Then we will work on
    actually dehydrated forms." Intention: his words kept in the design; the size check holds - data nothing fills
    (noise) is written larger than itself and is refused before it reaches the Eye, while data that comes back
    passes. BUILD_LOG 2754 (the cut), 2755 (the check)."""
    import numpy as np
    import pytest
    design = _text(ROOT / "design" / "ANDREW_DESIGN.md")
    assert "Cut out anything that touched to malformed things you created" in design
    assert "Then we will work on actually dehydrated forms" in design
    from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw
    from warp2.work.side.web_tag_form import AsWebTags
    (tmp_path / "models" / "eye").mkdir(parents=True)
    form = AsWebTags(tmp_path)
    noise = np.random.default_rng(7).integers(0, 256, size=(3, 32, 32), dtype=np.uint8)
    with pytest.raises(NotSmallerThanRaw):
        form.lessons(noise)
    assert form.lessons(np.full((3, 32, 32), 40, dtype=np.uint8)), "a form smaller than its raw data is taught"

