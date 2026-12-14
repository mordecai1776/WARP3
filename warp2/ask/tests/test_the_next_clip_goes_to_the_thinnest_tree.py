# WARP3/warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/ask/need_turns.py (NeedTurns); warp2/ask/media_clips.py (ClipList.next_by_need, SoundClips);
#              warp2/work/side/tree_need.py (TreeNeed); warp2/work/side/media_lessons.py (MediaLessons.body);
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook), eye/turn_clock.py (turn); numpy.
#  Description:
#    Inside a lesson step the next clip was simply the next in the list,
#    whatever the Eye's trees looked like. BUILD_LOG 2935: the labels take
#    turns in the measure of how thin each label's concept's tree is. Here:
#    turns by need (level needs go round; twice the need, twice the turns;
#    nobody left out; the same needs give the same turns; kept credits carry
#    on); a list of clips gives the next clip of the label whose turn it is,
#    each label going round its own clips, kept across a restart, the plain
#    round's place untouched; a label's need is whole when nothing feeds its
#    concept and smaller with each thing that does; and a real lesson turn
#    chooses that way and says on its receipt what fed each label's concept.
#  User intention (Andrew, 2026-12-13 13:51): "they should form trees that
#    funnel into bigger concepts". (17:33, to the list of what was not done -
#    "the lesson chooser by thinness"): "then continue". (21:54): "Then
#    continue".
# ============================================================================
from __future__ import annotations

import io
import wave
from collections import Counter
from types import SimpleNamespace

import numpy as np

from warp2.ask.media_clips import ClipList, SoundClips
from warp2.ask.need_turns import NeedTurns
from warp2.work.side.tree_need import TreeNeed


def test_turns_go_in_the_measure_of_need():
    """Intention: level needs go round by name; twice the need gets twice the turns; nobody is left out; no need at
    all goes round; a name that is gone keeps no credit; the same needs from the same credits give the same turns."""
    level = NeedTurns()
    assert [level.take({"b": 1.0, "a": 1.0, "c": 1.0}) for _ in range(6)] == ["a", "b", "c", "a", "b", "c"]
    turns = NeedTurns()
    needs = {"thin": 1.0, "fed": 0.5, "well fed": 0.25, "full": 0.25}
    taken = Counter(turns.take(needs) for _ in range(80))  # fault: ok enough turns for the shares to show whole
    assert taken == {"thin": 40, "fed": 20, "well fed": 10, "full": 10}
    assert [NeedTurns().take({"x": 0.0, "y": 0.0}) for _ in range(1)] == ["x"]
    none = NeedTurns()
    assert [none.take({"x": 0.0, "y": 0.0}) for _ in range(4)] == ["x", "y", "x", "y"]
    gone = NeedTurns({"old": 5.0, "a": 0.0})
    assert gone.take({"a": 1.0, "b": 1.0}) == "a" and "old" not in gone.credit
    first, again = NeedTurns({"a": 0.2, "b": 0.7}), NeedTurns({"a": 0.2, "b": 0.7})
    assert [first.take(needs | {"a": 1.0, "b": 1.0}) for _ in range(9)] == [
        again.take(needs | {"a": 1.0, "b": 1.0}) for _ in range(9)]


class _Clips(ClipList):
    """Intention: a made-up source - three labels, three clips each, fetched as their own address."""

    def make_list(self, split: str) -> list:
        """Intention: the taught clips, label by label; none held apart."""
        if split != "taught":
            return []
        return [(f"web/{label}/{k}", f"{label}-{k}.bin", label) for label in ("ant", "bee", "cat") for k in range(3)]


def _made_up(home) -> _Clips:
    """Intention: the made-up source kept in `home`, its fetch a stand-in."""
    return _Clips(home, get=lambda url: {}, fetch=lambda url: url.encode("utf-8"))


def test_a_list_gives_the_next_clip_of_the_label_whose_turn_it_is(tmp_path):
    """Intention: the label with the thin tree is taught in its measure; each label goes round its own clips; the
    credits and places are kept, so a restart goes on; the plain round's place is not moved."""
    def need(label):
        """Intention: nothing feeds "bee"; three things feed the other two."""
        return 1.0 if label == "bee" else 0.25
    clips = _made_up(tmp_path / "clips")
    taken = [clips.next_by_need(need) for _ in range(6)]
    assert all(path.is_file() and path.read_bytes() == f"web/{label}/{name[-5]}".encode() for path, label, name in taken)
    more = [_made_up(tmp_path / "clips").next_by_need(need) for _ in range(6)]
    labels = [label for _p, label, _n in taken + more]
    assert Counter(labels) == {"bee": 8, "ant": 2, "cat": 2}
    assert [name for _p, label, name in taken + more if label == "bee"] == [f"bee-{k % 3}.bin" for k in range(8)]
    assert (tmp_path / "clips" / "by_need.json").is_file() and not (tmp_path / "clips" / "place.json").exists()
    assert clips.next()[2] == "ant-0.bin", "the plain round still starts where it was"
    assert [label for _p, label, _n in [_made_up(tmp_path / "level").next_by_need(lambda label: 1.0)
                                        for _ in range(1)]] == ["ant"]


def test_a_labels_need_is_how_thin_its_concepts_tree_is():
    """Intention: whole when nothing feeds the label's concept, smaller with each thing that does; the concept is
    "<part>: <label>" by the Eye's own name for it; with no Eye to ask every label needs the same."""
    asked = []
    counts = {"sounds: dog": 0, "sounds: rain": 1, "sounds: siren (now horn)": 3}

    def count(name):
        """Intention: the Eye's own count of what feeds a concept."""
        asked.append(name)
        return counts.get(name, 0)
    eye = SimpleNamespace(concept_dependencies=SimpleNamespace(count=count),
                          named=lambda name: name + " (now horn)" if name.endswith("siren") else name)
    need = TreeNeed(SimpleNamespace(warp=SimpleNamespace(eye=eye)), "sounds")
    assert [need(label) for label in ("dog", "rain", "siren")] == [1.0, 0.5, 0.25]
    assert need.feeders("siren") == 3 and "sounds: siren (now horn)" in asked
    blind = TreeNeed(SimpleNamespace(), "sounds")
    assert blind("dog") == blind("rain") == 1.0 and blind.feeders("dog") is None


CSV = ("filename,fold,target,category,esc10,src_file,take\n"
       "1-a.wav,1,0,dog,True,a,A\n1-b.wav,1,1,rain,True,b,A\n2-c.wav,2,0,dog,True,c,A\n"
       "5-d.wav,5,0,dog,True,d,A\n5-e.wav,5,1,rain,True,e,A\n")


def _wav(pitch: float) -> bytes:
    """Intention: a short mono WAV - a tone, so the two labels sound different."""
    rate = 8000  # fault: ok a stand-in sound: samples a second
    t = np.arange(rate // 4) / rate
    samples = (np.sin(2 * np.pi * pitch * t) * 12000).astype(np.int16)  # fault: ok a stand-in tone's loudness
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(rate)
        sound.writeframes(samples.tobytes())
    return out.getvalue()


def test_a_real_lesson_turn_chooses_by_need_and_says_what_fed_each_label(tmp_path):
    """Intention: a turn of sound lessons on a real small Eye - the clips come by need (the kept turns are there,
    the plain round's place is not), and each clip's line says what fed its label's concept then and after."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    state = tmp_path / "state"
    low, high = 200.0, 1800.0  # fault: ok two stand-in tones, a low one and a high one
    clips = SoundClips(state, fetch=lambda url: _wav(low if url.endswith(("a.wav", "c.wav", "d.wav")) else high),
                       text=lambda url: CSV)
    book = EyeBook(state, device="cpu")
    part = "sounds: esc50"
    with turn(30.0):  # fault: ok a short stand-in turn, enough for one clip
        said = MediaLessons(state, clips, part, "sound samples", "progress.json", as_web_tags=True).body(book)
    assert said["taught"] >= 1 and said["clips"][0]["label"] == "dog", "level needs: the first label by name"
    line = said["looked"][0]
    assert line["fed_by"] == 0 and isinstance(line["fed_by_after"], int) and line["fed_by_after"] >= 0
    assert (clips.home / "by_need.json").is_file() and not (clips.home / "place.json").exists()
    need = TreeNeed(book, part)
    assert need.feeders("dog") == book.warp.eye.concept_dependencies.count(book.warp.eye.named(f"{part}: dog"))
