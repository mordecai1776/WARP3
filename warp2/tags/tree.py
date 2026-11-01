# WARP2/warp2/tags/tree.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/tree.py
#  Used by   : warp2/tags/{facts,types,lane,dehydrate}.py.
#  Uses      : warp2/tags/ids.py, warp2/tags/base.py.
#  Description:
#    A tree of signatures and tags written together, and how it is read back.
#    Stored in its dehydrated form: a list where a signature is ["s", value]
#    and a tag is ["t", type, data]; type and data point at an earlier place
#    in the list, or name a base type. Ids are not stored — they follow from
#    the content — so the stored form is small and still exact.
#  User intention (Andrew, 2026-09-24): signatures "hold one thing of data",
#    tags "hold tag type and one thing of data that can be tags and
#    signatures".
# ============================================================================
from __future__ import annotations

from warp2.tags.base import BASE, BY_ID
from warp2.tags.ids import of_sig, of_tag


class Tree:
    """Signatures and tags being written together, each kept once."""

    def __init__(self) -> None:
        """Intention: an empty list, and where each record already is in it."""
        self.records: list = []
        self._at: dict = {}

    def _add(self, record: list) -> int:
        """Intention: a record added once; its place in the list."""
        key = tuple(record)
        if key not in self._at:
            self._at[key] = len(self.records)
            self.records.append(list(record))
        return self._at[key]

    def sig(self, value) -> int:
        """Intention: a signature — one plain piece of data."""
        return self._add(["s", str(value)])

    def tag(self, type_ref, data_ref) -> int:
        """Intention: a tag — a type and one piece of data; either may be a base type's name."""
        for ref in (type_ref, data_ref):
            if isinstance(ref, str) and ref not in BASE:
                raise ValueError(f"not a base type: {ref!r}")
        return self._add(["t", type_ref, data_ref])

    def on(self, type_name: str, value, target: int) -> int:
        """Intention: "target is signed with type_name = value" — a tag whose type holds the signature."""
        return self.tag(self.tag(type_name, self.sig(value)), target)


class Read:
    """A stored list of records, read back."""

    def __init__(self, records: list) -> None:
        """Intention: the records as stored; ids worked out when asked for."""
        self.records = records
        self._ids: dict = {}

    def is_sig(self, ref) -> bool:
        """Intention: whether this place holds a signature."""
        return isinstance(ref, int) and self.records[ref][0] == "s"

    def value(self, ref) -> str:
        """Intention: a signature's value."""
        return str(self.records[ref][1])

    def type(self, ref):
        """Intention: a tag's type (a place or a base name)."""
        return self.records[ref][1]

    def data(self, ref):
        """Intention: a tag's data (a place or a base name)."""
        return self.records[ref][2]

    def base(self, ref) -> str:
        """Intention: the base type's name when `ref` is one, else ""."""
        if isinstance(ref, str):
            return ref if ref in BASE else BY_ID.get(ref.lstrip("#"), "")
        return ""

    def id(self, ref) -> str:
        """Intention: the id of whatever is at `ref` — worked out from its content."""
        if isinstance(ref, str):
            return BASE.get(ref, ref.lstrip("#"))
        if ref not in self._ids:
            record = self.records[ref]
            self._ids[ref] = (of_sig(record[1]) if record[0] == "s"
                              else of_tag(self.id(record[1]), self.id(record[2])))
        return self._ids[ref]

    def on(self, target: int) -> dict:
        """Intention: {base type name: value} for every "signed with" tag on `target`."""
        out = {}
        for place, record in enumerate(self.records):
            if record[0] == "t" and record[2] == target and isinstance(record[1], int):
                inner = self.records[record[1]]
                if inner[0] == "t" and isinstance(inner[1], str) and self.is_sig(inner[2]):
                    out[inner[1]] = self.value(inner[2])
        return out
