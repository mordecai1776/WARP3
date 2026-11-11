# WARP2/warp2/tags/dehydrated/entry_form.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/entry_form.py
#  Used by   : warp2/tags/dehydrated/{segment_writer,segment_reader}.py.
#  Uses      : warp2/tags/dehydrated/{book,time_value}.py; warp2/record/chain.py; (stdlib) json.
#  Description:
#    One entry of the lane as its web form and its alterations, and back.
#      * The web form is the entry with every signature taken out: the nest of
#        tags, which place is the event, and where the entry's own time sits
#        among its signatures (most entries carry their time as a signature
#        too, so it is said once).
#      * The alterations are what fills the form, in order: each a signature's
#        number in the book, or a time value.
#      * A large write the store keeps by its digest (its tags are a small
#        record of fields) is taken field by field, the same way.
#      * An entry that is not shaped like the lane's entries at all is kept
#        whole as one signature - never dropped, never guessed at.
#    The chain's hash and prev are not kept: `back` works them out again.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""An entry as its web form and its alterations."""
from __future__ import annotations

import json

from warp2.record import chain
from warp2.tags.dehydrated.time_value import TimeValue

_KEYS = {"act", "hash", "prev", "seq", "tags", "ts"}
WHOLE = "whole"


class EntryForm:
    """Intention: split an entry into (web form, alterations) and put it back together."""

    @staticmethod
    def of(line: bytes) -> tuple:
        """Intention: (the web form as text, the alterations, the entry's order number) for one line of the lane.

        An alteration is ("s", text) for a signature or ("t", microseconds) for a time value."""
        try:
            entry = json.loads(line)
        except ValueError:  # fault: ok a line that is not JSON is kept whole just below, never dropped
            entry = None
        if not EntryForm._usual(entry):
            return json.dumps([WHOLE]), [("s", line.decode("utf-8", "surrogateescape"))], 0
        tags, shape, alterations = entry["tags"], [], []
        if isinstance(tags, dict):
            for name in sorted(tags):
                shape.append(["j", name])
                alterations.append(("s", json.dumps(tags[name], ensure_ascii=False, separators=(",", ":"))))
        else:
            for record in tags:
                if record[0] == "s":
                    shape.append("s")
                    alterations.append(EntryForm._one(record[1]))
                else:
                    shape.append(record)
        own = EntryForm._one(entry["ts"])
        at = alterations.index(own) if own in alterations else -1
        if at < 0:
            alterations.append(own)
        return json.dumps([shape, entry["act"], at], separators=(",", ":")), alterations, int(entry["seq"])

    @staticmethod
    def _usual(entry) -> bool:
        """Intention: whether this is an entry the way the tag lane writes them, so it can be split and put back exactly."""
        if not isinstance(entry, dict) or set(entry) != _KEYS or not isinstance(entry["seq"], int) \
                or isinstance(entry["seq"], bool) or entry["seq"] < 0 or not isinstance(entry["ts"], str):
            return False
        tags = entry["tags"]
        if isinstance(tags, dict):
            return all(isinstance(name, str) for name in tags)
        return isinstance(tags, list) and all(
            isinstance(record, list) and record and (record[0] != "s" or (len(record) == 2 and isinstance(record[1], str)))
            for record in tags)

    @staticmethod
    def _one(value: str) -> tuple:
        """Intention: a signature as a time value when it is one, else as itself."""
        time = TimeValue.of(value)
        return ("t", time) if time is not None else ("s", value)

    @staticmethod
    def needs(form: list) -> int:
        """Intention: how many alterations this web form takes."""
        if form[0] == WHOLE:
            return 1
        shape, _act, at = form
        return sum(1 for record in shape if record == "s" or (isinstance(record, list) and record[0] == "j")) + (at < 0)

    @staticmethod
    def back(form: list, alterations: list, seq: int, prev: str) -> tuple:
        """Intention: (the line as the lane wrote it, its hash) from a web form, its alterations as text, and the hash before it."""
        if form[0] == WHOLE:
            line = alterations[0].encode("utf-8", "surrogateescape")
            try:
                return line, str(json.loads(line).get("hash") or prev)
            except (ValueError, AttributeError):
                return line, prev
        shape, act, at = form
        fill = iter(alterations)
        if shape and isinstance(shape[0], list) and shape[0][0] == "j":
            tags = {record[1]: json.loads(next(fill)) for record in shape}
            used = len(shape)
        else:
            tags, used = [], 0
            for record in shape:
                if record == "s":
                    tags.append(["s", next(fill)])
                    used += 1
                else:
                    tags.append(record)
        entry = chain.link({"act": act, "seq": seq, "tags": tags, "ts": alterations[at] if at >= 0 else alterations[used]}, prev)
        return json.dumps(entry, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n", entry["hash"]
