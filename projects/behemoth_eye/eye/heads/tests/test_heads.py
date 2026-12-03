# WARP3/projects/behemoth_eye/eye/heads/tests/test_heads.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/tests/test_heads.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/heads (Shape, Metadata, Origin,
#              Heads, readers); numpy, PIL, torch.
#  Description:
#    The heads' promise, checked by running it: data of any size comes in
#    exactly as it is; every piece carries a metadata record with its origin,
#    and that record comes back exactly from its own bytes; readers give back
#    what they read.
#  User intention (Andrew, 2026-09-19):
#    "take in data of any size and not destroy the data" — "max is 3d in
#    time down to just 1d" — "handle sound" — "metadata for all of it so we
#    can add in origins for sounds".
# ============================================================================
from __future__ import annotations

import sys
import wave
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads import Heads, Metadata, Origin, Shape  # noqa: E402
from behemoth_eye.eye.heads.readers import (ArrayReader, PictureReader,  # noqa: E402
                                            SoundSamplesReader, SoundSpectrumReader)


def test_only_the_seven_shapes_exist_and_each_is_found_by_name():
    assert len(Shape.all()) == 7
    for shape in Shape.all():
        assert Shape.named(shape.name()) == shape
    with pytest.raises(ValueError):
        Shape(4, True)


def test_metadata_with_a_sound_origin_comes_back_from_its_bytes():
    meta = Metadata("sound samples", rates={"sample_rate": 16000, "start": 2.5},
                    origin=Origin(source="field/mic_1.wav", maker="a dog barking", how="captured",
                                  place="back yard", when="2026-09-19T07:00", device="phone mic",
                                  derived_from=["field/raw_take_3.wav"], extra={"distance_m": 4}),
                    extra={"note": "barking — twice"})
    back = Metadata.from_array(meta.as_array())
    assert back == meta and back.origin.maker == "a dog barking"


def test_unknown_record_keys_are_kept_not_dropped():
    meta = Metadata.from_dict({"modality": "smell", "strength": 3,
                               "origin": {"source": "nose", "wind": "east"}})
    assert meta.extra["strength"] == 3 and meta.origin.extra["wind"] == "east"


def test_picture_text_and_actions_come_in_exactly(tmp_path):
    from PIL import Image
    heads = Heads()
    pixels = np.random.default_rng(1).integers(0, 256, size=(21, 30, 4), dtype=np.uint8)
    Image.fromarray(pixels, mode="RGBA").save(tmp_path / "p.png")
    reader = heads.readers["picture"]
    data, meta = reader.read(tmp_path / "p.png")
    taken = heads.take("picture", data, meta)
    reader.write(taken.data, taken.metadata, tmp_path / "q.png")
    assert np.array_equal(np.asarray(Image.open(tmp_path / "q.png")), pixels)
    assert [name for name, _, _ in taken.sides()] == ["data", "metadata"]

    text = "Eye — 目 — 👁 test\n"
    data, meta = heads.readers["text"].read(text)
    taken = heads.take("text", data, meta)
    assert heads.readers["text"].write(taken.data, taken.metadata) == text

    actions = [{"act": "look", "at": [3, 4]}, {"act": "say", "words": "hello there, longer step"}, {}]
    data, meta = heads.readers["previous actions"].read(actions)
    taken = heads.take("previous actions", data, meta)
    assert heads.readers["previous actions"].write(taken.data, taken.metadata) == actions


def _wav(path, samples, rate):
    with wave.open(str(path), "wb") as sound:
        sound.setnchannels(samples.shape[0])
        sound.setsampwidth(2)
        sound.setframerate(rate)
        sound.writeframes(samples.T.astype(np.int16).tobytes())


def test_sound_samples_and_spectrum_come_back_exactly(tmp_path):
    samples = np.random.default_rng(2).integers(-30000, 30000, size=(2, 3001), dtype=np.int16)
    _wav(tmp_path / "s.wav", samples, 16000)
    origin = Origin(source="s.wav", maker="made-up noise", how="generated")
    data, meta = SoundSamplesReader().read(tmp_path / "s.wav", origin=origin)
    assert np.array_equal(data, samples) and meta.rates["sample_rate"] == 16000
    spectrum = SoundSpectrumReader()
    spec, spec_meta = spectrum.from_samples(data, meta)
    taken = Heads().take("sound spectrum", spec, spec_meta)
    assert taken.metadata.origin.maker == "made-up noise"
    assert np.array_equal(spectrum.to_samples(taken.data, taken.metadata), samples)


def test_new_heads_come_in_and_names_are_not_reused():
    heads = Heads()
    # Intention (2026-11-23): "video" is one of the first heads now (heads/video.py); a new head comes in by its own
    # name - a sensor field through time stands in - and a name already taken (video's) is refused.
    video = ArrayReader("sensor field", Shape(2, True))
    heads.add(video)
    frames = np.random.default_rng(3).integers(0, 256, size=(3, 10, 12, 5), dtype=np.uint8)
    data, meta = video.read(frames, origin=Origin(maker="a camera"), rates={"frame_rate": 30})
    taken = heads.take("sensor field", data, meta)
    assert np.array_equal(video.write(taken.data, taken.metadata), frames)
    with pytest.raises(ValueError):
        heads.take("sensor field", frames[0], meta)
    with pytest.raises(ValueError):
        heads.add(ArrayReader("video", Shape(3, True)))
    with pytest.raises(ValueError):
        heads.add(PictureReader())


def test_the_picture_head_holds_no_side_error_pairs():
    """Intention (BUILD_LOG 808; Andrew 2026-10-27: "This is off and does not fit the system it should all use concept
    pairs for all of these and these should act as the picture head"): build 805's side error pairs are taken out of the
    picture head until the error concepts are the Eye's own concept pairs."""
    heads = Heads()
    assert not hasattr(heads, "picture_errors") and not hasattr(heads, "true_picture")
    taken = heads.take("picture", np.zeros((3, 4, 5), dtype=np.uint8), Metadata("picture"))
    assert "read as made" not in taken.metadata.origin.extra


def test_dehydrated_web_tags_and_tag_trees_read_and_write_through_the_web_head():
    """Intention (Andrew, 2026-11-12): the KG's dehydrated web-tag entries and dehydrated tag trees work directly as
    tag tokens in the Eye's web head and round-trip without rehydrating into prose."""
    heads = Heads()
    web = heads.readers["web"]
    wt_entry = {
        "seq": 4,
        "ts": "2026-11-12T10:00:00+00:00",
        "web_tag": "<wt:7>",
        "web_tag_id": 7,
        "form_id": 1,
        "fixed": [(0, "status"), (1, "built")],
        "alterations": [(2, "part_4")],
    }
    data, meta = web.read(wt_entry)
    assert meta.extra["form"] == "dehydrated web tag"
    assert [n["name"] for n in meta.extra["nodes"]] == ["<wt:7>", "part_4"]
    assert web.write(data, meta) == wt_entry

    records = [["s", "part_4"], ["t", "thing", 0], ["s", "status"], ["t", "attribute", 2], ["t", 3, 1]]
    data_r, meta_r = web.read(records)
    assert meta_r.extra["form"] == "dehydrated tags"
    assert web.write(data_r, meta_r) == records

    lane_entry = {"tags": records, "act": ["stated", 4], "seq": 4}
    data_e, meta_e = web.read(lane_entry)
    assert meta_e.extra["form"] == "dehydrated entry"
    assert web.write(data_e, meta_e) == lane_entry
