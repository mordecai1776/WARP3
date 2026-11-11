# WARP2/warp2/tags/dehydrated/web_tagger.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/web_tagger.py
#  Used by   : warp2/tags/dehydrated/segment_writer.py (format 2).
#  Uses      : warp2/tags/dehydrated/book.py; (stdlib) collections.
#  Description:
#    WEB TAGS: THE PARTS OF THE TAGS THAT REPEAT, REPLACED. An entry of the
#    lane is a web form with its places filled by signatures and times. A web
#    tag is a web form with SOME of its places already filled. When an entry
#    is written, the web tag that fills the most of it is used, and only the
#    places it does not fill are written (its alterations, and its time).
#    A web tag is made only when needed - the second time the same filling is
#    seen - and the rest are existing web tags with alterations noted:
#      * the whole of an entry but its time (the same fact written again);
#      * the settled places of an entry - the places whose value has been seen
#        there often (the relation or property, the run, the stamp, the proof),
#        the way WARP1's commons kept the head of the use distribution.
#    The form itself with nothing filled is the web tag of last resort.
#    Which web tag an entry uses is the writer's choice; the reader needs only
#    the web tag's own record in the book, so what is read back is exact.
#  User intention (Andrew, 2026-11-10 18:50): "web tags and tag webs are two
#    completely separate things ... The other one is a mechanism to replace
#    parts that are repeated in the tags." (2026-09-24): web tags "form new
#    web forms only when needed and the rest are existing web tags with
#    alterations noted." (2026-08-14, WARP1 commons.py): "for everything it
#    will be its use even in compression." BUILD_LOG 1504.
# ============================================================================
"""The web tag an entry is written against."""
from __future__ import annotations

from collections import Counter

# Intention: how often a value must have been seen in a place before that place counts as settled. Measured
# 2026-11-10 on 10 real segments (957,375 entries): 10 -> 12.66 MB, 50 -> 12.60 MB, each read back exactly; the size
# hardly moves with it, so it is not tuned further.
SETTLED = 50


class WebTagger:
    """Intention: for each entry, the web tag in the book that fills the most of it; new ones made when needed."""

    def __init__(self, book) -> None:
        """Intention: the book web tags go in; what has been seen once (made into a web tag the second time)."""
        self.book = book
        self._seen: set = set()
        self._settled: Counter = Counter()

    def choose(self, form: int, slots: list) -> tuple:
        """Intention: (web tag number, the places it fills) for an entry of this form whose signature places are
        `slots` [(place, signature number)]."""
        whole = tuple(slots)
        settled = tuple((place, value) for place, value in slots if self._settled[(form, place, value)] >= SETTLED)
        chosen = None
        for fixed in (whole, settled):
            if not fixed:
                continue
            key = (form, fixed)
            known = self.book._web_tag_at.get(key)
            if known is not None:
                chosen = (known, fixed)
                break
            if key in self._seen:
                chosen = (self.book.web_tag(form, fixed), fixed)
                break
            self._seen.add(key)
        for place, value in slots:
            self._settled[(form, place, value)] += 1
        return chosen or (self.book.web_tag(form, ()), ())
