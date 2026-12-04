# WARP3/warp2/work/side/web_tag_form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/web_tag_form.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons, when its lessons are taught as web tags);
#              warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py.
#  Uses      : projects/behemoth_eye/eye/made_of/{kept_book,door_form,build_up}.py (the book beside the Eye; the
#              door's form; the smaller things taught first).
#  Description:
#    A CLIP AS THE LESSONS THE EYE'S DOOR TAKES. A clip's array is written against the arrays' web-tag book (kept
#    beside the Eye) and given as windows of web-tag entries, spread evenly over the clip - the dehydrated form,
#    through the door as tags, never as an array. The book is opened once a turn and kept at its end.
#  User intention (Andrew, 2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED
#    FORMS TO INCLUDE WEB TAGS". (17:12): parts not trained in that form "ARE USELESS". (18:22): "Then continue
#    till all is done".
# ============================================================================
"""A clip written against the web-tag book and given to the Eye as windows of web-tag entries."""
from __future__ import annotations

from pathlib import Path


class AsWebTags:
    """Intention: the turn's one web-tag book, and each clip as its lessons in the door's form."""

    def __init__(self, state) -> None:
        """Intention: the book as last kept in the Eye's home under this state."""
        from projects.behemoth_eye.eye.made_of.kept_book import open_book
        self.home = Path(state) / "models" / "eye"
        self.book = open_book(self.home)
        self.counts = {"clips": 0, "windows": 0, "filled_before": 0.0, "new_web_tags": 0, "smaller_taught": 0}
        self.last = None

    def lessons(self, data) -> list:
        """Intention: one clip as windows of web-tag entries, spread evenly over it; what the book had already
        filled of it, counted."""
        from projects.behemoth_eye.eye.made_of import door_form
        written = self.book.write(data)
        ref_windows = door_form.spread(door_form.windows(written["entries"]))
        form = self.book.forms[written["form"]]
        given = [[door_form.entry(form, ref) for ref in window] for window in ref_windows]
        # Intention (BUILD_LOG 2590): the clip just read is kept for `build_up` - its windows as the book's own
        # numbers, beside the same windows in the door's form.
        self.last = {"written": written, "ref_windows": ref_windows, "given": given}
        self.counts["clips"] += 1
        self.counts["windows"] += len(given)
        self.counts["filled_before"] += float(written["filled_before"])
        self.counts["new_web_tags"] += int(written["new_web_tags"])
        return given

    def build_up(self, eye_book, whole: str) -> dict:
        """Intention (BUILD_LOG 2590; Andrew 2026-12-03 19:24: "Then get it done"): the clip just read broken down
        into its smaller things - its web tags - taught smallest first as concepts and linked under `whole` (the
        class's concept), so the class is then taught from its parts."""
        from projects.behemoth_eye.eye.made_of.build_up import BuildUp
        if self.last is None:
            return {"smaller": 0, "why": "no clip has been read"}
        said = BuildUp(eye_book, self.book).teach(self.last["written"], self.last["ref_windows"], self.last["given"], whole)
        self.counts["smaller_taught"] += int(said.get("smaller", 0))
        return said

    def keep(self) -> dict:
        """Intention: the book kept beside the Eye, and the turn's counts said (the share the book had already
        filled, as a mean over the turn's clips)."""
        from projects.behemoth_eye.eye.made_of.kept_book import keep_book
        said = keep_book(self.home, self.book)
        clips = max(1, self.counts["clips"])
        return {**said, "clips": self.counts["clips"], "windows": self.counts["windows"],
                "new_web_tags": self.counts["new_web_tags"], "smaller_taught": self.counts["smaller_taught"],
                "filled_before": round(self.counts["filled_before"] / clips, 4)}
