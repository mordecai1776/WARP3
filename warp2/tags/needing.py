# WARP3/warp2/tags/needing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/needing.py
#  Used by   : warp2/work/side/needs_tags.py (NeedsTagsStep - the turn's work); tests.
#  Uses      : warp2/corpus/convert/state_text.py (walk, text_parts - what the text corpus holds),
#              warp2/corpus/kinds/keep.py (packs_of - what the other kinds' packs hold), warp2/store/store.py
#              (the KG's things and their tags), warp2/record/kept_file.py; (stdlib) time, pathlib.
#  Description:
#    LOOKING FOR WHAT STILL NEEDS DEHYDRATING AND WHAT STILL NEEDS TAGS. Each look goes on from where the last one
#    stopped, for the time it is given: (1) the state's files, a collection at a time - a file held by neither its
#    text corpus nor its kinds' packs is not dehydrated yet; (2) the KG's things, in the order of their names - a
#    thing that no tag derives has no tag yet. Nothing is changed here: what is found is counted by collection and
#    by kind of thing, with one name of each as an example, and kept in state/work/needs_tags.json for the steps
#    that dehydrate and tag (and for a person to read). When both walks reach their end the sweep is finished, its
#    totals are kept as the last whole sweep, and the next look starts again from the beginning.
#  User intention (Andrew, 2026-11-20 02:47): "The warp should try to dehydrate everything and should apply tags to
#    everything continuesly it should have a step that is just trying to look for things that need the right tags."
#    BUILD_LOG 0250n.
#    (BUILD_LOG 2378) Once the walk of the files has reached its end, the sweep says so (`files_done`) and the
#    files are not walked again until the sweep is finished: every later look is spent on the KG's things. Before,
#    each look walked all the files again to find its place (264,991 of them), that took longer than the look had,
#    and the KG's things stood at 147 from 11-27 on - the sweep could never finish.
# ============================================================================
"""One look for files not dehydrated yet and KG things with no tag yet, going on from the last look."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

KEPT = ("work", "needs_tags.json")
TAG_HEAD = "tag:"


def _fresh() -> dict:
    """Intention: a sweep not begun - nothing looked at, nothing found."""
    return {"files_at": 0, "things_at": 0, "files_seen": 0, "things_seen": 0, "not_dehydrated": {}, "no_tag": {},
            "files_done": False}


class _Held:
    """Intention: whether a file of the state is held small already - asked of its collection's text corpus and of
    its kinds' packs, each opened once for the look."""

    def __init__(self, state: Path) -> None:
        """Intention: the state; nothing opened yet."""
        self.state, self.text, self.packs = state, {}, {}

    def has(self, collection: str, name: str) -> bool:
        """Intention: held by the text corpus, or by the packs of the other kinds."""
        from warp2.corpus.convert.state_text import text_parts
        from warp2.corpus.kinds.keep import packs_of
        if collection not in self.text:
            self.text[collection] = set(text_parts(self.state, collection).where())
            self.packs[collection] = set(packs_of(self.state, "_top" if collection == "." else collection).index())
        return name in self.text[collection] or name in self.packs[collection]


def _note(found: dict, group: str, name: str) -> None:
    """Intention: one more of a group counted, the first of them kept as its example."""
    row = found.setdefault(group, {"count": 0, "example": name})
    row["count"] += 1


def _files(state: Path, sweep: dict, until: float) -> bool:
    """Intention: the state's files looked at from where the sweep stopped; whether the walk reached its end."""
    from warp2.corpus.convert.state_text import walk
    held = _Held(state)
    for at, (collection, path, _seen, _size) in enumerate(walk(state)):
        if at < sweep["files_at"]:
            continue
        if time.monotonic() >= until:
            return False
        if not held.has(collection, path.relative_to(state).as_posix()):
            _note(sweep["not_dehydrated"], collection, path.relative_to(state).as_posix())
        sweep["files_at"], sweep["files_seen"] = at + 1, sweep["files_seen"] + 1
    return True


def _things(store, sweep: dict, until: float) -> bool:
    """Intention: the KG's things looked at from where the sweep stopped, in the order of their names; whether the
    end was reached. A thing no tag derives has no tag yet; it is counted by the head of its name."""
    answer = store.things_in_order("")
    folded, new = answer["numbers"], answer["new"]
    while sweep["things_at"] < len(folded) + len(new):
        if time.monotonic() >= until:
            return False
        at = sweep["things_at"]
        name = store.name_of(folded[at]) if at < len(folded) else new[at - len(folded)]   # a name is read only when looked at
        if not name.startswith(TAG_HEAD) and not store.facts(object=name, subject_begins=TAG_HEAD):
            _note(sweep["no_tag"], name.split(":", 1)[0] if ":" in name.split("/", 1)[0] else "(a file or a path)", name)
        sweep["things_at"], sweep["things_seen"] = at + 1, sweep["things_seen"] + 1
    return True


def _worst(found: dict) -> list:
    """Intention: the group with the most found, as [name, row] lists - the look's answer is kept in the warp's
    receipts, which keep only JSON-native bodies (a tuple there stopped the whole runner, BUILD_LOG 2141)."""
    return [[group, row] for group, row in sorted(found.items(), key=lambda kv: -kv[1]["count"])[:1]]


def look(state, seconds: float) -> dict:
    """Intention: one look, for `seconds` - half on the files while their walk is not at its end, the rest on the
    KG's things; what the sweep has found so far, whether it finished, and the totals of the last whole sweep.
    Kept for the next look."""
    from warp2.store.store import Store, store_home
    state = Path(state)
    file = state.joinpath(*KEPT)
    kept = read_kept(file, lambda: {"sweep": _fresh(), "last_whole_sweep": None})
    sweep, began = kept["sweep"], time.monotonic()
    # Intention (BUILD_LOG 2378): files already walked to their end in this sweep are not walked again - the look
    # goes to the KG's things with all of its time.
    files_done = bool(sweep.get("files_done")) or _files(state, sweep, began + seconds / 2)
    sweep["files_done"] = files_done
    store = Store(store_home(state))
    try:
        things_done = _things(store, sweep, began + seconds)
    finally:
        store.close()
    said = {"finished": files_done and things_done, "files_seen": sweep["files_seen"], "things_seen": sweep["things_seen"],
            "not_dehydrated": sum(row["count"] for row in sweep["not_dehydrated"].values()),
            "no_tag": sum(row["count"] for row in sweep["no_tag"].values()),
            "worst_not_dehydrated": _worst(sweep["not_dehydrated"]), "worst_no_tag": _worst(sweep["no_tag"])}
    if said["finished"]:
        kept = {"sweep": _fresh(), "last_whole_sweep": dict(sweep, at=time.time())}
    else:
        kept["sweep"] = sweep
    write_kept(file, kept)
    return said
