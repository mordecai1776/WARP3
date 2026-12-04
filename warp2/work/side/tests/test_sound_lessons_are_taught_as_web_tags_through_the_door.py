# WARP3/warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py
#  Used by   : pytest (on the PC - it runs the Eye); CHECK_FIXES.bat.
#  Uses      : warp2/work/side/media_lessons.py (MediaLessons, lessons_of), warp2/work/side/web_tag_form.py,
#              warp2/ask/media_clips.py (SoundClips), projects/behemoth_eye/eye/warp_eye.py (EyeBook),
#              projects/behemoth_eye/eye/made_of/kept_book.py; numpy.
#  Description:
#    A turn of sound lessons taught as web tags: the Eye's door sees only tags (its own count says so - web
#    pieces, and not one sound array), the new part is made and the old array part is not, a held clip is read
#    and answered, and the web-tag book is kept beside the Eye. And the warp's sound step is that way now.
#    BUILT UP FROM SMALLER THINGS (BUILD_LOG 2590): before a clip's class is taught, its web tags are taught as
#    concepts and linked under the class in the Eye's part-link book.
#  User intention (Andrew, 2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED
#    FORMS TO INCLUDE WEB TAGS". (17:12): parts not trained in that form "ARE USELESS".
# ============================================================================
from __future__ import annotations

import io
import wave

import numpy as np

from warp2.ask.media_clips import SoundClips

CSV = ("filename,fold,target,category,esc10,src_file,take\n"
       "1-a.wav,1,0,dog,True,a,A\n1-b.wav,1,1,rain,True,b,A\n2-c.wav,2,0,dog,True,c,A\n"
       "5-d.wav,5,0,dog,True,d,A\n5-e.wav,5,1,rain,True,e,A\n")


def _wav(pitch: float) -> bytes:
    """Intention: a short mono WAV - a tone, so the two labels sound different."""
    rate = 8000
    t = np.arange(rate // 4) / rate
    samples = (np.sin(2 * np.pi * pitch * t) * 12000).astype(np.int16)
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(rate)
        sound.writeframes(samples.tobytes())
    return out.getvalue()


def _two_tones(first: float, second: float) -> bytes:
    """Intention: a clip of two different tones one after the other - so its windows hold different pieces and
    there are smaller things to tell apart."""
    rate = 8000
    t = np.arange(rate // 4) / rate
    samples = np.concatenate([np.sin(2 * np.pi * first * t), np.sin(2 * np.pi * second * t)])
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(rate)
        sound.writeframes((samples * 12000).astype(np.int16).tobytes())
    return out.getvalue()


def _clips_of_two_tones(state):
    """Intention: the same stand-in list, each clip two tones (dog low then lower, rain high then higher)."""
    return SoundClips(state, fetch=lambda url: (_two_tones(200.0, 90.0) if url.endswith(("a.wav", "c.wav", "d.wav"))
                                                else _two_tones(1800.0, 2600.0)), text=lambda url: CSV)


def test_a_class_is_broken_into_its_web_tags_taught_first_and_linked_under_it(tmp_path):
    """Intention (Andrew, 2026-12-03 19:23: "break concepts down into smaller ones and train up to said concept"):
    before a clip's class is taught its web tags are taught as concepts of the Eye and linked under the class in
    the part-link book - and the Eye is still given nothing but tags."""
    from projects.behemoth_eye.eye import door_count
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    state = tmp_path / "state"
    book = EyeBook(state, device="cpu")
    part = "sounds: esc50 as web tags"
    with turn(90.0):
        said = MediaLessons(state, _clips_of_two_tones(state), part, "sound samples", "progress_web_tags.json",
                            as_web_tags=True).body(book)
    built = [one for one in said["built_up"] if one.get("smaller")]
    assert built and said["web_tags"]["smaller_taught"] >= 1, said["built_up"]
    eye = book.warp.eye
    label = said["clips"][0]["label"]
    parts = eye.prerequisites.of(f"{part}: {label}")
    assert parts and all(name.startswith("web tag: <wt:") and name in eye.concepts.pairs for name in parts), parts
    assert built[0]["linked_under_the_class"] >= 1 and built[0]["smallest"] <= built[0]["largest"]
    assert (state / "models" / "eye" / "prerequisites.json").is_file()
    kept, fresh = door_count.read(state / "models" / "eye"), book.warp.door.fresh
    assert kept["dehydrated"].get(WEB, 0) + fresh["dehydrated"].get(WEB, 0) > 0
    assert not kept["not_dehydrated"] and not fresh["not_dehydrated"]


def _clips(state):
    """Intention: ESC-50 as a stand-in: its CSV, and a tone for each clip (dog low, rain high)."""
    return SoundClips(state, fetch=lambda url: _wav(200.0 if url.endswith(("a.wav", "c.wav", "d.wav")) else 1800.0),
                      text=lambda url: CSV)


def test_a_turn_of_sound_lessons_goes_through_the_door_as_web_tags_only(tmp_path):
    """Intention: the Eye is given no sound array - every piece of the turn is a web piece, by the door's own count."""
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.made_of import kept_book
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    state = tmp_path / "state"
    book = EyeBook(state, device="cpu")
    part = "sounds: esc50 as web tags"
    with turn(60.0):
        said = MediaLessons(state, _clips(state), part, "sound samples", "progress_web_tags.json",
                            as_web_tags=True).body(book)
    assert said["taught"] >= 1 and said["form"] == "web tags through the door"
    assert said["web_tags"]["web_tags"] > 0 and said["web_tags"]["windows"] >= said["web_tags"]["clips"] >= 2
    assert said["held_read"] >= 1 and said["held_checked"]["said"] in ("dog", "rain")
    assert part in book.warp.parts and "sounds: esc50" not in book.warp.parts
    # Intention: the door's count is written beside the Eye when it is saved (the turn ends on a save); what is
    # not yet written is added, so the whole turn is in the sum.
    from projects.behemoth_eye.eye import door_count
    kept, fresh = door_count.read(state / "models" / "eye"), book.warp.door.fresh
    web = kept["dehydrated"].get(WEB, 0) + fresh["dehydrated"].get(WEB, 0)
    arrays = {**kept["not_dehydrated"], **fresh["not_dehydrated"]}
    assert web > 0 and not arrays, (web, arrays)
    assert (state / "models" / "eye" / kept_book.NAME).is_file()


def test_the_warps_sound_and_video_steps_teach_as_web_tags():
    """Intention: what the running warp's learn_sounds and learn_videos steps are made of - new parts, from web
    tags, each with its own progress so its held-apart score starts from nothing."""
    from warp2.work.side.media_lessons import lessons_of
    for kind, part in (("sound", "sounds: esc50 as web tags"), ("video", "videos: kinetics_mini as web tags")):
        made = lessons_of(kind, "state-that-is-not-read-here")
        assert made.as_web_tags and made.part == part
        assert made.progress_file.name == "progress_web_tags.json"
