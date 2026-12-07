# WARP3/warp2/work/side/web_tag_form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/web_tag_form.py
#  Used by   : warp2/work/side/media_lessons.py (MediaLessons, when its lessons are taught as web tags);
#              warp2/work/side/tests/test_sound_lessons_are_taught_as_web_tags_through_the_door.py.
#  Uses      : projects/behemoth_eye/eye/made_of/{kept_book,door_form,size_check}.py (the book beside the Eye; the door's
#              form). (BUILD_LOG 2697: build_up.py, the stand-in breakdown, is retired - the Eye's own look breaks a
#              clip into concepts now, eye/lesson_look.py.)
#  Description:
#    A CLIP AS THE LESSONS THE EYE'S DOOR TAKES. A clip's array is written against the arrays' web-tag book (kept
#    beside the Eye) and given as windows of web-tag entries, spread evenly over the clip - the dehydrated form,
#    through the door as tags, never as an array. The book is opened once a turn and kept at its end. A clip
#    whose written form is not smaller than its raw data is refused (size_check.py, BUILD_LOG 2755).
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
        self.counts = {"clips": 0, "windows": 0, "filled_before": 0.0, "new_web_tags": 0,
                       "form_bits": 0.0, "raw_bits": 0.0, "refused_not_smaller": 0}

    def lessons(self, data) -> list:
        """Intention: one clip as windows of web-tag entries, spread evenly over it; what the book had already
        filled of it, counted."""
        from projects.behemoth_eye.eye.made_of import door_form
        from projects.behemoth_eye.eye.made_of.size_check import SizeCheck
        written = self.book.write(data)
        # Intention (BUILD_LOG 2755; Andrew 2026-12-06 17:09: "Then we will work on actually dehydrated forms"): a
        # clip goes to the Eye only in a form smaller than its raw data - else it is refused by name
        # (NotSmallerThanRaw), counted, and never taught. The book keeps what it learned of the clip either way.
        check = SizeCheck(data, written, self.book.forms[written["form"]])
        self.counts["form_bits"] += check.form_bits
        self.counts["raw_bits"] += check.raw_bits
        if not check.smaller:
            self.counts["refused_not_smaller"] += 1
        check.require()
        ref_windows = door_form.spread(door_form.windows(written["entries"]))
        form = self.book.forms[written["form"]]
        given = [[door_form.entry(form, ref) for ref in window] for window in ref_windows]
        self.counts["clips"] += 1
        self.counts["windows"] += len(given)
        self.counts["filled_before"] += float(written["filled_before"])
        self.counts["new_web_tags"] += int(written["new_web_tags"])
        return given

    def keep(self) -> dict:
        """Intention: the book kept beside the Eye, and the turn's counts said (the share the book had already
        filled, as a mean over the turn's clips)."""
        from projects.behemoth_eye.eye.made_of.kept_book import keep_book
        said = keep_book(self.home, self.book)
        clips = max(1, self.counts["clips"])
        return {**said, "clips": self.counts["clips"], "windows": self.counts["windows"],
                "new_web_tags": self.counts["new_web_tags"],
                "filled_before": round(self.counts["filled_before"] / clips, 4),
                "refused_not_smaller": self.counts["refused_not_smaller"],
                "form_to_raw": round(self.counts["form_bits"] / self.counts["raw_bits"], 4) if self.counts["raw_bits"] else None}
