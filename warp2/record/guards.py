# WARP2/warp2/record/guards.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/guards.py
#  Used by   : the loop, which chains these in front of the gate as the one
#              thing the pathway consults.
#  Uses      : warp2/record/pathway.py (for Refusal alone); stdlib ast, os.
#              warp2/improve/home.py (a self-project candidate is not a live part),
#              It does NOT import the store — a store is handed to it, so the
#              thing that refuses cannot be broken by the thing it refuses.
#  Description:
#    Preflight refusals. They stop the classes of change that caused incidents
#    before the damage rather than after it, and every one of them says what to
#    do instead — a refusal is guidance, not a dead end.
#  User intention (Andrew, 2026-08-08):
#    "all changes should be done through the harness because if not there is a
#    chance of a fail cascade where repeated wrong things change the harness
#    itself." A refusal is a user-set hard limit — the only kind allowed.
# ============================================================================
from __future__ import annotations

import ast

from warp2.record.pathway import Refusal

# Paths owned by other systems. There is no verb here that touches them.
SYSTEM_PATHS = (
    ".git", "__pycache__", "site-packages", "node_modules",
    "windows\\system32", "windows/system32", "system32",
    "program files", "programdata",
    "/etc/", "/usr/", "/bin/", "/sbin/", "/boot/", "/dev/", "/proc/", "/sys/",
)

# THE GOVERNED PARTS — WHAT THE SYSTEM MAY NOT REWRITE ABOUT ITSELF.
#
# Andrew, 2026-08-08: "all changes should be done through the harness because
# if not there is a chance of a fail cascade where repeated wrong things change
# the harness itself."
#
# That is the failure this refusal exists for, and it is worse than a bad edit.
# Every other guarantee here — the record, the stop, resource ownership, the
# score, the one write gateway — is enforced BY these files. A change to them
# is not one wrong change; it is the removal of the thing that would have
# caught the next thousand. One bad edit to this very file and every later
# write is unguarded, unrecorded and unstoppable, with nothing left able to
# notice. THAT is the cascade.
#
# So it is a HARD limit, which this tree allows only when it is a user-set
# refusal — and it is exactly that. A person may still edit any of these by
# hand; what may not happen is the system editing them while running on them.
GOVERNED_PATHS = (
    "warp2/record/",        # the pathway, the lanes, the locks, the stop
    "warp2/gate/",          # what work is allowed to be, and whether it was
    "warp2/store/schema.py",  # the vocabulary every fact is checked against
    "warp2/store/store.py",   # the one door to what is known
    "warp2/settings.py",      # the only reader of a number a person set
    "warp2/util.py",          # the four primitives everything agrees on
    "warp2/run.py",           # the entry surface, including the stop
)

# The verbs that change something. Only these are guarded — a read that is
# refused is a system that cannot look at itself.
ALTERING = frozenset({
    "write_file", "do_work", "settle_work", "derive_work", "index_tree",
    "refine_terms", "prove", "write", "remove", "restore", "move",
})


class Guards:
    """Refuse-or-pass, before anything runs, with the reason and the way out.

    Intention: one responsibility — decide whether an action may proceed, and
    if not, say why and what to do instead. Guards do not grade and do not
    score; they pass silently or they refuse.
    """

    def __init__(self, store=None, root: str = "") -> None:
        """Intention: keep the store and the root folder the guards check actions against."""
        # Intention: the store is HANDED IN, never imported. The thing that
        # refuses must not depend on the thing it refuses, or a change to the
        # store could stop the guard that would have refused that change.
        self.store = store
        self.root = str(root)

    def __call__(self, action: dict) -> None:
        """Intention: run every guard on one action. Copies are always refused; the rest run only for actions
        that change something."""
        verb = str(action.get("verb") or "")
        self.no_copy(verb)
        if verb and verb not in ALTERING and not action.get("mutating"):
            return
        self.system_paths(action)
        self.governed_paths(action)
        self.parses(action)
        self.open_questions(action)
        self.unmet_needs(action)
        self.placed(action)

    # -- the refusals --------------------------------------------------------

    def no_copy(self, verb: str) -> None:
        """There is no copy verb.

        Intention: Andrew's rule, kept as a refusal rather than as an absence.
        Copying is how stale state bled into new data — the copy succeeded, the
        delete did not, and two versions of one thing were both true. Write the
        new thing explicitly, or preserve the old one.
        """
        if verb.lower() in ("copy", "cp", "duplicate"):
            raise Refusal(
                "there is no copy verb: copying is how stale state bled into "
                "new data. Write the new thing explicitly, or preserve the old "
                "one and restore it.")

    def system_paths(self, action: dict) -> None:
        """Refuse an altering verb aimed at a path another system owns."""
        for path in _paths(action):
            low = path.lower()
            hit = next((mark for mark in SYSTEM_PATHS if mark in low), None)
            if hit:
                raise Refusal(
                    f"refused: {path!r} is owned by another system (it matched "
                    f"{hit!r}). There is no verb here that touches it.")

    def governed_paths(self, action: dict) -> None:
        """Refuse a change to the parts that govern the change.

        Intention: THE FAIL CASCADE, AND IT IS THE ONE HARD LIMIT HERE. The
        refusal names a person as the way forward, because this is a limit on
        the SYSTEM, not on Andrew.
        """
        from warp2.improve.home import in_self_project
        for path in _paths(action):
            low = str(path).replace("\\", "/").lower()
            # Intention (Andrew, 2026-09-25): A CANDIDATE IN THE SELF PROJECT
            # IS NOT THE LIVE PART. projects/_warp_self/warp2/record/x.py changes
            # nothing that governs this run; it is proven there and swapped in
            # only at the next start, with no run live (warp2/improve/).
            if in_self_project(low):
                continue
            hit = next((mark for mark in GOVERNED_PATHS if mark in low), None)
            if hit:
                raise Refusal(
                    f"refused: {path!r} is part of what governs this action "
                    f"(it matched {hit!r}). Changing it from inside a run is how "
                    f"one wrong edit becomes an unguarded cascade — every later "
                    f"write would be unrecorded and unstoppable, with nothing "
                    f"left able to notice. A person edits these by hand, with "
                    f"the system stopped.")

    def parses(self, action: dict) -> None:
        """Refuse a Python file that will not parse, before it is written.

        Intention: one file that will not import stops collection for
        everything after it. The gate's own clause says the same thing to a
        model; this says it to any caller at all, including the ones that never
        go near a model.
        """
        content = action.get("content")
        if not isinstance(content, str):
            return
        if not any(str(path).endswith(".py") for path in _paths(action)):
            return
        try:
            ast.parse(content)
        except SyntaxError as exc:
            raise Refusal(f"refused: that python will not parse — "
                          f"{exc.msg} at line {exc.lineno}") from None

    def open_questions(self, action: dict) -> None:
        """Refuse an altering action on something a person has an open question about.

        Intention: WHEN A PERSON HAS ASKED SOMETHING, NOTHING MOVES UNTIL THEY
        ANSWER. WARP's version blocked on models conflicting over what the user
        intended; this one is simpler and stronger — it is Andrew's own hold, and
        the system may not work around it by doing the work anyway.
        """
        if self.store is None:
            return
        for target in _targets(action):
            for row in self._blocking("user_question", target):
                raise Refusal(
                    f"refused: {target!r} is held by an open question — "
                    f"{row['text']!r}. Answer it first "
                    f"(warp2.run question answer {row['id']} <your answer>).")

    def placed(self, action: dict) -> None:
        """Refuse a write to a file the store cannot say anything about.

        Intention: ROW 5.4 — "a thing not yet fully placed". WARP had this and
        **IT NEVER FIRED ONCE** in 52,412 recorded events, while the repair it
        was meant to trigger ran 707 times. The reason is two early returns:
        `if kind not in MODEL_AUTHORED_KINDS: return None` and `if node is
        None: return None` — the second unbounded, because "not every target is
        a graph node". A guard with an escape hatch is not a guard, so this one
        has none: it applies to writing a file, always, and the only way past
        it is to place the thing.

        PLACED MEANS THE STORE CAN SAY WHAT THIS IS PART OF — that something
        contains it, or defines something in it, or describes it. Three
        independent answers, any one of which is enough, all of which the tree
        already produces by indexing. A file it has never seen is one nothing
        reaches, and writing to it is authoring blind.

        It names WHICH placements are missing, because a refusal that cannot be
        acted on is a dead end.
        """
        if self.store is None:
            return
        if str(action.get("verb") or "") != "write_file":
            return
        for target in _targets(action):
            if not str(target).endswith(".py"):
                continue
            found = self.placement(target)
            if found["placed"]:
                continue
            # Intention: a file the tree has never indexed AT ALL is new work,
            # not unplaced work — refusing every first write would mean nothing
            # could ever be created. What is refused is writing to a thing the
            # store has seen and still cannot place, which is the state WARP's
            # repair kept finding and its guard never acted on.
            if not found["known"]:
                continue
            raise Refusal(
                f"refused: {target!r} is not placed — {found['missing']}. "
                f"Index the tree or describe it first "
                f"(warp2.run go raises the work to do it).")

    def placement(self, target: str) -> dict:
        """The three ways the store can say what a thing is part of.

        Intention: any one is enough. A file reached by structure, or reached
        by a term, or holding something the tree can name, is a file that is in
        the tree rather than beside it.
        """
        contained = bool(self.store.current(relation="contains", obj=str(target)))
        defines = bool(self.store.current(subject=str(target), relation="defines"))
        described = bool(self.store.current(relation="derives", obj=str(target)))
        known = bool(self.store.current(subject=str(target)))
        missing = [name for name, got in
                   (("nothing contains it", contained),
                    ("it defines nothing the tree can name", defines),
                    ("no term reaches it", described)) if not got]
        return {"placed": contained or defines or described, "known": known,
                "contained": contained, "defines": defines, "described": described,
                "missing": "; ".join(missing) or "it is placed"}

    def unmet_needs(self, action: dict) -> None:
        """Refuse an altering action on something with an unanswered required need.

        Intention: building on a thing that is known to be unknown. The need was
        raised because a stated intention asked something nobody here knows;
        going ahead anyway spends the work on a guess.
        """
        if self.store is None:
            return
        for target in _targets(action):
            for row in self._blocking("required_need", target):
                raise Refusal(
                    f"refused: {target!r} is waiting on required research — "
                    f"{row['text']!r}. Answer or set down that need first.")

    # Intention: one query shape for both holds, so a third kind of hold is one
    # constant rather than a third copy of this walk.
    def _blocking(self, kind: str, target: str) -> list:
        held = []
        for fact in self.store.current(relation="derives", obj=target):
            subject = fact["subject"]
            if _text(self.store, subject, "kind") != kind:
                continue
            if _text(self.store, subject, "state") != "open":
                continue
            held.append({"id": subject,
                         "text": _text(self.store, subject, "question")})
        return held


# Intention: one chain, built in one place, so the pathway still has exactly
# ONE guard plugged into it and nothing can be half-applied. Order matters:
# the cheap structural refusals come before anything that reads the store.
def chain(*guards):
    """One callable that runs each guard in turn and stops at the first refusal."""
    kept = [guard for guard in guards if guard is not None]

    def guarded(action: dict) -> None:
        """Intention: run each kept guard in order; the first that refuses stops the action."""
        for guard in kept:
            guard(action)

    guarded.guards = tuple(kept)
    return guarded


# Intention: every place a path can hide in an action, read once. A guard that
# checks `path` and misses `writes` is a guard with a door in it.
# Intention: A WORK ITEM'S NAME IS NOT A PATH IT TOUCHES. The id of a unit of
# work carries what the work is ABOUT — `work:describe:warp2/record/locks.py` —
# and that read as a path here, so the governed-path guard refused the action
# that SETTLES the unit. MEASURED by a dry run on a copy of the live state,
# 2026-09-04: that item could then never be settled, never counted an attempt
# and never sank, so the loop handed it back on every pass for ever. It is the
# same shape as the stall `next(can_do=...)` exists to prevent, one layer down.
#
# THE HARD LIMIT IS UNCHANGED, because it never rested on this: an action that
# actually alters a file names that file in `path`, `writes` or `produced`, and
# those are read below exactly as before. Describing a thing is not writing to
# it, and a guard that cannot tell the two apart is the system unable to look
# at itself — which this file's own comment on ALTERING already says.
# Intention: a `work:` id names a UNIT, not a file. One reading, so the two
# guards below cannot disagree about what counts as a path.
def _is_a_work_subject(value: str) -> bool:
    return str(value).startswith("work:")


# Intention: the files an action would actually touch — read from where a write
# is named, never from the name of the unit of work that occasioned it. The
# measurement and the reasoning are in the block above.
def _paths(action: dict) -> list:
    found = []
    for key in ("path", "source", "destination", "target"):
        value = action.get(key)
        if isinstance(value, str) and not _is_a_work_subject(value) and (
                "/" in value or "\\" in value or value.endswith(".py")):
            found.append(value)
    for key in ("writes", "produced"):
        many = action.get(key) or ()
        if isinstance(many, str):
            many = (many,)
        # Intention: THE SAME RULE ON THIS SIDE. A `work:` id is a unit, not a
        # file, wherever it is named — `do_work` declares what it produced, and
        # for a kind that makes no file that is the unit itself. Skipping work
        # subjects in the loop above and not in this one refused exactly the
        # actions the first fix was written for.
        found.extend(str(one) for one in many
                     if not _is_a_work_subject(one)
                     and ("/" in str(one) or "\\" in str(one)))
    return found


# Intention: what the action is ABOUT, which is not the same as where it
# writes. A hold is on a thing, and the thing may have no path at all.
def _targets(action: dict) -> list:
    found = []
    for key in ("target", "subject", "about"):
        value = action.get(key)
        if isinstance(value, str) and value:
            found.append(value)
            # A unit of work is about its own target as well as about itself.
            if value.startswith("work:") and value.count(":") >= 2:
                found.append(value.split(":", 2)[2])
    for one in (action.get("produced") or ()):
        if isinstance(one, str) and one:
            found.append(one)
    return found


# Intention: one attribute of one subject, read as text. A fact that is not
# there reads as "", because a caller asking what something says should not
# have to know the difference between silent and absent.
def _text(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""
