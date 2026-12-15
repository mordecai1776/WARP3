# WARP3/warp2/webs/new_web_split.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/new_web_split.py
#  Used by   : warp2/webs/meaning_webs.py (write).
#  Uses      : warp2/record/kept_file.py (the kept file is read and written only through it).
#  Description:
#    Each meaning web found this turn whose name was not a meaning web's name
#    last turn says what it is beside the old webs, by its tags:
#      narrower      - it holds all of one old web's tags and more: a finer
#                      cut of that web (fewer things, more said of them);
#      wider         - its tags sit inside one old web's tags: a more general
#                      web than one there already;
#      joins         - every tag of it was in some old web, but no one old web
#                      held them all: it joins what was apart;
#      some_new_tags - some of its tags were in no old web;
#      all_new_tags  - none of its tags was in any old web.
#    Beside it: its nearest old web (most tags shared), how many things the
#    new webs hold that no old web held, and how many of LAST turn's new
#    webs were found again this turn (a web found once and gone next turn is
#    weather, not growth). One line per new web is kept in
#    state/webs/meaning_new_webs.json; the record carries the counts.
#    Tags are compared as the web's name gives them (a tag's prefix is not
#    kept on the name), so two tags that differ only by prefix count as one.
#    So the kind counts carry their own error size, each new web says whether
#    one of its tags may be such a pair: its name shows the tag twice, or this
#    turn's webs hold the tag under more than one prefix (BUILD_LOG 2955,
#    Muse 3781). That is "possible": the old webs keep only their names.
#    Per kind, the record files new, marked and unmarked side by side, so the
#    kind's count is a range on the face (unmarked low, all new high); a kind
#    with more marked than unmarked is not trusted as a number (BUILD_LOG
#    2957, Muse 3784).
#  User intention (Andrew, 2026-12-13): "The concepts should fire in layers
#    and they should feed into each other ... they should form trees that
#    funnel into bigger concepts." Whether the webs grow by new meaning or by
#    finer cuts of the old is asked of the record, not guessed (Muse 3778).
# ============================================================================
from __future__ import annotations

import time
from pathlib import Path

FILE = "meaning_new_webs.json"
KINDS = ("narrower", "wider", "joins", "some_new_tags", "all_new_tags")


def forms_of(intents) -> dict:
    """Intention: each tag as a web's name gives it -> every whole tag (prefix and all) this turn's webs held
    under it (BUILD_LOG 2955, Muse 3781)."""
    forms: dict = {}
    for intent in intents:
        for whole in intent:
            forms.setdefault(str(whole).split(":", 1)[-1], set()).add(str(whole))
    return forms


def may_collide(name: str, forms: dict) -> bool:
    """Intention: True when one of a web's tags may be two tags that differ only by prefix: the name shows the tag
    twice (meaning_webs._name keeps repeats), or this turn's webs hold it under more than one prefix."""
    parts = [t for t in str(name).split(", ") if t]
    return len(parts) != len(set(parts)) or any(len(forms.get(t, ())) > 1 for t in parts)


def kind_ranges(lines: list) -> dict:
    """Intention: per kind, new / marked (prefix_collision) / unmarked side by side, the range low (unmarked) to
    high (all new), and whether the kind's count may be read as a number (marked not more than unmarked); the
    range is a floor on folds, not exact: a fold against an old web is not seen (BUILD_LOG 2957, Muse 3784)."""
    out = {}
    for k in KINDS:
        new = sum(1 for x in lines if x["kind"] == k)
        marked = sum(1 for x in lines if x["kind"] == k and x.get("prefix_collision"))
        out[k] = {"new": new, "marked": marked, "unmarked": new - marked, "low": new - marked, "high": new,
                  "number_trusted": marked <= new - marked}
    return out


def tags_of(name: str) -> frozenset:
    """Intention: a web's tags as its name gives them (meaning_webs._name joins them with ", ")."""
    return frozenset(t for t in str(name).split(", ") if t)


class NewWebSplit:
    """Intention: tell, for each web new this turn, which kind of new it is beside last turn's webs."""

    def __init__(self, old_names) -> None:
        """Intention: last turn's meaning webs, by name, and every tag any of them held."""
        self.old = {n: tags_of(n) for n in set(old_names)}
        self.old_tags = frozenset().union(*self.old.values()) if self.old else frozenset()

    def nearest(self, tags: frozenset) -> tuple:
        """Intention: (old name, tags shared) of the old web sharing most tags; fewer tags of its own breaks a tie."""
        best, key = "", (0, 0)
        for name, old in self.old.items():
            shared = len(tags & old)
            if shared and (shared, -len(old)) > key:
                best, key = name, (shared, -len(old))
        return best, key[0]

    def kind(self, tags: frozenset) -> str:
        """Intention: one of KINDS for a new web's tags."""
        if any(old < tags for old in self.old.values()):
            return "narrower"
        if any(tags < old for old in self.old.values()):
            return "wider"
        held = tags & self.old_tags
        if not held:
            return "all_new_tags"
        return "joins" if held == tags else "some_new_tags"

    def judge(self, names: list, forms: dict | None = None) -> list:
        """Intention: one line per web new this turn (its name was no old web's name); with `forms` (forms_of),
        each line also says whether its tags may hold a prefix pair."""
        lines = []
        for name in names:
            if name in self.old:
                continue
            tags = tags_of(name)
            near, shared = self.nearest(tags)
            line = {"name": name, "kind": self.kind(tags), "nearest": near, "shared_tags": shared,
                    "tags": len(tags)}
            if forms is not None:
                line["prefix_collision"] = may_collide(name, forms)
            lines.append(line)
        return lines


class NewWebRecord:
    """Intention: the kept file of last turn's new webs, read for 'found again' and written with this turn's."""

    def __init__(self, state_dir) -> None:
        """Intention: read once, at the start of the turn, through the kept-file door (warp2/record/kept_file.py):
        no file is a first turn; a file that cannot be read stops the turn with the reason, before any web is
        touched, and is left as it is."""
        from warp2.record.kept_file import read_kept
        self.path = Path(state_dir) / "webs" / FILE
        self.kept = read_kept(self.path, None)

    def last_new(self) -> set:
        """Intention: the names new last turn; none on a first turn."""
        return set() if self.kept is None else {line["name"] for line in self.kept["new"]}

    def last_names(self):
        """Intention: every web's name found last turn, or None on a first turn. Exact, where the web table may
        hold fewer: several webs found under one standing id keep only the last one's name."""
        return None if self.kept is None else list(self.kept["names"])

    def keep(self, lines: list, counts: dict, names: list) -> None:
        """Intention: written whole under a temporary name and moved in, so a cut write never leaves half a file."""
        from warp2.record.kept_file import write_kept
        write_kept(self.path, {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "counts": counts,
                               "new": lines, "names": sorted(set(names))}, indent=1)


def split(record: NewWebRecord, table_names, found_names: list, unheld, forms: dict | None = None) -> dict:
    """Intention: the counts for the record; the lines are kept in the file.
    `record` was read at the start of the turn; `table_names` are the meaning webs' names in the web table before
    this turn cleared it (used only on a first turn); `unheld(new_names)` counts the things the new webs hold that
    no old web held; `forms` (forms_of this turn's webs) lets each new web say whether its tags may hold a prefix
    pair, counted as possible_prefix_collisions."""
    started = time.monotonic()
    was_new = record.last_new()
    kept = record.last_names()
    old_names = kept if kept is not None else list(table_names)
    lines = NewWebSplit(old_names).judge(found_names, forms)
    found = set(found_names)
    counts = {"new": len(lines), **{k: sum(1 for x in lines if x["kind"] == k) for k in KINDS},
              "things_no_old_web_held": int(unheld({x["name"] for x in lines})),
              "old_from": "the kept file" if kept is not None else "the web table",
              "last_turns_new": len(was_new), "last_turns_new_found_again": len(was_new & found),
              "by": "tags as the web's name gives them (no prefix)"}
    if forms is not None:
        # Intention (BUILD_LOG 2955, Muse 3781): the kind counts carry their own error size.
        counts["possible_prefix_collisions"] = sum(1 for x in lines if x["prefix_collision"])
        counts["possible_prefix_collisions_by_kind"] = {
            k: sum(1 for x in lines if x["kind"] == k and x["prefix_collision"]) for k in KINDS}
        counts["by_kind_range"] = kind_ranges(lines)
    record.keep(lines, counts, found_names)
    counts["seconds"] = round(time.monotonic() - started, 3)
    return counts
