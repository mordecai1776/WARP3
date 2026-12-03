# WARP3/warp2/record/sandbox.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/sandbox.py
#  Used by   : warp2/work/loop.py (staged proof and atomic promotion).
#  Uses      : warp2/record/stop.py (runtime_dir), warp2/record/writes.py,
#              warp2/util.py (atomic_write_bytes, ensure_dir, sha256_hex);
#              stdlib re, shutil, stat, pathlib, uuid.
#  Description:
#    The Shadow Sandbox: ephemeral, isolated cellular workspaces where candidate
#    code changes are staged and verified before touching the live tree. If a
#    change breaks or fails proof, the sandbox is discarded and the live tree
#    is never polluted. If the live tree has drifted into a failing state,
#    Reconstitution restores it to the Last Known Good (LKG) proven digest.
#  User intention (Andrew):
#    Clean, as the project states it: "no data in programs will be left to
#    interfere with new data". A change that has not been proven does not
#    belong in the live tree at all, so it is staged in a shadow of the tree
#    and only promoted once it has passed. When the live tree has already
#    drifted, the Last Known Good digest is what it is put back to.
# ============================================================================
from __future__ import annotations

import re
import shutil
import stat
import uuid
from pathlib import Path

from warp2.record.stop import runtime_dir
from warp2.record.writes import Writes
from warp2.util import atomic_write_bytes, ensure_dir, sha256_hex


class Sandbox:
    """An ephemeral staging sandbox for candidate code changes.

    Intention: ZERO LIVE TREE POLLUTION. Candidate modifications are written
    and evaluated here first. A broken candidate fails inside the sandbox
    and is incinerated without leaving residual defects in the workspace.
    """

    def __init__(self, root: str | Path, cell_id: str = "") -> None:
        """Intention: set up one sandbox cell: the live root it copies from and its own folder under runtime."""
        self.live_root = Path(root).resolve()
        self.cell_id = cell_id or uuid.uuid4().hex[:12]
        self.root = ensure_dir(runtime_dir() / "sandbox" / self.cell_id)
        self.staged_files: dict[str, bytes] = {}

    def __enter__(self) -> Sandbox:
        """Intention: use the sandbox in a with-block."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Intention: clean up the sandbox folder when the with-block ends."""
        self.cleanup()

    def stage(self, rel_path: str, content: str | bytes) -> Path:
        """Write candidate bytes inside the sandbox at the corresponding relative path."""
        target = self.root / rel_path
        ensure_dir(target.parent)
        raw = content.encode("utf-8") if isinstance(content, str) else bytes(content)
        atomic_write_bytes(target, raw)
        self.staged_files[str(rel_path).replace("\\", "/")] = raw
        return target

    def stage_mirror(self, rel_path: str) -> Path | None:
        """Copy an existing file from the live tree into the sandbox for context/imports."""
        source = self.live_root / rel_path
        if not source.is_file():
            return None
        target = self.root / rel_path
        ensure_dir(target.parent)
        shutil.copy2(source, target)
        return target

    def stage_project(self, project_dir: str, alongside: str = "") -> list[str]:
        """Mirror a project's CODE into the sandbox, so a test there can import.

        Intention: MIRROR WHAT CAN BE IMPORTED, NOT WHAT IS LYING ABOUT. This
        copied the whole directory, and on this tree that is not survivable:
        `projects/centering_image/` holds a `state/` folder with a 42 GB run in
        it, so a hermetic proof of a twenty-line change would have copied 42 GB
        before running anything. Only Python source is copied. Source walks
        include src layouts and namespace packages, whose parent directories
        need not contain Python files. Runtime and generated directories are
        pruned before descent, so stored runs and checkpoints are not walked.

        A test that needs a data file names it, so anything named in
        `alongside` — the test's own source — is mirrored too. That is derived
        from the test rather than guessed, which is why there is nothing here
        to keep up to date.

        Returns what it mirrored, so a caller can say what the shadow contains.
        """
        source_dir = self.live_root / project_dir
        if not source_dir.is_dir():
            return []
        mirrored: list[str] = []
        for folder in self._importable_folders(source_dir):
            for entry in sorted(folder.iterdir()):
                if entry.is_file() and entry.suffix in (".py", ".pyw"):
                    rel = entry.relative_to(self.live_root).as_posix()
                    if self.stage_mirror(rel) is not None:
                        mirrored.append(rel)
        for rel in self._named_in(alongside, source_dir):
            if rel not in mirrored and self.stage_mirror(rel) is not None:
                mirrored.append(rel)
        return mirrored

    def _importable_folders(self, source_dir: Path) -> list[Path]:
        """The folders under a project that hold Python, breadth-first.

        Intention: namespace packages and src layouts have parents without
        Python files. Traverse those parents while pruning storage explicitly;
        absence of an __init__.py is not evidence that a subtree has no code.
        Do not follow links or Windows junctions into external storage.
        """
        excluded = {"state", "runs", "checkpoints", "__pycache__",
                    "node_modules", "venv"}
        found: list[Path] = []
        frontier = [source_dir]
        while frontier:
            folder = frontier.pop(0)
            try:
                entries = sorted(folder.iterdir())
            except OSError:
                continue
            if any(e.is_file() and e.suffix in (".py", ".pyw") for e in entries):
                found.append(folder)
            frontier.extend(
                e for e in entries
                if e.is_dir() and e.name.lower() not in excluded
                and not e.name.startswith((".", "_retired"))
                and not e.is_symlink()
                and not (getattr(e.stat(), "st_file_attributes", 0)
                         & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            )
        return found

    def _named_in(self, text: str, source_dir: Path) -> list[str]:
        """Files of this project that the given source names by path.

        Intention: built from the text, never by walking — so a project sitting
        on gigabytes costs nothing to ask this of.
        """
        body = str(text or "")
        if not body:
            return []
        found: list[str] = []
        for token in set(re.findall(r"[A-Za-z0-9_./\\-]+\.[A-Za-z0-9]{1,8}", body)):
            name = token.replace("\\", "/").lstrip("./")
            if name.endswith((".py", ".pyw")):
                continue
            for base in (source_dir, self.live_root):
                candidate = (base / name)
                try:
                    resolved = candidate.resolve()
                    resolved.relative_to(source_dir.resolve())
                except (OSError, ValueError):
                    continue
                if resolved.is_file():
                    found.append(resolved.relative_to(self.live_root).as_posix())
                    break
        return sorted(set(found))

    def promote(self, writes: Writes, kind: str = "", note: str = "") -> list[dict]:
        """Atomically commit all staged candidate files from the sandbox into the live workspace."""
        results = []
        for rel_path, raw in sorted(self.staged_files.items()):
            res = writes.write(rel_path, raw, kind=kind, note=note or f"promoted from sandbox {self.cell_id}")
            results.append(res)
        return results

    def cleanup(self) -> None:
        """Safely destroy the ephemeral sandbox directory."""
        if self.root.exists():
            try:
                shutil.rmtree(self.root, ignore_errors=True)
            except OSError:
                pass


class Reconstitution:
    """Self-healing recovery to Last Known Good (LKG) states.

    Intention: when an experiment or test fails, or when a file has drifted
    into an uncompilable state, restore the component to its last proven
    working digest, or remove the unproven file if it never passed.
    """

    def __init__(self, store, writes: Writes) -> None:
        """Intention: keep the store and the writes lane this rebuilds from."""
        self.store = store
        self.writes = writes

    def record_lkg(self, artifact_path: str, digest: str) -> None:
        """Record the Last Known Good digest for an artifact in the store."""
        self.store.assert_fact(artifact_path, "has", attr="lkg_digest", value=digest)

    def get_lkg(self, artifact_path: str) -> str:
        """Retrieve the Last Known Good digest for an artifact, or empty string."""
        facts = self.store.current(subject=artifact_path, attr="lkg_digest")
        return str(facts[0]["value"]) if facts else ""

    def restore_lkg(self, artifact_path: str, kind: str = "") -> dict:
        """Restore the artifact to its Last Known Good state.

        If an LKG digest exists, restore it via the write gateway.
        If no LKG digest exists (an unproven initial draft that failed),
        safely remove the draft from the live tree so the tree stays clean.
        """
        lkg = self.get_lkg(artifact_path)
        if lkg:
            return self.writes.restore(
                artifact_path, lkg, kind=kind,
                note=f"reconstituted to last known good ({lkg[:12]})"
            )
        live_file = self.writes.root / artifact_path
        if not live_file.is_file():
            return {"outcome": "unchanged", "path": artifact_path}
        # Intention: A DRAFT IS ONLY A DRAFT IF THIS IS WHERE IT CAME FROM.
        # With no LKG recorded, this removed the live file on the assumption it
        # was an unproven draft that had just failed — and an LKG is only
        # recorded when something PASSES, so any file that had never passed was
        # deleted the first time any verification about it failed, however long
        # it had stood.
        #
        # MEASURED on Andrew's tree: 16 removals in the write ledger, every one
        # a test file, every one with a `before` digest. On 2026-09-11 at
        # 18:05:28 this deleted `projects/behemoth_eye/tests/test_concept_population.py`,
        # last written 40 HOURS EARLIER by a different run, in a pass that had
        # written nothing to that path at all. `projects/behemoth_eye/tests/`
        # went from several files to one.
        #
        # The write ledger already knows the difference: a write that CREATED
        # the file carries no `before`. That, and only that, is a draft this
        # attempt may take back.
        if not self._was_created_here(artifact_path):
            return {"outcome": "kept", "path": artifact_path,
                    "why": ("this file existed before anything here wrote it, "
                            "and nothing proven is recorded to put back — "
                            "removing it would lose work rather than undo it")}
        return self.writes.remove(
            artifact_path, kind=kind,
            note="removed unproven candidate that failed verification"
        )

    def _was_created_here(self, artifact_path: str) -> bool:
        """Whether the newest recorded write to this path is the one that made it.

        Intention: read from the ledger rather than believed from the caller,
        because the caller is a failure path and a failure path is exactly
        where a wrong belief about what happened does the most damage.
        """
        seen = [row for row in self.writes.versions(artifact_path)
                if row.get("outcome") == "written"]
        if not seen:
            return False
        return not str(seen[-1].get("before") or "")
