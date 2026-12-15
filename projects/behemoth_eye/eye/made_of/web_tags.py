# WARP3/projects/behemoth_eye/eye/made_of/web_tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/web_tags.py
#  Used by   : eye/made_of/tests/test_an_array_is_written_against_web_tags_shared_by_every_array_of_its_kind.py;
#              bench/web_tags_of_kept_media_bench.py; the layered lessons of docs/MADE_OF_PLAN.md (to follow).
#  Uses      : eye/made_of/layers.py (Whole, Said), eye/made_of/layer_tags.py (value_tag - a value's
#              name); numpy; (stdlib) hashlib, math.
#  Description:
#    WEB TAGS FOR ARRAYS - what the tag lane's web tags are for text (warp2/tags/dehydrated/web_tagger.py: "the
#    parts of the tags that repeat, replaced"), for sound, pictures, video and any array.
#      * A FORM is where an array of a kind is cut between its coarse shape and the fine rest (the kind of
#        number, and how many bits are the rest). The coarse shape is the form's places; the rest is what an
#        array alters.
#      * A WEB TAG is a piece of coarse shape that has come back: made only when needed - when the piece has been
#        seen twice - holding its two parts (values, or web tags made before it). It is kept once in ONE BOOK for
#        every array of the kind, so the same piece is the same web tag in every sound, as a word is in every text.
#      * AN ARRAY IS WRITTEN AGAINST THE BOOK: at each place the web tag that fills the most is used, a value no
#        web tag fills is written as itself, and the fine rest is kept beside as the array's alterations. Read
#        back, the array is exact.
#      * A NEW FORM IS MADE ONLY WHEN NEEDED: an array is written in the cheapest form the book has while that
#        is smaller than its raw data; its own cut makes a new form only when no form the book has does that
#        (BUILD_LOG 2960 - before, its own cut won whenever it was cheaper, so nearly every array had its own form
#        and shared no web tag with the next).
#    Values are read from the kind's own floor (layers.Whole kind_floor), so a value has the same place in every
#    array of its kind.
#    What it does not do yet, said so it is not mistaken for done: two pieces nearly alike are two web tags (a
#    web tag with one place altered is not yet written as that web tag and the alteration); a picture is read
#    row by row; the book is not yet kept beside the Eye or used by any lesson.
#  User intention (Andrew, 2026-12-03 18:04): "is there a web tag equilvent" - "Then get that in there".
#    (2026-11-10 18:50): web tags are "a mechanism to replace parts that are repeated in the tags."
#    (2026-09-24): web tags "form new web forms only when needed and the rest are existing web tags with
#    alterations noted."
# ============================================================================
"""Web tags for arrays: one book of coarse pieces that come back, shared by every array of a kind; back exactly."""
from __future__ import annotations

import hashlib
import math

import numpy as np

from . import layer_tags, layers


def _ref_of_value(value: int) -> int:
    """Intention: a plain value among the parts of a web tag or the entries of a written array - below nothing,
    so it is never taken for a web tag's number."""
    return -(int(value) + 1)


class Form:
    """Intention: one way a kind of array is cut between coarse shape and fine rest, and the web tags made in it."""

    def __init__(self, kind: str, shift: int) -> None:
        """Intention: the kind and its cut, the width left below the cut, and the empty lists of web tags made in it."""
        self.kind = kind
        self.shift = int(shift)
        self.width = np.dtype(kind).itemsize * 8 - self.shift   # fault: ok eight bits to a byte
        self.key = f"{kind}:{self.shift}"
        self.parts: list = []      # Intention: web tag number -> its two parts (a web tag's number, or a value's ref).
        self.flat: list = []       # Intention: web tag number -> the run of values it stands for.
        self.uses: list = []       # Intention: web tag number -> how many times a written array used it.
        self._number_of: dict = {}
        # Intention: the web tags found by how they start - their first two values, then their length, then the
        # run itself - so the one that fills the most at a place is looked up, never searched for among them all
        # (measured 2026-12-03: searching took 33.7 s on 1.2 million values of one video colour).
        self._starts: dict = {}
        self._lengths: dict = {}
        # Intention (BUILD_LOG 2692): the last value of every web tag by how it starts and its length - so a place
        # is compared whole only against the lengths whose last value is there. Before, every length at a start was
        # cut out and hashed whole at every place (seen 2026-12-05 17:09-17:29 UTC: one picture's writing held the
        # learn_pictures child for 20 minutes as the book reached 560,176 web tags, and the step grew from 1,114 s
        # to 3,120 s in four rounds).
        self._ends: dict = {}
        self.compared = 0          # Intention: how many runs were compared whole - what the writing cost.

    def _values_of(self, ref: int) -> np.ndarray:
        """Intention: the values a part stands for - a web tag's run, or the one value."""
        return self.flat[ref] if ref >= 0 else np.asarray([-(ref + 1)], dtype=np.uint64)

    def add(self, first: int, second: int) -> int:
        """Intention: the web tag for two parts side by side - made once; the same run made another way is the
        same web tag."""
        run = np.concatenate([self._values_of(first), self._values_of(second)])
        said = run.tobytes()
        if said in self._number_of:
            return self._number_of[said]
        number = len(self.parts)
        self.parts.append((int(first), int(second)))
        # Intention (BUILD_LOG 2692): the run kept ONCE - read from the very bytes it is found by, not kept a second
        # time as its own array (the two copies were the most of the learn_pictures child's memory, which rose from
        # 5.5 GB to 25.9 GB in three rounds as the book grew). It is only ever read.
        self.flat.append(np.frombuffer(said, dtype=np.uint64))
        self.uses.append(0)
        self._number_of[said] = number
        start = (int(run[0]), int(run[1]))
        by_length = self._starts.setdefault(start, {})
        if run.size not in by_length:
            by_length[run.size] = {}
            self._lengths[start] = sorted(by_length, reverse=True)   # Intention: the one that fills the most first.
        by_length[run.size][said] = number
        self._ends.setdefault(start, {}).setdefault(run.size, set()).add(int(run[-1]))
        return number

    def learn(self, coarse: np.ndarray) -> int:
        """Intention: every piece of this coarse run that comes back (the lifting makes a pair only when it has
        been seen again and pays) becomes a web tag; how many were new."""
        before = len(self.parts)
        said = layers.Said(coarse, self.width)
        refs = [_ref_of_value(value) for value in said.kinds.tolist()]
        for first, second in said.parts.tolist():
            refs.append(self.add(refs[first], refs[second]))
        return len(self.parts) - before

    def written(self, coarse: np.ndarray, count: bool = False) -> list:
        """Intention: the run written against the web tags - at each place the web tag that fills the most, else
        the value itself."""
        values = coarse.tolist()
        raw = coarse.astype(np.uint64).tobytes()
        each = np.dtype(np.uint64).itemsize
        out = []
        at = 0
        size = len(values)
        while at < size:
            took = None
            start = (values[at], values[at + 1]) if at + 1 < size else None
            ends = self._ends.get(start)
            for length in self._lengths.get(start, ()):
                # Intention (BUILD_LOG 2692): a length that runs past the end, or whose last value is not there,
                # cannot fill this place - passed over without cutting the run out; the same web tag is chosen.
                end = at + length
                if end > size or values[end - 1] not in ends[length]:
                    continue
                self.compared += 1
                took = self._starts[start][length].get(raw[at * each:end * each])
                if took is not None:
                    break
            if took is None:
                out.append(_ref_of_value(values[at]))
                at += 1
            else:
                out.append(took)
                at += self.flat[took].size
                if count:
                    self.uses[took] += 1
        return out

    def read(self, entries: list) -> np.ndarray:
        """Intention: the coarse run back from its entries."""
        if not entries:
            return np.zeros((0,), dtype=np.uint64)
        return np.concatenate([self._values_of(ref) for ref in entries])

    def filled(self, entries: list) -> int:
        """Intention: how many values of a written run web tags filled."""
        return sum(self.flat[ref].size for ref in entries if ref >= 0)

    def bits(self, entries: list) -> float:
        """Intention: what a written run costs to say - each entry one name among the web tags and values."""
        names = len(self.parts) + (1 << min(self.width, 62))   # fault: ok the lane's own width bounds the count of values
        return len(entries) * math.log2(names)

    def name(self, ref: int) -> str:
        """Intention: a part's name - a value's as layer_tags names it; a web tag's from its form and its run, so
        the same web tag has the same name in any book."""
        if ref < 0:
            return layer_tags.value_tag(self.shift, self.width, -(ref + 1))["name"]
        return f"<wt:{hashlib.sha256(self.key.encode('ascii') + self.flat[ref].tobytes()).hexdigest()}>"

    def tag(self, number: int) -> dict:
        """Intention: a web tag as a formed tag the web head reads - it holds its two parts by name."""
        holds = [{"name": self.name(ref), "weight": 1.0, "holds": []} for ref in self.parts[number]]
        return {"name": self.name(number), "weight": 1.0, "holds": holds, "made_of": "web tag", "form": self.key,
                "length": int(self.flat[number].size), "uses": int(self.uses[number])}


class WebBook:
    """Intention: the one book of forms and web tags for every array written against it."""

    def __init__(self) -> None:
        """Intention: no forms yet - each is made the first time an array of its kind and cut is written."""
        self.forms: dict = {}

    def _form(self, kind: str, shift: int) -> Form:
        """Intention: the form for a kind and a cut, made the first time it is needed."""
        form = Form(kind, shift)
        return self.forms.setdefault(form.key, form)

    @staticmethod
    def _price(whole: layers.Whole, shift: int, form: Form = None) -> float:
        """Intention: what an array costs cut `shift` bits up - its coarse run (against a form's web tags when the
        book has that form, else lifted on its own), and the fine rest said plainly, a bit a bit. The same sum for
        every cut and every form, so they can be told apart; the rest is not lifted (measured 2026-12-03: it is
        close to noise, and lifting it for every form was most of the 4 to 63 s a sound took)."""
        coarse = whole.values >> np.uint64(shift)
        said = form.bits(form.written(coarse)) if form is not None else layers.Said(coarse, whole.bits - shift).bits
        return said + float(whole.values.size) * shift

    def _own_cut(self, whole: layers.Whole) -> tuple:
        """Intention: where this array's own data cuts coarse from fine - the cheapest of every place it could be
        cut - and what it costs there."""
        priced = [(self._price(whole, shift), shift) for shift in range(max(1, whole.bits))]
        cost, shift = min(priced)
        return shift, cost

    @staticmethod
    def _stretch(whole: layers.Whole) -> layers.Whole:
        """Intention: the stretch of the array its cut is priced on - windows spread evenly over the whole (the
        one rule of spread.py), so pricing every cut of a clip of millions of values costs what a short sound
        does. Only WHERE to cut is decided on it; the whole array is then written and read back exactly."""
        from .spread import spread, windows
        taken = spread(windows(whole.values))
        part = layers.Whole.said(whole.dtype, whole.shape, int(whole.floor))
        part.values = np.concatenate(taken) if taken else whole.values
        part.bits = whole.bits
        return part

    def _choose(self, whole: layers.Whole) -> Form:
        """Intention: a form the book has - the cheapest of them for this array - while written in it the array
        is smaller than its raw data; a form of the array's own cut only when no form the book has does that.

        Intention (BUILD_LOG 2960; Andrew 2026-09-24: web tags "form new web forms only when needed and the rest are
        existing web tags with alterations noted"; 2026-12-14 23:01: "The tags and web tags are the tokens"): A NEW
        FORM ONLY WHEN IT IS NEEDED, AND NEEDED MEANS NO FORM THE BOOK HAS MAKES THE ARRAY SMALLER. Before, an
        array took its own cut whenever its own cut was cheaper than the book's forms - nearly every array - and
        a web tag's name carries its form, so two sounds cut at different places shared NO web tag. Measured
        2026-12-14 on 12 real sound clips (4 labels): written each at its own cut they took 6 cuts, and of a clip's
        web tags 0.145 were in another clip of its label (0.091 of another label's); written in the book's form
        while smaller, one cut, 0.679 (0.503); the form 0.518 -> 0.603 of the raw bits; 12,929 -> 6,332 web tags.
        The fine part an array has below the form's cut is still kept exactly beside it (`rest`)."""
        whole = self._stretch(whole)
        had = [form for form in self.forms.values() if form.kind == whole.dtype]
        if had:
            cost, shift = min((self._price(whole, form.shift, form), form.shift) for form in had)
            if cost < self._raw_bits(whole):
                return self._form(whole.dtype, shift)
        own, _ = self._own_cut(whole)
        return self._form(whole.dtype, own)

    @staticmethod
    def _raw_bits(whole: layers.Whole) -> float:
        """Intention: what the priced stretch costs as raw data - each value in its kind's own width (the measure
        size_check.py holds a written array to)."""
        return float(whole.values.size) * np.dtype(whole.dtype).itemsize * 8   # fault: ok eight bits to a byte

    def write(self, data) -> dict:
        """Intention: the array written against the book - its form, its entries (web tags, and values no web tag
        fills), its fine rest kept beside as its alterations, and how much the book filled BEFORE this array
        taught it anything (what other arrays had already given)."""
        whole = layers.Whole(data, kind_floor=True)
        form = self._choose(whole)
        coarse = whole.values >> np.uint64(form.shift)
        before = form.filled(form.written(coarse)) / coarse.size if coarse.size else 0.0
        new = form.learn(coarse) if coarse.size else 0
        entries = form.written(coarse, count=True)
        return {"kind": whole.dtype, "shape": list(whole.shape), "form": form.key, "entries": entries,
                "rest": whole.values - (coarse << np.uint64(form.shift)), "filled_before": before,
                "filled": form.filled(entries) / coarse.size if coarse.size else 0.0, "new_web_tags": new}

    def read(self, written: dict) -> np.ndarray:
        """Intention: the array back from what was written, exactly."""
        form = self.forms[written["form"]]
        total = (form.read(written["entries"]) << np.uint64(form.shift)) + written["rest"]
        floor = layers.Whole.floor_of_kind(written["kind"])
        return layers.Whole.said(written["kind"], written["shape"], int(floor)).back(total)

    def lessons(self, written: dict) -> list:
        """Intention: the web tags an array uses, as formed tags, every part before what holds it."""
        form = self.forms[written["form"]]
        wanted = set()
        waiting = [ref for ref in written["entries"] if ref >= 0]
        while waiting:
            ref = waiting.pop()
            if ref not in wanted:
                wanted.add(ref)
                waiting.extend(part for part in form.parts[ref] if part >= 0)
        return [form.tag(number) for number in sorted(wanted)]   # Intention: a web tag's parts were made before it.

    def kept(self) -> dict:
        """Intention: the book in plain numbers - each form's web tags as their two parts; the runs are made again."""
        return {"forms": [{"kind": form.kind, "shift": form.shift, "parts": [list(pair) for pair in form.parts],
                           "uses": list(form.uses)} for form in self.forms.values()]}

    @classmethod
    def restore(cls, kept: dict) -> "WebBook":
        """Intention: the book as it was kept - every web tag with the number it had."""
        book = cls()
        for said in kept.get("forms", []):
            form = book._form(said["kind"], said["shift"])
            for first, second in said["parts"]:
                form.add(first, second)
            form.uses = [int(n) for n in said["uses"]]
        return book
