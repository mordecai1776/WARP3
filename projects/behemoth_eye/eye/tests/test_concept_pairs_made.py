# WARP3/projects/behemoth_eye/eye/tests/test_concept_pairs_made.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_concept_pairs_made.py
#  Used by   : pytest.
#  Uses      : eye/warp_pictures.py (train_example).
#  Description:
#    A concept pair is made only for a concept that is taught: a picture's
#    plain tags and its weak concept scores (0.25 or under) make none.
#  User intention (Andrew, 2026-10-04): "We should try to get all of them
#    fixed" — about 350 full pairs had been made, most never taught.
# ============================================================================
from __future__ import annotations

import numpy as np


def test_only_taught_concepts_get_a_pair(tmp_path):
    from PIL import Image
    from behemoth_eye.eye.warp_pictures import EyePictures
    pictures = EyePictures(tmp_path, longest=8)
    img = np.zeros((8, 8, 3), np.uint8)
    img[..., 0] = 200
    path = str(tmp_path / "cat.png")
    Image.fromarray(img).save(path)
    pictures.train_example({"image_path": path, "tag": {"name": "cat"}, "score": 1,
                            "tags": ["just a word"], "concept_scores": {"faint": 0.1, "strong": 0.9}}, paint=False)
    made = pictures.eye.concepts.pairs
    assert "cat" in made and "strong" in made
    assert "faint" not in made and "just a word" not in made


def test_taxonomy_registers_names_without_building_every_network(tmp_path):
    from behemoth_eye.eye import Eye
    from behemoth_eye.eye.taxonomy import ConceptTaxonomy

    eye = Eye(device="cpu")
    registered = ConceptTaxonomy(state_dir=tmp_path).register_taxonomy(eye, "cat")
    names = {name for group in registered.values() for name in group}
    assert len(names) > 20
    assert all(eye.concepts.pairs[name].peek_pair() is None for name in names)
    chosen = sorted(names)[0]
    assert eye.concepts.pairs[chosen].pair is not None
    assert sum(pair.peek_pair() is not None for pair in eye.concepts.pairs.values()) == 1


def test_unused_network_stays_unbuilt_across_save_and_restore(tmp_path):
    from behemoth_eye.eye import Eye

    eye = Eye(slots=4, device="cpu")
    eye.define("unused", "not needed yet", "test")
    eye.save(tmp_path / "eye.pt")
    from behemoth_eye.eye.keeping import pair_file
    assert not (tmp_path / "pairs" / pair_file("unused")).exists()
    back = Eye.load(tmp_path / "eye.pt", device="cpu")
    assert back.concepts.pairs["unused"].peek_pair() is None
    assert back.concepts.pairs["unused"].pair is not None


def test_readings_use_activation_to_choose_which_pairs_fire():
    from behemoth_eye.eye import Eye

    eye = Eye(slots=4, device="cpu")
    eye.define("cat", "an animal", "test")
    eye.define("dog", "an animal", "test")
    from behemoth_eye.eye.activation import REST
    eye.concept_activation.shares = lambda *args, **kwargs: {REST: 0.0, "cat": 1.0, "dog": 0.0}
    from behemoth_eye.eye.heads import Metadata
    taken = eye.heads.take("picture", np.zeros((3, 8, 8), np.uint8), Metadata("picture"))
    strengths, active = eye.readings(taken)
    assert active == {"cat"}
    assert set(strengths) == {"cat"}
    assert eye.concepts.pairs["cat"].peek_pair() is not None
    assert eye.concepts.pairs["dog"].peek_pair() is None


def test_whole_eye_keeps_every_concept_of_a_broad_activation():
    """Intention (Andrew, 2026-11-05): "There should never be a hard cap anywhere
    ever it goes against the design principles." A broad activation of twelve
    concepts reads and pairs all twelve; the old test held it to eight."""
    from behemoth_eye.eye import Eye
    from behemoth_eye.eye.activation import REST
    from behemoth_eye.eye.heads import Metadata

    eye = Eye(slots=4, device="cpu")
    names = [f"concept {i}" for i in range(12)]
    for name in names:
        eye.define(name, "test concept", "test")
    # Intention (BUILD_LOG 2253): each pair's own node says yes (no share split among them).
    eye.concept_activation.shares = lambda *args, **kwargs: {name: 1.0 for name in names}
    taken = eye.heads.take("picture", np.zeros((3, 8, 8), np.uint8), Metadata("picture"))
    strengths, active = eye.readings(taken)
    assert set(active) == set(names)
    assert len(strengths) == len(names)
    assert sum(pair.peek_pair() is not None for pair in eye.concepts.pairs.values()) == len(names)


def test_the_same_example_is_kept_once_with_its_newer_weight(tmp_path):
    """Intention (2026-10-04, review): a part's kept list grew by every picture every round."""
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye.__new__(WarpEye)
    warp.pending = {}
    picture = np.ones((3, 4, 4))
    warp.keep("pictures", picture, "picture", "cat", 1.0)
    warp.keep("pictures", picture.copy(), "picture", "cat", 2.5)
    warp.keep("pictures", picture, "picture", "not cat", 1.0)
    warp.keep("pictures", picture * 0.5, "picture", "cat", 1.0)
    items = warp.pending["pictures"]
    assert len(items) == 3 and items[0][3] == 2.5
    warp.pending["pictures"] = items[1:]  # a training turn trims the list
    warp.keep("pictures", picture, "picture", "cat", 1.0)
    assert len(warp.pending["pictures"]) == 3
