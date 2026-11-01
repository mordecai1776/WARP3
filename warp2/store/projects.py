# WARP2/warp2/store/projects.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/projects.py
#  Used by   : the loop, which derives build work from the areas of a project;
#              a person, through `python -m warp2.run projects`.
#  Uses      : warp2/store/store.py (a project is facts like everything else),
#              warp2/util.py.
#  Description:
#    What the system is building, and what for. A project is a name, a home,
#    and the areas it is made of; an area is a stated intention with a place to
#    put the thing that realises it.
#  User intention (Andrew, 2026-07-12):
#    "Place all projects like APEX in folders in the warp folder." "It goes
#    into the kg like everything else." The card is the readable face; the
#    facts are the truth.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.util import now_iso

# Where projects live, relative to the tree. The gate's `may_write` patterns
# are written against this name, so it is stated once and read from here.
PROJECTS = "projects"

# The readable face of a project. A person opening the folder should not have
# to run anything to find out what it is.
CARD = "_project.md"

OPEN = "open"
HELD = "held"
# Intention: an area a person took out of the tree on purpose (its artifact
# moved to archive/ with a RETIRED.json saying why). It is not unbuilt work.
RETIRED = "retired"
DONE = "done"


class Projects:
    """The things being built, and the areas each one is made of.

    Intention: THIS IS WHAT TURNS THE LOOP OUTWARD. Without it the loop indexes
    its own tree and derives work about itself, which is a system that improves
    its own scaffolding forever. An area is a stated intention with a home, and
    an area with no artifact is the first real reason to build anything.
    """

    def __init__(self, store, root) -> None:
        """Intention: keep the store and the root folder project files are found under."""
        self.store = store
        self.root = Path(root)

    # -- opening -------------------------------------------------------------

    def open(self, name: str, intention: str = "", source: str = "") -> dict:
        """Register a project and write its readable card.

        Intention: the facts and the card are written together, so a project
        cannot exist in the store without a person being able to see it in the
        folder — and cannot exist in the folder without the store knowing.
        """
        subject = _project(name)
        home = self.home(name)
        home.mkdir(parents=True, exist_ok=True)
        self.store.assert_fact(subject, "has", attr="kind", value="project")
        self.store.assert_fact(subject, "has", attr="name", value=str(name))
        self.store.assert_fact(subject, "has", attr="home", value=self._relative(home))
        # Intention: THE PROJECT IS JOINED TO ITS FOLDER, AS A RELATION AND NOT
        # ONLY AS AN ATTRIBUTE. `home` is a string: nothing walks it. The
        # indexer already states `folder contains file` for every file it
        # reads, so this one edge is the whole join between what a project IS
        # and what a project is MADE OF — without it the structural walk from
        # `project:x` reaches nothing, which is exactly what the 2026-08-31
        # live run measured: a context slice of 40 facts, every one of them
        # queue bookkeeping, handed to a model asked to write a test.
        self.store.assert_fact(subject, "contains", self._relative(home))
        self.store.assert_fact(subject, "has", attr="state", value=OPEN)
        self.store.assert_fact(subject, "has", attr="opened", value=now_iso())
        if intention:
            self.store.assert_fact(subject, "has", attr="user_intention", value=intention)
        if source:
            self.store.assert_fact(subject, "has", attr="source", value=str(source))
        self.write_card(name)
        return {"project": subject, "home": self._relative(home)}

    def add_area(self, project: str, area: str, intention: str,
                 artifact: str = "") -> dict:
        """An area is a stated intention with a place to put the thing.

        Intention: the intention is not decoration. It is what the gate's
        `realizes_the_intention` clause checks the artifact against — the
        measured failure being the first file WARP ever built, which passed
        every clause and had nothing to do with what it was for.
        """
        # Intention: AN AREA OF A PROJECT NOBODY OPENED IS NOT AN AREA. Found
        # by typing the two commands in the wrong order: the first failed, the
        # second happily made an area belonging to nothing, and the listing
        # then showed no projects while the folder held a card. A thing that
        # can be half-created is a thing somebody will half-create.
        if not self.store.current(subject=_project(project), attr="kind"):
            raise KeyError(f"there is no project called {project!r} — open it first")
        subject = _area(project, area)
        where = artifact or f"{self._relative(self.home(project))}/{_slug(area)}.py"
        self.store.assert_fact(subject, "has", attr="kind", value="area")
        self.store.assert_fact(subject, "has", attr="name", value=str(area))
        self.store.assert_fact(subject, "has", attr="user_intention", value=str(intention))
        self.store.assert_fact(subject, "has", attr="artifact", value=where)
        self.store.assert_fact(subject, "has", attr="state", value=OPEN)
        self.store.assert_fact(_project(project), "contains", subject)
        # Intention: the ARTIFACT carries the intention too, because that is
        # the subject the gate and the loop will be looking at when the time
        # comes. A fact stated only about the area would never reach them.
        self.store.assert_fact(where, "has", attr="user_intention", value=str(intention))
        self.store.assert_fact(where, "has", attr="for_area", value=subject)
        # User intention (Andrew, 2026-09-27): Skills and automated warp engine areas
        # belong to the warp tasks pathway and must never be attributed to user.
        is_user = (project not in ("skills", "recursive_self_improvement_lab", "image_video_to_blender", "photogrammetry_to_blender_adoption", "game_builder", "game_player")) and any(
            str(f.get("value", "")).lower() == "user"
            for f in self.store.current(subject=_project(project), attr="requested_by")
        )
        self.store.assert_fact(where, "has", attr="requested_by", value="user" if is_user else "warp")
        self.store.assert_fact(where, "has", attr="until_it_passes", value="true")
        self.write_card(project)
        return {"area": subject, "artifact": where}

    def retire_area(self, area: str, why: str) -> dict:
        """Mark one area as taken out on purpose, and say why.

        Intention: an area whose artifact is missing is normally the first
        reason to build something. One a person moved to archive/ is the
        opposite, and without this the loop would build the thing again. The
        reason goes on the area AND on its artifact, because the work
        detectors look at the artifact.
        """
        self.store.assert_fact(area, "has", attr="state", value=RETIRED)
        self.store.assert_fact(area, "has", attr="retired_because", value=str(why))
        artifact = _text(self.store, area, "artifact")
        if artifact:
            self.store.assert_fact(artifact, "has", attr="retired_because", value=str(why))
        return {"area": area, "state": RETIRED, "artifact": artifact}

    def hold(self, project: str, why: str) -> dict:
        """Intention: set a project aside with its reason, without calling it finished or removing it."""
        # Intention: a project can be set aside without being finished or
        # deleted, and the reason travels with it. WARP had no way to say
        # "not now" that was not "never".
        self.store.assert_fact(_project(project), "has", attr="state", value=HELD)
        self.store.assert_fact(_project(project), "has", attr="held_because", value=str(why))
        return {"project": _project(project), "state": HELD}

    def join_homes(self) -> dict:
        """State `project contains <its folder>` for every known project.

        Intention: THE BACKFILL IS PART OF THE MECHANISM, NOT A SCRIPT. Six
        projects were opened before `open` stated this edge, and a repair that
        lives in a one-off script is a repair that will not have been run on
        the next machine. Asserting a claim that is already true costs one
        fact, so this is safe to call on every index pass and needs no memory
        of whether it has run.
        """
        joined = []
        for name in self.names():
            subject = _project(name)
            where = self._relative(self.home(name))
            already = [fact["object"] for fact
                       in self.store.current(subject=subject, relation="contains")]
            if where in already:
                continue
            self.store.assert_fact(subject, "contains", where)
            joined.append(where)
        return {"projects": len(self.names()), "joined": joined}

    # -- reading -------------------------------------------------------------

    def names(self) -> list:
        """Intention: the name of every project in the store, sorted, leaving out any with no name."""
        found = []
        # Intention (BUILD_LOG 932): one narrow question, not every kind row in the store.
        for fact in self.store.current(attr="kind", value="project"):
            found.append(_text(self.store, fact["subject"], "name"))
        return sorted(name for name in found if name)

    def areas(self, project: str) -> list:
        """Every area of a project, with what it is for and where it goes."""
        out = []
        for fact in self.store.current(subject=_project(project), relation="contains"):
            subject = str(fact["object"] or "")
            # Intention: a project contains its areas AND its folder, and only
            # one of those is an area. Decided by the name rather than by
            # position, so a third kind of thing hung on `contains` later is
            # ignored here rather than silently reported as an area with no
            # intention and no artifact.
            if not subject.startswith("area:"):
                continue
            out.append({
                "area": subject,
                "name": _text(self.store, subject, "name"),
                "intention": _text(self.store, subject, "user_intention"),
                "artifact": _text(self.store, subject, "artifact"),
                "state": _text(self.store, subject, "state"),
                "built": self.built(_text(self.store, subject, "artifact")),
                # Intention: BOTH READINGS, BECAUSE THEY ARE DIFFERENT
                # QUESTIONS. `built` is about the disk and the card reports it.
                # `realised` is whether the area's intention has been met, and
                # it is the one the work detector must read.
                "realised": self.realised(_text(self.store, subject, "artifact")),
            })
        return sorted(out, key=lambda row: row["name"])

    def built(self, artifact: str) -> bool:
        """Intention: whether the artifact file is on disk under the root; it does not say who built it."""
        # Intention: BUILT MEANS THE FILE IS THERE. Not that a fact says so —
        # the store can hold a claim that the disk does not agree with, and
        # every question this class answers is really a question about the
        # disk. This is what the CARD reports, and it is honest for that: a
        # reader looking at a folder wants to know whether the file is there.
        # It is NOT the question "has this area been built" — see `realised`.
        if not artifact:
            return False
        return (self.root / artifact).is_file()

    def realised(self, artifact: str) -> bool:
        """Whether an area's artifact has actually been built, not just named.

        Intention: read `realises` below for why this is a different question
        from `built`. Kept as a method so a caller holding a Projects does not
        have to find the root a second time.
        """
        return realises(self.store, artifact, base=self.root)[0]

    def home(self, name: str) -> Path:
        """Intention: the folder a project's files live in, under the root's projects folder."""
        return self.root / PROJECTS / _slug(name)

    def state(self, project: str) -> dict:
        """Where a project stands: areas, how many are built, and what is open."""
        areas = self.areas(project)
        built = [row for row in areas if row["built"]]
        return {"project": project, "areas": len(areas), "built": len(built),
                "share_built": round(len(built) / len(areas), 3) if areas else 0.0,
                "state": _text(self.store, _project(project), "state"),
                "intention": _text(self.store, _project(project), "user_intention")}

    # -- the readable face ---------------------------------------------------

    def write_card(self, project: str) -> Path:
        """The card a person reads when they open the folder.

        Intention: WARP's rule, kept — the card is the live readable face and
        the store is the truth. It is rewritten from the facts every time, so
        it can never say something the store does not.
        """
        home = self.home(project)
        home.mkdir(parents=True, exist_ok=True)
        standing = self.state(project)
        lines = [f"# Project: {project}", "",
                 f"**Path:** {self._relative(home / CARD)}", ""]
        if standing["intention"]:
            lines += [f"- **What it is for:** {standing['intention']}"]
        lines += [f"- **State:** {standing['state'] or OPEN}",
                  f"- **Areas:** {standing['areas']} "
                  f"({standing['built']} files present, {standing['share_built']:.0%})",
                  "- File presence does not establish passing tests, integration, or project acceptance.",
                  "",
                  "| Area | What it is for | Artifact | File present |",
                  "|---|---|---|---|"]
        for row in self.areas(project):
            lines.append(f"| {row['name']} | {row['intention']} | "
                         f"`{row['artifact']}` | {'yes' if row['built'] else 'no'} |")
        lines += ["",
                  "This card is written from the store every time it changes, so it "
                  "cannot say something the store does not."]
        path = home / CARD
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def _relative(self, path: Path) -> str:
        """Intention: a path written relative to the root, or as given when it is not under the root."""
        try:
            return Path(path).resolve().relative_to(self.root.resolve()).as_posix()
        except (OSError, ValueError):
            return str(path)


# Intention: THE ONE OWNER OF "WHICH FILE WOULD A TEST BE WRITTEN AGAINST".
# The loop asks it to name the artifact in an obligation; the sourcing asks it
# whether there is anything to test at all. Those two must never be able to
# disagree — a detector that raises work the gate will refuse is the whole of
# the 2026-08-31 defect — so the rule lives here once, beside the projects and
# their homes, and both callers read it rather than each keeping a copy.
#
# The choice is evidence, not preference: the home says where to look, the
# index says which files define anything, the record says which of them nothing
# has proven. Preferring the unproven file with the most to prove is the rule
# the queue already ranks by — go where the learning is — and it is a gradient
# over real counts rather than a list of special cases. "" is an honest answer:
# it means this project has nothing a test could be written against.
# Intention: ONE DEFINITION OF "AN AREA HAS BEEN BUILT", READ BY BOTH SIDES.
# It lives here, beside the projects, for the same reason `artifact_for` does:
# the detector that RAISES build work and the checker that CLOSES it are in
# different packages, and when each kept its own copy they both answered "is
# there a file at this path" — so the loop raised a build unit the moment a
# path was empty and closed it the moment ANY non-empty bytes appeared there,
# whoever put them there.
#
# MEASURED on Andrew's run journal, 2026-08-29..09-11: 60 build units were
# offered and NOT ONE was ever dispatched. Every one was closed by the
# readiness sweep with the reason "<path> exists" — including all five missing
# parts of the eye, under both `behemoth_eye` and `centering_image`. They were
# closed as built because a test stub had been written at the same path. The
# unit's own stated verification was "<artifact> exists AND REALISES:
# <intention>", and the check read the first clause and dropped the second.
#
# Intention: a successful write records authorship, not behavior. Only a
# passing test bound to the current artifact and test bytes realises an area.
# The same answer governs sourcing, settlement and positive build training.
def realises(store, artifact: str, base: Path | None = None) -> tuple[bool, str]:
    """Whether an artifact exists AND something shows it realises its area."""
    if not artifact:
        return False, "the area names no artifact"
    if base is None:
        root = _text(store, "warp2:root", "path")
        base = Path(root) if root else Path(".")
    where = Path(base) / str(artifact)
    if not where.is_file() or where.stat().st_size == 0:
        return False, f"{artifact} is not there yet"
    # Intention: a write receipt is provenance, not evidence of behavior.
    # Require a passing test bound to both current source and test bytes.
    import hashlib
    verified = store.current(subject=str(artifact), attr="verified_by")
    digests = store.current(subject=str(artifact), attr="verified_bytes")
    if verified and digests:
        test = Path(base) / str(verified[0]["value"])
        if test.is_file():
            current = (hashlib.sha256(where.read_bytes()).hexdigest() + ":"
                       + hashlib.sha256(test.read_bytes()).hexdigest())
            if current == str(digests[0]["value"]):
                return True, f"{artifact} is verified on current bytes by {verified[0]['value']}"
    return False, (f"{artifact} exists but nothing shows it realises the area it "
                   f"was raised for — bytes at a path are not a build")


def artifact_available(store, artifact: str, base: Path | None = None) -> bool:
    """Intention: reject stale indexed files when the workspace root is known.

    Fact-only stores have no disk to inspect; live loops always record their root.

    `base` is the resolved workspace root, when the caller already has it.
    MEASURED on the live store 2026-09-11: this was asked 5,495 times in one
    derivation and every single call read the root back out of the store and
    resolved it again — a query and a filesystem walk to learn the same thing
    5,495 times. The answer does not change while one derivation runs.
    """
    if base is None:
        root = _text(store, "warp2:root", "path")
        if not root:
            return bool(artifact)
        base = Path(root).resolve()
    path = (base / str(artifact).split("::", 1)[0]).resolve()
    return path.is_relative_to(base) and path.is_file()


def artifact_for(store, project: str, defines=None) -> str:
    """The one file in a project a test should be written against, or "".

    Intention: the whole rule and the reason for it are stated above, because
    the two callers reading it are in different packages and the note has to be
    findable from either. "" is an honest answer, not a failure.

    `defines` is the (subject, object) pairs of the `defines` relation, when a
    caller is asking about several projects and already has them. MEASURED on
    the live store 2026-09-11: one derivation asked this for eighteen projects
    and scanned every `defines` fact eighteen times, building a dict per row
    each time.
    """
    home = store.current(subject=str(project), attr="home")
    if not home:
        return ""
    root = _text(store, "warp2:root", "path")
    base = Path(root).resolve() if root else None
    prefix = str(home[0]["value"]).rstrip("/") + "/"
    counted: dict = {}
    for subject, _defined in (store.pairs("defines") if defines is None else defines):
        path = str(subject)
        if not path.startswith(prefix) or not path.endswith(".py"):
            continue
        # Intention: a test is not the artifact, and neither is an empty
        # package marker. Writing a test against a test is how a loop keeps
        # busy without touching the thing it was asked to prove.
        parts = path.split("/")
        if parts[-1] == "__init__.py" or parts[-1].startswith("test_"):
            continue
        if "tests" in parts[:-1]:
            continue
        if not artifact_available(store, path, base=base):
            continue
        counted[path] = counted.get(path, 0) + 1
    best = ("", -1)
    for path, defines in sorted(counted.items()):
        # Intention: what nothing has proven outranks what something has, by a
        # whole order rather than by a tiebreak — an already-verified file is
        # the last place another test is needed.
        proven = bool(store.current(subject=path, attr="verified_by"))
        weight = defines if not proven else -1
        if weight > best[1]:
            best = (path, weight)
    return best[0]


# Intention: one place a project or an area is named, so a fact stated about
# one can always be found by the other.
def _project(name: str) -> str:
    text = str(name)
    return text if text.startswith("project:") else f"project:{_slug(text)}"


def _area(project: str, area: str) -> str:
    """Intention: the one store subject name for an area of a project, so reads and writes agree."""
    return f"area:{_slug(project)}/{_slug(area)}"


# Intention: a folder name a person can type, from a name a person can read.
def _slug(name: str) -> str:
    kept = [ch.lower() if ch.isalnum() else "_" for ch in str(name).strip()]
    slug = "".join(kept)
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug.strip("_") or "unnamed"


def _text(store, subject: str, attr: str) -> str:
    """Intention: the value of one attribute of a subject as text, or empty if there is none."""
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""
