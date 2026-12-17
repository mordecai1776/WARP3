# WARP3/warp2/work/side/tests/test_media_lessons_are_taught_as_change_forms.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_media_lessons_are_taught_as_change_forms.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/change_form.py (AsChanges, kind_for); warp2/work/side/media_lessons.py (MediaLessons,
#              lessons_of); warp2/ask/media_clips.py (SoundClips, with stand-in fetches);
#              projects/behemoth_eye/eye/{warp_eye.EyeBook, door_count, turn_clock, heads, made_of}; numpy.
#  Description:
#    The warp's sound, picture and video lessons give every clip as its exact change form through the door, each into
#    its own "... as changes" part. A clip's form is smaller than its raw data and the Eye's own head reads it back to
#    the very sound; a picture is laid out the way the picture form takes it; a clip whose form is not smaller is
#    counted and left out, not taught. A real turn on an Eye teaches from the change form only - the door's own
#    count says so - and the label becomes the Eye's concept.
#  User intention (Andrew, 2026-12-08 23:46): "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE". (2026-12-08):
#    "We need to set dehydration as a universal input". (2026-12-09 13:00): "continue".
# ============================================================================
from __future__ import annotations

import io
import wave

import numpy as np
import pytest

from warp2.ask.media_clips import SoundClips

CSV = ("filename,fold,target,category,esc10,src_file,take\n"
       "1-a.wav,1,0,dog,True,a,A\n1-b.wav,1,1,rain,True,b,A\n2-c.wav,2,0,dog,True,c,A\n"
       "5-d.wav,5,0,dog,True,d,A\n5-e.wav,5,1,rain,True,e,A\n")


def _tone(pitch: float) -> np.ndarray:
    """Intention: a quarter second of one tone, 16-bit, as the sound head gives it (channels x samples)."""
    t = np.arange(2000) / 8000
    return (np.sin(2 * np.pi * pitch * t) * 12000).astype(np.int16)[None]


def _wav(pitch: float) -> bytes:
    """Intention: the same tone as a mono WAV file."""
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(8000)
        sound.writeframes(_tone(pitch)[0].tobytes())
    return out.getvalue()


def test_every_kind_of_lesson_is_its_own_change_part():
    """Intention: sound, picture and video lessons each teach an "... as changes" part, kept in its own progress."""
    from warp2.work.side.media_lessons import lessons_of
    for kind, part in (("sound", "sounds: esc50 as changes"), ("picture", "pictures: curated as changes"),
                       ("video", "videos: kinetics_mini as changes")):
        made = lessons_of(kind, "state-that-is-not-read-here")
        assert made.part == part and made.as_changes and made.progress_file.name == "progress_changes.json"


def test_a_sound_is_given_as_its_form_and_the_eyes_head_puts_it_back_exactly():
    """Intention (BUILD_LOG 3037): the clip is SHOWN AS A PICTURE through the one picture door, smaller than the raw
    clip, and the very sound comes back from what the Eye's head reads of that picture. Since BUILD_LOG 3014 it is
    the LAST of two inputs: what the whole clip is like comes first (its own test is in made_of/tests)."""
    from projects.behemoth_eye.eye.heads.registry import Heads
    from projects.behemoth_eye.eye.made_of.as_a_picture import AsAPicture
    from warp2.work.side.change_form import AsChanges
    sound = _tone(220.0)
    form = AsChanges("sound samples")
    given = form.lessons(sound)
    assert given[-1][1] == "picture changes" and len(given[-1][0]) < sound.nbytes
    assert [row[1] for row in given] == ["web", "picture changes"], "what it is like, then the clip as a picture"
    changes, meta = Heads().readers["picture changes"].read(given[-1][0])
    assert changes is not None and meta is not None
    _picture, how = AsAPicture.shown(sound)
    from projects.behemoth_eye.eye.made_of import picture_changes
    assert np.array_equal(AsAPicture.back(np.asarray(picture_changes.PictureForm.read(given[-1][0])), how), sound)
    assert form.keep()["clips"] == 1 and form.keep()["form_to_raw"] < 1.0


def test_a_picture_is_laid_out_as_the_picture_form_takes_it():
    """Intention: the picture head's (channels, rows, columns) goes in as (rows, columns, channels) - the same
    bytes as the picture form made from the picture itself."""
    from projects.behemoth_eye.eye.made_of import picture_changes
    from warp2.work.side.change_form import AsChanges
    y, x = np.mgrid[0:24, 0:20]
    picture = np.stack([(x * 3 + y) % 256, (y * 5) % 256, (x + y * 2) % 256], axis=-1).astype(np.uint8)
    given = AsChanges("picture").lessons(np.moveaxis(picture, -1, 0))
    # BUILD_LOG 3014: the exact form is the last input; what the whole picture is like is handed over before it.
    assert given[-1] == (picture_changes.dehydrated(picture), "picture changes")
    assert [row[1] for row in given] == ["web", "picture changes"]


def test_a_clip_whose_form_is_not_smaller_is_counted_and_not_taught():
    """Intention: noise does not get smaller - it is left out, counted, and the turn is not stopped."""
    from warp2.work.side.change_form import AsChanges
    noise = np.random.default_rng(3).integers(-32768, 32767, size=(1, 4000), dtype=np.int16)
    form = AsChanges("sound samples")
    assert form.lessons(noise) == [] and form.keep()["refused_not_smaller"] == 1 and form.keep()["clips"] == 0


def test_a_head_with_no_change_form_is_said():
    """Intention: a head with no change form is named, never guessed at."""
    from warp2.work.side.change_form import kind_for
    with pytest.raises(ValueError, match="no change form"):
        kind_for("text")


def test_a_real_turn_teaches_from_the_change_form_only(tmp_path):
    """Intention: a turn of sound lessons on a real Eye - the door sees only "picture changes", nothing not
    dehydrated, and each label is the Eye's own concept."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye import door_count
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    state = tmp_path / "state"
    book = EyeBook(state, device="cpu")
    clips = SoundClips(state, fetch=lambda url: _wav(200.0 if url.endswith(("a.wav", "c.wav", "d.wav")) else 1800.0),
                       text=lambda url: CSV)
    part = "sounds: esc50 as changes"
    with turn(90.0):
        said = MediaLessons(state, clips, part, "sound samples", "progress_changes.json", as_changes=True).body(book)
    assert said["taught"] >= 1 and said["form"] == "change forms through the door"
    home = state / "models" / "eye"
    kept, fresh = door_count.read(home), book.warp.door.fresh
    assert kept["dehydrated"].get("picture changes", 0) + fresh["dehydrated"].get("picture changes", 0) > 0
    assert not kept["not_dehydrated"] and not fresh["not_dehydrated"]
    assert any(name.startswith(f"{part}: ") for name in book.warp.eye.concepts.pairs)
