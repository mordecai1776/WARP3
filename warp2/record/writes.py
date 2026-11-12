# WARP2/warp2/record/writes.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/writes.py
#  Used by   : the loop, which is how a worker's file reaches disk; the gate,
#              which decides where a kind of work may write.
#  Uses      : warp2/record/quiet.py (no console window, 2026-10-08),
#               warp2/record/{evidence,journal}.py, warp2/util.py; stdlib ast,
#              subprocess, tempfile.
#  Description:
#    The one way a file changes. Intent recorded before the bytes move, the
#    exact previous and next bytes preserved, the change verified after it
#    lands, and a refusal for anything that would stop the system that has to
#    do the recovering.
#  User intention (Andrew, 2026-08-17):
#    "if a hard fail goes through it blocks the whole system... we need to make
#    sure it does not crash itself and work out from there in layers."
# ============================================================================
from __future__ import annotations

import ast
import os
import subprocess
import sys
import tempfile
import uuid
from fnmatch import fnmatch
from pathlib import Path

from warp2.record import bytecode
from warp2.record.evidence import Evidence
from warp2.record.journal import Journal
from warp2.settings import fraction, number
from warp2.util import atomic_write_bytes, ensure_dir, now_iso, sha256_hex
from warp2.record.quiet import quiet

# How long the survival check's throwaway import may take. It runs once per
# write to the system's own source and never for the work, so it can afford to
# be patient — but not forever, because a hanging guard is a stopped system by
# another route.
SURVIVAL_SECONDS = fraction("WARP2_WRITES_SURVIVAL_SECONDS", 20.0, minimum=1.0)

# The most one write may be. WARP guarded this and the reason was measured: a
# save reduced its graph to three nodes, and a single oversized write is the
# other end of the same failure — a model that returns its whole context, or a
# loop that concatenates a file to itself. A file this size is a mistake, and
# refusing it costs nothing a real artifact needs.
MOST_BYTES = number("WARP2_WRITES_MOST_BYTES", 4_000_000, minimum=1024)

# And the other direction: a write that empties an existing file. Truncating to
# nothing is almost never what was meant, and it is exactly what a failed
# generation looks like.
LEAST_BYTES = number("WARP2_WRITES_LEAST_BYTES", 1, minimum=0)

WRITTEN = "written"
UNCHANGED = "unchanged"
REFUSED = "refused"
REMOVED = "removed"
MOVED = "moved"


class Writes:
    """Every change to a file, recorded before it happens and verified after.

    Intention: WARP's receipts covered intent and effect for actions, and the
    file transaction did not exist in WARP2 at all — so a worker wrote straight
    to disk and the record found out afterwards, if ever. The order here is the
    same order the pathway uses for everything else, for the same reason: a
    crash between "about to" and "did" must look different from a crash between
    "did" and "recorded".
    """

    def __init__(self, root, state, evidence: Evidence | None = None,
                 permits=None, protect: str = "warp2", store=None) -> None:
        """Intention: set up the writes lane: root, state, evidence, the permits passed in, which source is protected,
        and the store where file alteration log tags are recorded."""
        self.root = Path(root).resolve()
        self.state = ensure_dir(Path(state))
        self.evidence = evidence or Evidence(self.state / "evidence")
        self.lane = Journal(self.state / "writes" / "writes.jsonl", self.evidence)
        # Intention: WHERE A KIND OF WORK MAY WRITE IS THE GATE'S BUSINESS, and
        # it is passed in rather than imported. The record must not depend on
        # the thing that judges the work; if it did, a change to the gate could
        # stop the record, which is exactly backwards.
        self.permits = permits
        # Intention: the system's own source, named once. Everything under it
        # is gated by survival; everything else — the WORK — is allowed to be
        # wrong, and that distinction is what keeps this from refusing the
        # thing the system exists to do.
        self.protect = str(protect)
        self.store = store

    # -- the door ------------------------------------------------------------

    def write(self, path, content, kind: str = "", note: str = "") -> dict:
        """Put these bytes at this path, or say why not.

        Intention: five answers, and `refused` is one of them rather than an
        exception. A refusal is a result — it says what the system will not do,
        and that belongs in the record next to what it did.
        """
        target, relative = self._resolve(path)
        if target is None:
            return self._refuse("", relative, f"{path} is not inside the tree")

        allowed = self._may_write(kind, relative)
        if allowed:
            return self._refuse(kind, relative, allowed)

        raw = content.encode("utf-8") if isinstance(content, str) else bytes(content)

        # Intention: TOO BIG AND TOO SMALL ARE THE SAME DEFECT SEEN FROM TWO
        # SIDES. WARP's worst incident was a save that reduced its graph to
        # three nodes; a single write of four megabytes is the same mistake
        # pointing the other way. Neither is something a real artifact needs,
        # and both are what a failed generation looks like.
        if len(raw) > int(MOST_BYTES):
            return self._refuse(kind, relative,
                                f"that is {len(raw):,} bytes, over the "
                                f"{int(MOST_BYTES):,} a single write may be")
        if target.is_file() and len(raw) < int(LEAST_BYTES):
            return self._refuse(kind, relative,
                                f"that would empty {relative}, which existed with "
                                f"{target.stat().st_size:,} bytes")

        # THE INNERMOST LAYER: THE SYSTEM MAY NOT WRITE A CHANGE THAT STOPS IT.
        # Intention: everything else here is recoverable, because the previous
        # bytes are preserved and any state can be regressed to — but the
        # regression needs a system that still runs to do it. A syntax error in
        # the tree's own source does not fail a test; it stops the thing that
        # would have caught it. Three such changes ended live WARP runs.
        if self._is_own_source(target):
            verdict = self.survives(target, raw)
            if not verdict["survives"]:
                return self._refuse(kind, relative,
                                    f"this would stop the system ({verdict['stage']}): "
                                    f"{verdict['reason']}")

        before = target.read_bytes() if target.is_file() else None
        after_digest = sha256_hex(raw)
        if before is not None and sha256_hex(before) == after_digest:
            return {"outcome": UNCHANGED, "path": relative, "kind": kind,
                    "sha256": after_digest, "transaction": ""}

        # Intention: the previous bytes are preserved BEFORE anything moves, so
        # the version that is about to be replaced exists somewhere that is not
        # the file being replaced. That is the whole of "recoverable".
        before_digest = self.evidence.put(before) if before is not None else ""
        self.evidence.put(raw)
        transaction = uuid.uuid4().hex
        self._record("intend", transaction, "write", relative, kind, note,
                     before_digest, after_digest)
        atomic_write_bytes(target, raw)
        return self._confirm(transaction, "write", relative, kind, note,
                             before_digest, after_digest, target)

    def remove(self, path, kind: str = "", note: str = "") -> dict:
        """Take a file away, keeping its exact bytes.

        Intention: nothing is lost by a removal. The bytes go to the evidence
        store first and the record names the digest, so "put it back" is a
        thing anyone can do afterwards without having kept a copy.
        """
        target, relative = self._resolve(path)
        if target is None or not target.is_file():
            return self._refuse(kind, relative, f"{path} is not a file in the tree")
        allowed = self._may_write(kind, relative)
        if allowed:
            return self._refuse(kind, relative, allowed)
        before_digest = self.evidence.put(target.read_bytes())
        transaction = uuid.uuid4().hex
        self._record("intend", transaction, "remove", relative, kind, note,
                     before_digest, "")
        target.unlink()
        entry = self._record("receipt", transaction, "remove", relative, kind, note,
                             before_digest, "", outcome=REMOVED)
        self._note_alteration("remove", relative, before_digest, "", kind, note, entry.get("at", ""))
        return {"outcome": REMOVED, "path": relative, "kind": kind,
                "sha256": before_digest, "transaction": transaction}

    def restore(self, path, digest: str, kind: str = "", note: str = "") -> dict:
        """Put a preserved version back, as a new change going forward.

        Intention: NOT AN UNDO. Going backwards would make the record disagree
        with the tree about what happened; restoring writes the old bytes as a
        new change, so the history reads as "this was tried, then this was put
        back" — which is what actually occurred.
        """
        raw = self.evidence.get(digest)
        return self.write(path, raw, kind=kind,
                          note=note or f"restored {digest[:12]}")

    # -- reading -------------------------------------------------------------

    def versions(self, path) -> list:
        """Every recorded version of one file, oldest first.

        Intention: the digests are enough to get any of them back, so this is
        the whole history of a file in a form that costs nothing to keep.
        """
        _, relative = self._resolve(path)
        seen = []
        for entry in self.lane.entries():
            if entry.get("path") != relative or entry.get("stage") != "receipt":
                continue
            seen.append({"at": entry.get("at"), "outcome": entry.get("outcome"),
                         "before": entry.get("before"), "after": entry.get("after"),
                         "kind": entry.get("work_kind"), "note": entry.get("note"),
                         "transaction": entry.get("transaction")})
        return seen

    def unfinished(self) -> list:
        """Changes that were begun and never confirmed.

        Intention: the same question the receipts lane answers for actions,
        asked about files. A write with an intent and no receipt is a file that
        may or may not have moved, and the only safe reading is "unknown" —
        which is a thing to go and look at, not a thing to file away.
        """
        started = {}
        for entry in self.lane.entries():
            transaction = entry.get("transaction")
            if not transaction:
                continue
            if entry.get("stage") == "intend":
                started[transaction] = entry
            else:
                started.pop(transaction, None)
        return list(started.values())

    # -- the survival check --------------------------------------------------

    def survives(self, target: Path, raw: bytes) -> dict:
        """Would the system still run with these bytes at this path?

        Intention: FAILS CLOSED. If the check itself cannot run, the write is
        refused — a guard that waves things through when it is confused is not
        a guard, and that is the defect class this exists to stop, applied to
        itself. It answers rather than raising, because a refusal is an answer.
        """
        text = raw.decode("utf-8", "replace")
        try:
            ast.parse(text, filename=str(target))
        except SyntaxError as exc:
            return {"survives": False, "stage": "parse", "reason": f"{exc.msg} line {exc.lineno}"}
        except (ValueError, MemoryError) as exc:
            return {"survives": False, "stage": "parse",
                    "reason": f"unparseable: {type(exc).__name__}"}
        module = self._module_name(target)
        if not module:
            return {"survives": True, "stage": "parse",
                    "reason": "parses; not an importable module path"}
        return self._imports(target, raw, module)

    # Intention: THE CANDIDATE NEVER TOUCHES THE RUNNING TREE, not even for the
    # moment it takes to ask. The file is swapped, imported in a throwaway
    # interpreter, and swapped back in a finally — so a refused write leaves
    # nothing behind even if the check dies partway through.
    def _imports(self, target: Path, raw: bytes, module: str) -> dict:
        original = target.read_bytes() if target.is_file() else None
        try:
            atomic_write_bytes(target, raw)
            # Intention: THE CANDIDATE HAS TO BE THE THING THAT GETS IMPORTED.
            # With only `PYTHONDONTWRITEBYTECODE` a cached .pyc for this module
            # was imported instead — so the check passed on the OLD bytes while
            # the candidate sat on disk unread, which is the worst possible
            # failure for a check that decides whether a write may land.
            with bytecode.honest_cache(dict(os.environ)) as env:
                env["PYTHONPATH"] = os.pathsep.join(
                    [str(self.root)] + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p])
                done = subprocess.run(
                    [sys.executable, "-c", f"import {module}"], cwd=str(self.root),
                    env=env, capture_output=True, text=True,
                    timeout=float(SURVIVAL_SECONDS), shell=False, **quiet())
        except subprocess.TimeoutExpired:
            return {"survives": False, "stage": "import",
                    "reason": f"importing {module} did not finish"}
        except OSError as exc:
            return {"survives": False, "stage": "import",
                    "reason": f"the check could not run: {type(exc).__name__}"}
        finally:
            if original is not None:
                atomic_write_bytes(target, original)
            elif target.is_file():
                target.unlink()
        if done.returncode == 0:
            return {"survives": True, "stage": "import", "reason": f"{module} imports"}
        tail = ((done.stderr or "") + (done.stdout or "")).strip().splitlines()
        return {"survives": False, "stage": "import",
                "reason": tail[-1] if tail else f"importing {module} failed"}

    # -- the plumbing --------------------------------------------------------

    # Intention: one place a path is turned into a real target, so a path that
    # leaves the tree cannot be handled correctly in one caller and not another.
    def _resolve(self, path):
        text = str(path)
        try:
            target = (self.root / text).resolve()
            relative = target.relative_to(self.root).as_posix()
        except (OSError, ValueError):
            return None, text
        return target, relative

    # Intention: matched on the posix form, so a Windows separator cannot
    # smuggle a write past a pattern written with slashes. No permit function
    # means no restriction — a record that refuses everything it has not been
    # told about would stop the system on its first unfamiliar write.
    def _may_write(self, kind: str, relative: str) -> str:
        if not kind or self.permits is None:
            return ""
        return self.permits(kind, relative) or ""

    def _is_own_source(self, target: Path) -> bool:
        """Intention: is this a .py file of the system's own source, which must pass the survival check."""
        if target.suffix != ".py":
            return False
        try:
            parts = target.relative_to(self.root).parts
        except ValueError:
            return False
        return bool(parts) and parts[0] == self.protect

    def _module_name(self, target: Path) -> str:
        """Intention: the import name of a file under the root, or empty if it is not under it."""
        try:
            parts = list(target.relative_to(self.root).with_suffix("").parts)
        except ValueError:
            return ""
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts)

    # Intention: one shape for every entry in this lane, so a field can be
    # added in one place and a reader never has to guess which writes have it.
    def _record(self, stage: str, transaction: str, operation: str, relative: str,
                kind: str, note: str, before: str, after: str,
                outcome: str = "") -> dict:
        return self.lane.append({
            "stage": stage, "transaction": transaction, "operation": operation,
            "path": relative, "work_kind": kind, "note": note,
            "before": before, "after": after, "outcome": outcome,
            "at": now_iso(),
        })

    # Intention: the change is confirmed by LOOKING, not by assuming the call
    # returned. A write that reported success and left different bytes on disk
    # is exactly the thing a receipt is supposed to be unable to say.
    def _confirm(self, transaction: str, operation: str, relative: str, kind: str,
                 note: str, before: str, after: str, target: Path) -> dict:
        landed = sha256_hex(target.read_bytes()) if target.is_file() else ""
        if landed != after:
            self._record("receipt", transaction, operation, relative, kind, note,
                         before, landed, outcome=REFUSED)
            return {"outcome": REFUSED, "path": relative, "kind": kind,
                    "said": "the bytes on disk are not the bytes that were written",
                    "transaction": transaction}
        entry = self._record("receipt", transaction, operation, relative, kind, note,
                             before, after, outcome=WRITTEN)
        self._note_alteration(operation, relative, before, after, kind, note, entry.get("at", ""))
        return {"outcome": WRITTEN, "path": relative, "kind": kind,
                "sha256": after, "before": before, "transaction": transaction}

    def _note_alteration(self, operation: str, relative: str, before: str, after: str,
                         kind: str, note: str, at: str) -> None:
        """Intention (Andrew, 2026-11-10 19:15): automate an alteration log tag in the KG every time a file is touched."""
        if self.store is None:
            return
        from warp2.tags.apply import note_file_alteration
        op = ("create" if not before else "modify") if operation == "write" else operation
        note_file_alteration(self.store, relative, op, before=before, after=after,
                             kind=kind, note=note, at=at)

    def _refuse(self, kind: str, relative: str, said: str) -> dict:
        """Intention: record a refused write in the lane and return the refusal."""
        self._record("receipt", "", "write", relative, kind, said, "", "",
                     outcome=REFUSED)
        return {"outcome": REFUSED, "path": relative, "kind": kind, "said": said,
                "transaction": ""}
