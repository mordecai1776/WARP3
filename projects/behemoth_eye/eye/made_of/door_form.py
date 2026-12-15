# WARP3/projects/behemoth_eye/eye/made_of/door_form.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/door_form.py
#  Used by   : warp2/work/side/web_tag_form.py (the lessons taught as web tags);
#              eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py.
#  Uses      : eye/made_of/web_tags.py (WebBook, Form); eye/made_of/spread.py (windows, spread).
#  Description:
#    AN ARRAY WRITTEN AGAINST THE WEB-TAG BOOK, IN THE FORM THE EYE'S DOOR ALREADY TAKES. The web head reads a
#    dehydrated web-tag entry as {"web_tag": its name, "alterations": [[place, value], ...]} - the tag lane's own
#    form (heads/tag_tokens.py is_web_tag_entry). Each entry of a written array is said that way:
#      * a web tag that filled a stretch is that web tag, with nothing altered, weighing how many values it fills;
#      * a value no web tag filled is THAT VALUE'S OWN TAG (layer_tags.value_tag: the layer's place, its width and
#        the value, so the same value in the same layer is the same tag in every array). It used to be the form
#        itself with its one place altered to the value, as in the tag lane - but then every unfilled value in
#        every clip carried the SAME name, and measured 2026-12-15 on 16 real sound clips those were 11,220 of
#        53,008 entries (21%) under two names, in all four labels: a fifth of what the Eye was given said only
#        "a value nothing filled", with the value itself a step below it.
#    A whole sound is tens of thousands of entries - far more than one look holds - so it is given in WINDOWS:
#    the entries cut into as many windows as each window is long (the whole root of how many there are), so
#    neither the windows nor their count is a number set here; and a lesson takes windows spread evenly over the
#    whole, never only its start.
#  User intention (Andrew, 2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE IN AND GIVE DEHYDRATED
#    FORMS TO INCLUDE WEB TAGS". (18:04): "is there a web tag equilvent" - "Then get that in there".
# ============================================================================
"""A written array as the door's own web-tag entries, in windows spread evenly over the whole."""
from __future__ import annotations

from .spread import spread, windows  # noqa: F401 - a lesson's windows are cut and taken by the one rule in spread.py


def entry(form, ref: int) -> dict:
    """Intention: one entry in the door's web-tag form - a web tag as itself, a plain value as its own value tag."""
    if ref >= 0:
        return {"web_tag": form.name(ref), "alterations": [], "weight": float(form.flat[ref].size)}
    return {"web_tag": form.name(ref), "alterations": [], "weight": 1.0}


def for_door(book, written: dict) -> list:
    """Intention: every entry of a written array, in order, in the door's form."""
    form = book.forms[written["form"]]
    return [entry(form, ref) for ref in written["entries"]]
