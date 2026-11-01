# WARP2/warp2/projects/ingest.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/ingest.py
#  Used by   : warp2/work/loop.py, on the pass that re-reads the tree.
#  Uses      : warp2/projects/runs.py (states what a run did),
#              warp2/store/projects.py (a project's home and its subject),
#              warp2/util.py (sha256_hex); stdlib json, pathlib.
#  Description:
#    Reads what a project publishes about its own runs and states it. A project
#    writes a small JSON snapshot per run — that is the only thing it has to do
#    to be visible — and this turns each snapshot into facts, skipping any
#    snapshot whose bytes it has already read.
#  User intention (Andrew, 2026-09-07):
#    "All actions made with them or on them are placed into the kg."
#    Asked how, he chose BOTH: new actions go through the pathway, AND what is
#    already on disk is backfilled — because the four runs sitting in
#    `state/centering_image/` on the day he asked included one that had read
#    `running` for thirteen hours and one that had died on WinError 5, and
#    neither would ever have entered the record any other way.
#  Principles: Smooth — reading is bounded by the loop's own cadence, so a
#    project attempting something every twenty seconds costs one sample per
#    pass rather than a fact per attempt. Adaptive — a project declares where
#    it publishes, and the default is derived from its home, so nothing here
#    knows the name of any particular project.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.util import sha256_hex

# Where a project publishes, when it has not said. Intention: derived from the
# project's own home rather than listed per project, so a new project is
# readable the moment it writes its first snapshot. A project that publishes
# elsewhere states a `publishes` attribute — a glob relative to the state
# folder — and this default stops applying to it.
DEFAULT_PUBLISHES = ("{slug}/*/run.json", "{slug}/*/monitor.json")

# The attribute a project uses to say where it publishes.
PUBLISHES = "publishes"

# What a run's snapshot is expected to be able to say. Intention: THE SMALL
# GENERAL PART, and nothing else. A project may publish anything it likes; the
# machine reads the handful of things every run has — whether it is alive, when
# it last said so, how far it got, and what it measured — and ignores the rest
# rather than growing a reader per project.
STATUS = "status"
UPDATED = "updated_at"
STARTED = "started_at"
ATTEMPT = "attempt"
MESSAGE = "message"
METRICS = "metrics"

# The words that mean a run is over. Intention: this is vocabulary, not a
# limit — a run that says something else is simply not known to have ended, and
# is reported as still open rather than guessed at.
FINISHED = ("completed", "failed", "stopped", "cancelled", "done")


class Ingest:
    """Turns what a project publishes about its runs into what the store knows.

    Intention: THE PROJECT KEEPS ITS OWN FILES AND THE RECORD GETS THE CLAIM.
    That is Andrew's split by kind, and it is also the only version of this
    that can work — the runs on disk on 2026-09-07 weighed 426 MB and one run
    directory alone held 698 files, so anything that copied rather than
    referred would have put a project's working set into the record.
    """

    def __init__(self, runs, projects, state) -> None:
        """Intention: keep the runs record, the project register and the state folder that ingest works with."""
        self.runs = runs
        self.projects = projects
        self.state = Path(state)

    # -- finding it ----------------------------------------------------------

    # Intention: WHERE A PROJECT PUBLISHES IS THE PROJECT'S TO SAY. It is asked
    # first and the derived default is used only when it has not answered, so
    # this file never has to be edited to make a new project readable.
    def published(self, name: str) -> list:
        """Every run snapshot a project has published, oldest path first."""
        slug = self.projects.home(name).name
        stated = self.projects.store.current(subject=_subject(self.projects, name),
                                             attr=PUBLISHES)
        patterns = ([str(stated[0]["value"])] if stated
                    else [shape.format(slug=slug) for shape in DEFAULT_PUBLISHES])
        found: list = []
        for pattern in patterns:
            for path in sorted(self.state.glob(pattern)):
                if path.is_file() and path not in found:
                    found.append(path)
        return found

    # -- reading it ----------------------------------------------------------

    # Intention: THE DIGEST IS THE WHOLE INCREMENTAL MECHANISM, the same one
    # the tree's own indexer uses. A snapshot that has not changed since it was
    # last read costs one hash and no writes, which is what makes it safe to
    # call this on every pass of the loop.
    def take(self, name: str) -> dict:
        """Read one project's published runs, skipping the ones already read."""
        project = _subject(self.projects, name)
        report = {"project": project, "runs": [], "read": 0, "unchanged": 0,
                  "artifacts": 0, "unreadable": []}
        for path in self.published(name):
            run = path.parent.name
            try:
                raw = path.read_bytes()
            except OSError as exc:
                report["unreadable"].append({"run": run, "why": type(exc).__name__})
                continue
            digest = sha256_hex(raw)
            standing = self.runs.standing(_run_subject(project, run))
            if standing.get("snapshot") == digest:
                report["unchanged"] += 1
                continue
            try:
                data = json.loads(raw.decode("utf-8", "replace"))
            except ValueError as exc:
                # Intention: A SNAPSHOT THAT WILL NOT PARSE IS ITSELF A FACT
                # ABOUT THE RUN, and a loud one — it is how a half-written file
                # or a crashed writer looks from here. It is named in the
                # report rather than swallowed, and the digest is NOT stated,
                # so the next pass reads it again in case it was mid-write.
                report["unreadable"].append({"run": run, "why": str(exc)[:120]})
                continue
            if not isinstance(data, dict):
                report["unreadable"].append({"run": run, "why": "not a snapshot object"})
                continue
            stated = self.runs.note(project, run, _standing_of(data, digest))
            report["read"] += 1
            report["runs"].append({"run": run, "stated": stated["stated"]})
            report["artifacts"] += self._name_what_it_made(project, run, path.parent, data)
        return report

    # Intention: WHAT A RUN MADE, WITHOUT KNOWING WHAT KIND OF THING IT IS. Any
    # top-level string in the snapshot that resolves to something that exists
    # inside the run's own directory is a thing that run produced — which reads
    # a checkpoint, an image and a reference the same way, and reads a message
    # or a status as what they are, because no file is named after them.
    # Confined to the run directory so a snapshot cannot make the store state
    # facts about a path anywhere else on the machine.
    def _name_what_it_made(self, project: str, run: str, home: Path, data: dict) -> int:
        named = 0
        for value in sorted(str(item) for item in data.values() if isinstance(item, str)):
            if not value or value.startswith(("/", "\\")) or ".." in value:
                continue
            where = home / value
            if not where.exists():
                continue
            try:
                relative = where.resolve().relative_to(self.state.resolve())
            except (OSError, ValueError):
                continue
            self.runs.refer(project, run, f"state/{relative.as_posix()}",
                            _identity(where), "folder" if where.is_dir() else "file")
            named += 1
        return named

    # Intention: every project, in one call, so the loop has one action to take
    # rather than one per project — and so a project that publishes nothing
    # costs a glob that finds nothing rather than being special-cased.
    def sweep(self) -> dict:
        """Read the published runs of every project the store knows."""
        report = {"projects": 0, "read": 0, "unchanged": 0, "artifacts": 0,
                  "unreadable": [], "moved": []}
        for name in self.projects.names():
            one = self.take(name)
            report["projects"] += 1
            report["read"] += one["read"]
            report["unchanged"] += one["unchanged"]
            report["artifacts"] += one["artifacts"]
            report["unreadable"] += one["unreadable"]
            report["moved"] += [f"{name}/{row['run']}" for row in one["runs"]]
        return report


# Intention: the project's subject, derived the way the board derives it — from
# the home, whose slug is owned by warp2/store/projects.py and spelled nowhere
# else. `Projects.open` states every project under `project:<slug of name>` and
# `home()` slugs the same name, so this IS the answer and never an approximation.
#
# DEFECT 29: the first version SEARCHED for it, reading every `kind` fact in the
# store and comparing homes — once per project, on every indexing pass. That is
# ten scans of a growing table to compute something already known, and it was
# about to get far worse: the carry of the old graph states a `kind` for every
# one of its 78,883 nodes, turning a wasteful query into a ten-times-per-pass
# scan of a hundred thousand rows.
def _subject(projects, name: str) -> str:
    return f"project:{projects.home(name).name}"


# Intention: the same address the runs keep, without importing the class to
# ask for it — the ingest needs it before it has decided to state anything.
def _run_subject(project: str, run: str) -> str:
    from warp2.projects.runs import subject_of
    return subject_of(project, run)


# Intention: THE DURABLE HALF OF A SNAPSHOT, and the mapping is here rather
# than in the runs because this is the file that knows what a published
# snapshot looks like. `ended` is derived once, at the one place that knows
# which words mean over, so two readers cannot disagree about whether a run is
# still going.
def _standing_of(data: dict, digest: str) -> dict:
    status = str(data.get(STATUS) or "")
    updated = str(data.get(UPDATED) or "")
    standing = {
        "status": status,
        "updated": updated,
        "started": str(data.get(STARTED) or ""),
        "ended": updated if status.lower() in FINISHED else "",
        "attempts": data.get(ATTEMPT),
        "note": str(data.get(MESSAGE) or "")[:400],
        "snapshot": digest,
        "measured": _measured(data.get(METRICS)),
    }
    return {key: value for key, value in standing.items() if value not in (None, "")}


# Intention: a measurement is a number that is a number. A metric that arrives
# as text, or as an infinity, is dropped rather than stored as a magnitude
# nothing can compare — the store's scores are comparable by construction and a
# published metric must not be the exception.
def _measured(metrics: object) -> dict:
    if not isinstance(metrics, dict):
        return {}
    out = {}
    for key, value in metrics.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if value != value or value in (float("inf"), float("-inf")):
            continue
        out[str(key)] = value
    return out


# Intention: WHAT MAKES THIS VERSION THIS VERSION, at a cost that does not grow
# with the project. A file is hashed from its bytes. A folder — which is what a
# checkpoint is here, ninety-nine of them weighing 618 MB in one run — is
# hashed from its listing, so a version is identified without reading it. Both
# answers change when the thing changes, which is all the store is asking.
def _identity(where: Path) -> str:
    if where.is_file():
        try:
            return sha256_hex(where.read_bytes())
        except OSError:
            return ""
    lines = []
    try:
        for path in sorted(where.rglob("*")):
            if path.is_file():
                stat = path.stat()
                lines.append(f"{path.relative_to(where).as_posix()}:{stat.st_size}")
    except OSError:
        return ""
    return sha256_hex("\n".join(lines).encode("utf-8"))
