# WARP3/projects/behemoth_eye/eye/made_of/size_check.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/size_check.py
#  Used by   : warp2/work/side/web_tag_form.py (AsWebTags.lessons - no clip goes to the Eye in a form that is not
#              smaller than its raw data); eye/made_of/tests/test_a_form_is_called_dehydrated_only_when_it_is_smaller_than_the_raw_data.py.
#  Uses      : eye/made_of/web_tags.py (a written array and its Form: Form.bits, Form.width); numpy.
#  Description:
#    THE SIZE CHECK EVERY FORM MUST PASS BEFORE IT IS CALLED DEHYDRATED. A dehydrated form is for one thing: to
#    be SMALLER than the raw data it stands for. The picture, sound and video tag forms (BUILD_LOG 2587, 2589,
#    2605) were checked only for exact read-back and for passing the Eye's door, never for size - and a value no
#    web tag fills became its own entry, so a picture came out larger than itself (BUILD_LOG 2754). This check
#    counts, in bits, everything a written array costs to keep:
#      * its entries, each one name among the form's web tags and values (Form.bits);
#      * its fine rest, said plainly (every value's bits below the cut);
#      * the web tags this array made new in the book (each two parts, each one such name) - new things it put
#        in the book are part of what it cost;
#    against the raw data's own bits. It passes only when the written form is strictly smaller.
#  User intention (Andrew, 2026-12-06 17:09): "Cut out anything that touched to malformed things you created. Then
#    we will work on actually dehydrated forms." (2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE
#    IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
"""A form is called dehydrated only when it is smaller than the raw data it stands for."""
from __future__ import annotations

import math

import numpy as np


class NotSmallerThanRaw(ValueError):
    """Intention: a form that is not smaller than its raw data, refused by name so no step mistakes it for done."""


class SizeCheck:
    """Intention: one written array's size in bits against its raw data's, and whether it passes."""

    def __init__(self, data, written: dict, form) -> None:
        """Intention: the raw data, what was written of it, and the form it was written in."""
        self.raw_bits = float(np.asarray(data).nbytes) * 8   # fault: ok eight bits to a byte
        entries = written["entries"]
        rest = np.asarray(written["rest"])
        names = len(form.parts) + (1 << min(form.width, 62))   # fault: ok the same count of names Form.bits uses
        self.entry_bits = float(form.bits(entries))
        self.rest_bits = float(rest.size) * form.shift
        self.new_tag_bits = float(written.get("new_web_tags", 0)) * 2 * math.log2(names)
        self.form_bits = self.entry_bits + self.rest_bits + self.new_tag_bits

    @property
    def smaller(self) -> bool:
        """Intention: True only when the written form costs strictly fewer bits than the raw data."""
        return self.form_bits < self.raw_bits

    def said(self) -> dict:
        """Intention: the check in plain numbers - raw and form bits, their ratio, and whether it passed."""
        ratio = self.form_bits / self.raw_bits if self.raw_bits else float("inf")
        return {"raw_bits": round(self.raw_bits, 1), "form_bits": round(self.form_bits, 1),
                "entry_bits": round(self.entry_bits, 1), "rest_bits": round(self.rest_bits, 1),
                "new_tag_bits": round(self.new_tag_bits, 1), "ratio": round(ratio, 4), "smaller": self.smaller}

    def require(self) -> dict:
        """Intention: the check said when it passes; refused by name when it does not."""
        said = self.said()
        if not self.smaller:
            raise NotSmallerThanRaw(f"form is {said['ratio']:.3f}x the raw data ({said['form_bits']:.0f} bits "
                                    f"against {said['raw_bits']:.0f}) - not a dehydrated form")
        return said
