# WARP3/projects/behemoth_eye/eye/set_aside.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/set_aside.py
#  Used by   : eye/warp_eye.py (WarpEye - parts set aside are not trained; EyePart - they are not taught);
#              bench/set_aside_array_parts.py; eye/tests/test_a_part_set_aside_is_not_taught_or_trained_and_is_kept.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); (stdlib) time, pathlib.
#  Description:
#    PARTS OF THE EYE SET ASIDE. A part taught on arrays instead of the dehydrated form cannot be carried into the
#    final Eye, and going on training it is work to be thrown away. Such a part is SET ASIDE: named in
#    `set_aside_parts.json` beside the Eye with why and when. A part set aside is not taught (a lesson for it is
#    refused, saying why) and not trained (the Eye's training turn passes it over). NOTHING IS DELETED: its
#    pairs, its kept examples and its name stay where they are, and taking its name out of the file brings it
#    back exactly as it was.
#  User intention (Andrew, 2026-12-03 17:12): "IF PARTS OF THE EYE ARE NOT BEING TRAINED IN THAT FORM THEY ARE
#    USELESS AND CANT BE USED IN THE FINAL FORM". (17:16): "WE ARE GOING TO HAVE TO GET RID OF EVERYTHING THAT HAS
#    NOT BEEN TRAINED IN THAT FORM IN THE EYE ... SO GO ON AND DO THAT." Standing rule: nothing is thrown away.
# ============================================================================
"""Parts of the Eye set aside: named beside the Eye, not taught, not trained, and all of them kept."""
from __future__ import annotations

import time
from pathlib import Path

FILE = "set_aside_parts.json"


class PartSetAside(ValueError):
    """Intention: a lesson was offered to a part that is set aside - said plainly, never taught quietly."""


class SetAside:
    """Intention: the Eye's list of parts set aside, read from beside it each time it is asked (it is one small
    file, and a part set aside by hand or by another process is then set aside here too)."""

    def __init__(self, home) -> None:
        """Intention: the Eye's folder; with none (an Eye kept in memory only) nothing is ever set aside."""
        self.home = Path(home) if home is not None else None

    def said(self) -> dict:
        """Intention: every part set aside, with why and when."""
        if self.home is None:
            return {}
        from warp2.record.kept_file import read_kept
        kept = read_kept(self.home / FILE, lambda: {"parts": {}})
        return dict(kept.get("parts") or {}) if isinstance(kept, dict) else {}

    def names(self) -> set:
        """Intention: the names alone."""
        return set(self.said())

    def put(self, names, why: str, beside: dict = None) -> dict:
        """Intention: these parts set aside from now, with why; a part already set aside keeps its first record."""
        if self.home is None:
            return {}
        from warp2.record.kept_file import write_kept
        parts = self.said()
        for name in names:
            parts.setdefault(str(name), {"why": str(why), "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                         **((beside or {}).get(name) or {})})
        write_kept(self.home / FILE, {"parts": parts}, indent=1, sort_keys=True)
        return parts

    def refuse(self, name: str) -> None:
        """Intention: a lesson for a part set aside is refused, with the reason it was set aside."""
        said = self.said().get(str(name))
        if said is not None:
            raise PartSetAside(f"the Eye's part {name!r} is set aside ({said.get('why', 'no reason kept')}) - it is "
                               f"kept as it is and not taught. Teach its dehydrated-form part instead.")
