# WARP2/warp2/projects/runs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/runs.py
#  Used by   : warp2/projects/ingest.py (states what a run did),
#              warp2/run.py (`projects`, which shows it back).
#  Uses      : warp2/store/store.py (the one door — a run is facts like
#              everything else). Deliberately NOT warp2/store/index.py: see
#              MADE_DIGEST below for why a run's artifacts are not addressed by
#              the indexer's attribute.
#  Description:
#    What a project's run WAS, as facts. A run is a subject the project
#    contains; its standing is attributes, so the store's ordinary time
#    handling gives the run its history without a second mechanism; and the
#    large things it made are named by path and content digest rather than
#    copied into the record.
#  User intention (Andrew, 2026-09-07):
#    "All actions made with them or on them are placed into the kg it should
#    also have there versions and history."
#    And, asked where a run's evidence should live, he chose SPLIT BY KIND:
#    the small things — measurements, status, parameters, the identity of a
#    checkpoint — into the record; images and weights stay where they are and
#    are referred to by hash. So this file states claims, never payloads.
#  Principles: Smooth — a fact is stated when a value MOVES, so a run that
#    changes nothing costs nothing and one that changes constantly is sampled
#    at the caller's cadence rather than clipped by a cap. Clean — the store
#    ends the old attribute rather than editing it, so "what did this run look
#    like an hour ago" stays answerable for ever.
# ============================================================================
from __future__ import annotations

# The attribute a thing a run made is identified by. Intention: NOT the
# indexer's `content_digest`, and the difference is the standing rule rather
# than a preference. The indexer states `content_digest` for every file it
# walks; if a run ever wrote a `.py` into its own directory, two writers would
# hold one attribute of one subject — which is exactly the defect the
# 2026-09-04 audit measured on 118 subject/attribute pairs, where the gate read
# the first of five live answers. One writer per attribute, so this one is its
# own. It is also the honest name: for a folder this is the digest of a
# LISTING, and calling that the digest of its content would be a small lie in a
# store whose whole promise is that what comes out is what went in.
MADE_DIGEST = "made_digest"

# What a run is, in the store's vocabulary. Named here once because the loop,
# the ingest and anything that later asks "what has this project done" must all
# spell it the same way.
KIND = "run"

# The attributes a run carries. Intention: THIS LIST IS WHAT DURABLE MEANS. A
# run's message and its stage change every few seconds; its identity, its
# status and what it measured are what somebody will ask about next week. The
# momentary half belongs to the action lane, which is the journal, and putting
# it here instead is how a fact lane turns into a log.
STANDING = ("status", "started", "updated", "ended", "attempts", "note", "snapshot")


# Intention: one address for a run, derived from its project's own subject so
# that the slug is owned by warp2/store/projects.py and spelled nowhere else.
def subject_of(project: str, name: str) -> str:
    """The store subject for one run of one project."""
    slug = str(project).split(":", 1)[-1]
    return f"run:{slug}/{name}"


class Runs:
    """A project's runs, as things the store knows about.

    Intention: WITHOUT THIS THE MACHINE CANNOT SEE ITS OWN PROJECTS WORKING. On
    2026-09-07 CENTERING_IMAGE had a run that had read `running` for thirteen
    hours after its last update and another that had died on WinError 5, and
    both were invisible to everything except a person opening a JSON file by
    hand.
    """

    def __init__(self, store) -> None:
        """Intention: keep the store that project runs are written to and read from."""
        self.store = store

    # -- writing -------------------------------------------------------------

    # Intention: STATE WHAT MOVED, AND NOTHING ELSE. Asserting an unchanged
    # attribute is not free — it ends the old fact and writes a new one — so a
    # sampler calling this every pass would fill the lane with a run's status
    # not changing. The comparison is on the stored text because that is what
    # the store will hold either way.
    def note(self, project: str, name: str, standing: dict) -> dict:
        """State a run's identity and whatever part of its standing has moved."""
        subject = subject_of(project, name)
        stated = []
        for attr, value in (("kind", KIND), ("project", str(project)), ("run_id", str(name))):
            if self._changed(subject, attr, value):
                self.store.assert_fact(subject, "has", attr=attr, value=value)
                stated.append(attr)
        # Intention: the project CONTAINS its runs, as a relation and not only
        # as an attribute, because that is the edge a structural walk from
        # `project:x` follows. The same lesson as the project's own home edge:
        # a string nothing walks joins nothing to anything.
        held = [fact["object"] for fact
                in self.store.current(subject=str(project), relation="contains")]
        if subject not in held:
            self.store.assert_fact(str(project), "contains", subject)
            stated.append("contains")
        for attr in STANDING:
            if attr not in standing:
                continue
            value = standing[attr]
            if value in (None, "") or not self._changed(subject, attr, value):
                continue
            self.store.assert_fact(subject, "has", attr=attr, value=value)
            stated.append(attr)
        for attr, value in sorted((standing.get("measured") or {}).items()):
            # Intention: a measurement is a fact ABOUT the run and is kept
            # apart from its standing so that a project inventing a metric
            # called `status` cannot overwrite whether the run is alive.
            where = f"measured_{attr}"
            if self._changed(subject, where, value):
                self.store.assert_fact(subject, "has", attr=where, value=value)
                stated.append(where)
        return {"run": subject, "stated": stated}

    # Intention: THE BIG THINGS STAY WHERE THEY ARE. A checkpoint or an image
    # is named by its path and its content digest, and the run it came out of
    # is stated with `derives` — "SUBJECT was produced from OBJECT" — so the
    # lineage reads in the direction the schema defines. This is Andrew's split
    # by kind, mechanically: the claim enters the record, the bytes do not.
    def refer(self, project: str, name: str, path: str, digest: str,
              kind: str = "artifact") -> dict:
        """Name a thing a run made, by where it is and what it hashes to."""
        subject = subject_of(project, name)
        where = str(path)
        stated = []
        for attr, value in ((MADE_DIGEST, str(digest)), ("kind", str(kind))):
            if self._changed(where, attr, value):
                self.store.assert_fact(where, "has", attr=attr, value=value)
                stated.append(attr)
        produced = [fact["object"] for fact
                    in self.store.current(subject=where, relation="derives")]
        if subject not in produced:
            self.store.assert_fact(where, "derives", subject)
            stated.append("derives")
        return {"artifact": where, "run": subject, "stated": stated}

    # -- reading -------------------------------------------------------------

    # Intention: a project's runs, newest last, read off the same `contains`
    # edge the areas are read off. Decided by the subject's prefix rather than
    # by position, exactly as `Projects.areas` does, so a third kind of thing
    # hung on `contains` later is ignored here instead of reported as a run
    # with no status.
    def of(self, project: str) -> list:
        """Every run of a project, with its standing."""
        found = []
        for fact in self.store.current(subject=str(project), relation="contains"):
            subject = str(fact["object"] or "")
            if not subject.startswith("run:"):
                continue
            found.append(self.standing(subject))
        return sorted(found, key=lambda row: (row.get("started") or "", row["run"]))

    # Intention: everything currently true of one run, as a plain mapping, so
    # a reader never has to know that a measurement is stored under a prefix.
    def standing(self, run: str) -> dict:
        """What is true of one run right now."""
        out = {"run": str(run), "measured": {}}
        for fact in self.store.current(subject=str(run)):
            attr = fact.get("attr")
            if not attr:
                continue
            if str(attr).startswith("measured_"):
                out["measured"][str(attr)[len("measured_"):]] = fact["value"]
            else:
                out[str(attr)] = fact["value"]
        return out

    # Intention: one comparison, in one place, on the text the store will hold.
    # A float that arrives as 0.15 and comes back as "0.15" must read as
    # unchanged, or every pass restates every measurement.
    def _changed(self, subject: str, attr: str, value: object) -> bool:
        current = self.store.current(subject=subject, attr=attr)
        return not current or str(current[0]["value"]) != str(value)
