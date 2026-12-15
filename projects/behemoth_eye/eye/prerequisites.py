# WARP3/projects/behemoth_eye/eye/prerequisites.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/prerequisites.py
#  Used by   : eye/eye.py (Eye.prerequisites; readings - a concept's parts read as its company),
#              eye/warp_eye.py (saved beside the Eye as prerequisites.json),
#              warp2/capability/components.py (ComponentSearch links a whole to its parts),
#              eye/fed.py (a part feeds its whole: which concepts may be asked, BUILD_LOG 2924).
#  Uses      : eye/chain_turns.py (chain_below - the walk down a tree, BUILD_LOG 2962).
#  Description:
#    The named links from a concept to the concepts it is made of (a dress: dress fabric, dress buttons, a
#    collar), and each of those to its own parts - a true tree. When a part of the Eye reads a concept, the
#    whole tree under it is read first, deepest first, and what the activation layer says fires is added to
#    what the concept's own pair sees - so the pair reads "dress" from its parts and can stay small. The
#    links are set by the component search (warp2/capability/components.py) when the parts have been
#    taught, and kept beside the Eye. There is no limit on how many parts a concept has (Andrew, 2026-11-05
#    19:06: "practically no limit to how many sub-concept pairs feed into the concept pair being trained").
#  User intention (Andrew, 2026-11-05 18:57): "Let's go with number 2" - a named prerequisite link that the
#    read uses as company; 17:37: "We have to build from the bottom up."
# ============================================================================
"""The named links from a concept to the concepts it is made of."""
from __future__ import annotations

try:
    from .chain_turns import chain_below
except ImportError:
    # Intention (BUILD_LOG 2963): Andrew's design test and other tools load this file on its own, by its path,
    # with no package around it; then chain_turns.py is loaded from beside this file by its path. Same walk.
    import importlib.util as _importlib_util
    from pathlib import Path as _Path
    _spec = _importlib_util.spec_from_file_location("_chain_turns_beside_prerequisites",
                                                    _Path(__file__).with_name("chain_turns.py"))
    _chain_turns = _importlib_util.module_from_spec(_spec)
    _spec.loader.exec_module(_chain_turns)
    chain_below = _chain_turns.chain_below


class PrerequisiteBook:
    """Intention: {whole: [parts]} - what each concept is made of, as concept names."""

    def __init__(self) -> None:
        """Intention: empty until the component search links something, or a saved book is restored."""
        self.links: dict = {}
        # Intention (2026-11-07): the wholes this process unlinked, so a merge with the file does not bring them back.
        self.removed: set = set()
        # Intention (BUILD_LOG 2924): counted up at every change, so a reader that keeps its own view of the links
        # (eye/fed.py) knows when to read them again.
        self.changes = 0

    def of(self, whole: str) -> list:
        """Intention: the parts a concept is made of, in the order they were linked; none when it has none."""
        return list(self.links.get(str(whole), []))

    def link(self, whole: str, parts) -> list:
        """Intention: parts added to a whole's list (never twice, never itself); the list as it stands."""
        kept = self.links.setdefault(str(whole), [])
        for part in parts:
            name = str(part)
            if name != str(whole) and name not in kept:
                kept.append(name)
                self.changes += 1
        return list(kept)

    def tree(self, whole: str) -> list:
        """Intention: every concept under a whole - its parts, their parts, and so on - deepest first, each once,
        a loop never followed twice. A sub-concept has sub-concepts of its own: a true tree (Andrew, 2026-11-05
        19:07), read from the bottom up."""
        # Intention (BUILD_LOG 2962): walked by the one walk that keeps its own place (eye/chain_turns.py chain_below) -
        # the same order; a tree deeper than a function may call itself no longer ends in RecursionError (2961).
        return chain_below(whole, lambda name: self.links.get(name, []))

    def unlink(self, whole: str) -> None:
        """Intention: a concept's links let go (its pair was retired, say)."""
        self.links.pop(str(whole), None)
        self.removed.add(str(whole))
        self.changes += 1

    def merged(self, on_disk: dict) -> "PrerequisiteBook":
        """Intention: every link the file holds joins this book (a link another child made while this one had the Eye
        open), except a whole this process unlinked; this book's own links stay first. Measured 2026-11-07: links made
        by the parts search were wiped by a lesson child's later save of its older book."""
        for whole, parts in dict(on_disk or {}).items():
            if str(whole) in self.removed:
                continue
            self.link(str(whole), parts or [])
        return self

    def wholes_of(self, part: str) -> list:
        """Intention: every concept this one is a part of."""
        return [whole for whole, parts in self.links.items() if str(part) in parts]

    def kept(self) -> dict:
        """Intention: the book as plain data, to save."""
        return {whole: list(parts) for whole, parts in self.links.items()}

    def restore(self, kept: dict) -> "PrerequisiteBook":
        """Intention: the book read back from what was saved."""
        self.links = {str(w): [str(p) for p in parts] for w, parts in dict(kept or {}).items()}
        self.changes += 1
        return self
