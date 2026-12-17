# WARP3/warp2/work/side/change_form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/change_form.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons, when its lessons are taught as change forms);
#              warp2/work/side/tests/test_media_lessons_are_taught_as_change_forms.py.
#  Uses      : projects/behemoth_eye/eye/made_of/{sound_changes,video_changes,picture_changes,array_changes}.py (dehydrated - the
#              form, checked smaller); projects/behemoth_eye/eye/made_of/size_check.py (NotSmallerThanRaw);
#              projects/behemoth_eye/eye/made_of/whole_tags.py (what the whole clip is like, given with it);
#              projects/behemoth_eye/eye/heads/{sound_changes_reader,array_changes_reader,picture_changes_reader}.py
#              (the door's names for each kind); numpy.
#  Description:
#    A CLIP AS ITS CHANGE FORM, THROUGH THE DOOR. A sound, a picture or a video read by the Eye's own head is written
#    as its change form (BUILD_LOG 2758, 2826) - exact, and smaller than its raw data - and given to the Eye as that
#    form's bytes under the door's name for its kind ("sound changes", "picture changes", "video changes"). The
#    Eye's head reads the form back to the exact changes, so nothing of the clip is lost on the way in. A clip whose
#    form is not smaller is not taught: it is counted and left out, and the turn goes on with the next clip.
#    AND WITH IT, WHAT THE WHOLE CLIP IS LIKE (BUILD_LOG 3013, 3014). The change form says what is at each place;
#    measured on the study's 3-D solids, that is not what says which shape it is - the shapes are turned, so two
#    balls look no more alike place by place than a ball and a cube, and everything the Eye was given got 1 to 3 of
#    6 right where ONE count (how much of the box is filled) got 5. So each clip is given TWO things in one look:
#    the tags of its whole (made_of/whole_tags.py, through the web door) FIRST - they are small and a turn always
#    looks at its first input - and then its exact change form. Nothing is taken away; the whole-tags are worked
#    out from the clip and the form still puts it back exactly.
#  User intention (Andrew, 2026-12-08 23:46): "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE WHY ELSE HAVE THE
#    FIRST PART". (2026-12-08): "We need to set dehydration as a universal input, because if we get it correct,
#    that's what it will be." (2026-12-09 13:00): "continue".
# ============================================================================
"""A clip given to the Eye as its exact change form."""
from __future__ import annotations

import numpy as np


class ChangeKind:
    """Intention: for one head's clips - how its array is turned to the change form's layout, the form's maker, and
    the door's name for it."""

    def __init__(self, made_of: str, door: str, laid_out) -> None:
        """Intention: the made_of module's name, the door's name, and the layout step."""
        self.made_of, self.door, self.laid_out = str(made_of), str(door), laid_out

    def form(self, data) -> bytes:
        """Intention: the clip's change form - refused by name (NotSmallerThanRaw) when not smaller."""
        import importlib
        maker = importlib.import_module(f"projects.behemoth_eye.eye.made_of.{self.made_of}")
        return maker.dehydrated(self.laid_out(np.asarray(data)))

    def as_a_picture(self, data) -> tuple:
        """Intention (BUILD_LOG 3037): THE CLIP SHOWN AS A PICTURE, through the one door every kind now uses - the
        form's bytes and the picture door's name. The clip still comes back byte for byte (made_of/as_a_picture.py),
        and a volume or a video stops arriving as a piece of three or four axes: it is a two-axis piece the Eye reads
        the way it reads any picture (heads/picture_changes_reader.py)."""
        from projects.behemoth_eye.eye.heads.picture_changes_reader import PICTURE_CHANGES
        from projects.behemoth_eye.eye.made_of import picture_changes
        from projects.behemoth_eye.eye.made_of.as_a_picture import AsAPicture
        # Intention: a picture's own layout first (channels last), so a picture goes in as the picture it is.
        picture, _how = AsAPicture.shown(self.laid_out(np.asarray(data)))
        return picture_changes.dehydrated(picture), PICTURE_CHANGES


def _as_is(data):
    """Intention: a clip already in the form's layout (a sound: channels x samples; a video: channels, rows,
    columns, frames - as the Eye's heads give them)."""
    return data


def _channels_last(data):
    """Intention: a picture as the Eye's picture head gives it (channels, rows, columns) laid out as the picture
    form takes it (rows, columns, channels)."""
    return np.moveaxis(data, 0, -1) if data.ndim == 3 else data


def kind_for(modality: str) -> ChangeKind:
    """Intention: the change kind for a head's clips; a head with no change form is said, never guessed."""
    from projects.behemoth_eye.eye.heads.array_changes_reader import VIDEO_CHANGES, VOLUME_CHANGES
    from projects.behemoth_eye.eye.heads.picture_changes_reader import PICTURE_CHANGES
    from projects.behemoth_eye.eye.heads.sound_changes_reader import SOUND_CHANGES
    kinds = {"sound samples": ChangeKind("sound_changes", SOUND_CHANGES, _as_is),
             "video": ChangeKind("video_changes", VIDEO_CHANGES, _as_is),
             "picture": ChangeKind("picture_changes", PICTURE_CHANGES, _channels_last),
             # Intention (BUILD_LOG 2843): a 3-D volume (channels, x, y, z) as its changes along its axes.
             "volume": ChangeKind("array_changes", VOLUME_CHANGES, _as_is)}
    if str(modality) not in kinds:
        raise ValueError(f"no change form for {modality!r}; there is one for {sorted(kinds)}")
    return kinds[str(modality)]


class AsChanges:
    """Intention: each clip of a turn as its change form under the door's name; the turn's sizes counted."""

    def __init__(self, modality: str, state=None) -> None:
        """Intention: the kind for this head's clips, counts kept from nothing, and - given the warp's state folder -
        the book of what each measure of the whole has spread over, so a measure can be named by its value."""
        self.kind = kind_for(modality)
        self.counts = {"clips": 0, "form_bytes": 0, "raw_bytes": 0, "refused_not_smaller": 0}
        from projects.behemoth_eye.eye.made_of.whole_tags import Measures
        self.measures = Measures(state) if state is not None else None

    def lessons(self, data) -> list:
        """Intention: the clip as the Eye's inputs for one look - what its WHOLE is like (through the web door, first
        so a short turn always sees it) and THE CLIP AS A PICTURE through the one picture door - or none when that
        picture's form is not smaller than the clip's raw data. Each measure of the whole is also named by its value, placed against the spread the book beside the
        Eye has seen (BUILD_LOG 3017), so two clips that are not alike do not carry the same tokens."""
        from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw
        from projects.behemoth_eye.eye.made_of.whole_tags import of_the_whole
        # Intention (BUILD_LOG 3037; Andrew 2026-12-17 02:36: "Everything was meant to be taken in as a picture and
        # there is a universal systems for them"): the clip is shown as a picture through the ONE picture door, in
        # place of the four doors of its own kind - and the size law is kept on the form actually given, never on a
        # form nothing is taught from. A volume or a video stops arriving as a piece of three or four axes: it is a
        # two-axis piece the Eye reads the way it reads any picture. Measured on the solids 2 of 4 either way and on
        # sound 1 of 4 either way - the same answers - so his design decides it, and four doors become one.
        try:
            shown = self.kind.as_a_picture(data)
        except NotSmallerThanRaw:
            self.counts["refused_not_smaller"] += 1
            return []
        self.counts["clips"] += 1
        self.counts["form_bytes"] += len(shown[0])
        self.counts["raw_bytes"] += int(np.asarray(data).nbytes)
        whole = of_the_whole(data, book=self.measures)
        if self.measures is not None:
            self.measures.keep()
        self.counts["whole_tags"] = len(whole)
        return ([(whole, "web")] if whole else []) + [shown]

    def keep(self) -> dict:
        """Intention: the turn's counts said - the form's share of the raw bytes over the clips taught."""
        raw = self.counts["raw_bytes"]
        return {**self.counts, "door": self.kind.door,
                "form_to_raw": round(self.counts["form_bytes"] / raw, 4) if raw else None}
