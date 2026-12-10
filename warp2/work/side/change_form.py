# WARP3/warp2/work/side/change_form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/change_form.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons, when its lessons are taught as change forms);
#              warp2/work/side/tests/test_media_lessons_are_taught_as_change_forms.py.
#  Uses      : projects/behemoth_eye/eye/made_of/{sound_changes,video_changes,picture_changes,array_changes}.py (dehydrated - the
#              form, checked smaller); projects/behemoth_eye/eye/made_of/size_check.py (NotSmallerThanRaw);
#              projects/behemoth_eye/eye/heads/{sound_changes_reader,array_changes_reader,picture_changes_reader}.py
#              (the door's names for each kind); numpy.
#  Description:
#    A CLIP AS ITS CHANGE FORM, THROUGH THE DOOR. A sound, a picture or a video read by the Eye's own head is written
#    as its change form (BUILD_LOG 2758, 2826) - exact, and smaller than its raw data - and given to the Eye as that
#    form's bytes under the door's name for its kind ("sound changes", "picture changes", "video changes"). The
#    Eye's head reads the form back to the exact changes, so nothing of the clip is lost on the way in. A clip whose
#    form is not smaller is not taught: it is counted and left out, and the turn goes on with the next clip.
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

    def __init__(self, modality: str) -> None:
        """Intention: the kind for this head's clips, and counts kept from nothing."""
        self.kind = kind_for(modality)
        self.counts = {"clips": 0, "form_bytes": 0, "raw_bytes": 0, "refused_not_smaller": 0}

    def lessons(self, data) -> list:
        """Intention: the clip as one input for the Eye - (form bytes, door name) - or none when its form is not
        smaller than its raw data."""
        from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw
        try:
            form = self.kind.form(data)
        except NotSmallerThanRaw:
            self.counts["refused_not_smaller"] += 1
            return []
        self.counts["clips"] += 1
        self.counts["form_bytes"] += len(form)
        self.counts["raw_bytes"] += int(np.asarray(data).nbytes)
        return [(form, self.kind.door)]

    def keep(self) -> dict:
        """Intention: the turn's counts said - the form's share of the raw bytes over the clips taught."""
        raw = self.counts["raw_bytes"]
        return {**self.counts, "door": self.kind.door,
                "form_to_raw": round(self.counts["form_bytes"] / raw, 4) if raw else None}
