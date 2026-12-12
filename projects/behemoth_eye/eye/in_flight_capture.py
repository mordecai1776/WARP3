# WARP3/projects/behemoth_eye/eye/in_flight_capture.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/in_flight_capture.py
#  Used by   : eye/concept_cycle.py (_in_flight_capture_hook, at the safe
#              boundaries of a cascade); eye/tests.
#  Uses      : warp2/work/cadence.py (SHARE — the share of the time any one
#              repeating thing may take), warp2/store/raw_captures.py (each
#              generation dehydrated into the KG when published, then its
#              original compressed once the KG gives it back exactly);
#              stdlib os, json, hashlib, gzip, time, uuid, pathlib, re.
#  Description:
#    What a cascade has learned so far, written to state/archive/raw_capture as
#    append-only generations (gen_NNNNNN/manifest.json + payload), so a cascade
#    cut short leaves its partial learning on disk, apart from the model's own
#    weights. Written at a cascade's safe boundaries, paced: the writing may
#    take the cadence's share of the time, so the gap between captures is the
#    last capture's measured cost over that share — no interval is set here
#    (BUILD_LOG 936; before, a 300-second clock from Antigravity 551).
#  User intention (Andrew, 2026-10-24, muse-503): everything is kept, even
#    from a failed run. Andrew (project rules): no hard limits other than his
#    own; the design itself is the limit.
# ============================================================================
"""In-flight cooperative capture preserving raw cascade learning across boundaries."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import uuid

RAW_CAPTURE_SCHEMA_VERSION = "eye.raw_capture.v1.draft"
RAW_CAPTURE_SCOPE = "raw_partial"
RAW_CAPTURE_LABEL = "kept, not a checkpoint"

DEFAULT_OMISSIONS = [
    "complete_tag_instances",
    "raw_unexplained_vectors",
    "optimizer_momentum",
    "rng_internal_buffers",
]


def compute_sha256(data_bytes: bytes) -> str:
    """Intention: deterministic payload digest for tamper-evidence and auditability."""
    return hashlib.sha256(data_bytes).hexdigest()


def write_durable(path: Path, data_bytes: bytes) -> None:
    """Intention: write bytes to a temporary sibling, flush and fsync, then atomic replace."""
    tmp = path.with_name(f".tmp_{path.name}_{uuid.uuid4().hex}")
    with open(tmp, "wb") as f:
        f.write(data_bytes)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError as exc:
            try:
                from warp2.record.swallowed import noted
                noted("in_flight_capture.write_durable:fsync", exc)
            except Exception:   # fault: ok the note itself failed; the outer error is already handled here
                pass
            raise
    os.replace(tmp, path)


# Intention (BUILD_LOG 2880): set by a process whose captures are settled later by the backlog step, not by itself.
SETTLE_LATER = "WARP3_CAPTURE_SETTLES_LATER"

class InFlightCapture:
    """Manages isolated, append-only publication of partial cascade learning."""

    def __init__(self, archive_dir: str | Path, child_mark: str = "", pace_seconds: float | None = None,
                 kg_state: str | Path | None = None):
        """Intention: bind storage location outside canonical model weights. `pace_seconds` given pins the gap
        between captures (tests); None (the live case) paces by the last capture's measured cost (BUILD_LOG 936).
        `kg_state` given (the warp's state folder): every paced generation is dehydrated into that KG when published
        (warp2/store/raw_captures.py; Andrew, 2026-11-01: "everything it makes should be dehydrated when it makes it
        and put into the kg right then")."""
        self.archive_dir = Path(archive_dir)
        self.child_mark = child_mark or f"child-{os.getpid()}"
        self.pace_seconds = pace_seconds
        self.last_capture_time: float = 0.0
        self.last_capture_cost: float = 0.0
        # Intention (2026-10-31, Remy for Andrew: "fix everything that is wrong"): what this writer itself published
        # through the paced path, oldest first — (directory, whether the KG holds it exactly, bytes) — and its room.
        # Measured 2026-10-31: 6,446 generations, 110 GB, some 102 MB each, written every ~45 s, on a drive with
        # 51 GB free. A generation's records are the cascade's whole record so far, so a later one of the same
        # cascade holds everything an earlier one did.
        self._mine: list = []
        self._room_bytes = None
        self.kg_state = Path(kg_state) if kg_state else None
        self._store = None
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self._generation = self._scan_highest_generation()

    def _scan_highest_generation(self) -> int:
        """Intention: start counter from the highest gen_ already on disk so processes do not collide."""
        highest = 0
        if not self.archive_dir.exists():
            return 0
        gen_pattern = re.compile(r"^gen_(\d+)")
        try:
            for entry in self.archive_dir.iterdir():
                if entry.is_dir():
                    m = gen_pattern.match(entry.name)
                    if m:
                        try:
                            val = int(m.group(1))
                            if val > highest:
                                highest = val
                        except ValueError:
                            continue
        except OSError:
            pass
        return highest

    @property
    def current_generation(self) -> int:
        """Intention: report the last completed generation index."""
        return self._generation

    def build_manifest(
        self,
        generation: int,
        cascade_id: str,
        piece: str,
        boundary: str,
        cursor: int,
        payload_meta: dict,
        coverage_omissions: list[str] | None = None,
        source_identity: dict | None = None,
        extras: dict | None = None,
    ) -> dict:
        """Intention: assemble manifest following Codex-116 contract specification."""
        omissions = list(coverage_omissions) if coverage_omissions is not None else list(DEFAULT_OMISSIONS)
        has_raw_unexplained = "raw_unexplained_vectors" not in omissions
        return {
            "schema_version": RAW_CAPTURE_SCHEMA_VERSION,
            "generation": generation,
            "child_mark": self.child_mark,
            "cascade_id": cascade_id,
            "piece": piece,
            "timestamp": time.time(),
            "boundary": boundary,
            "cursor": cursor,
            "scope": RAW_CAPTURE_SCOPE,
            "label": RAW_CAPTURE_LABEL,
            "resume_supported": False,
            "source_identity": source_identity or {},
            "coverage": {
                "compact_records": True,
                "tag_summary": True,
                "complete_tags": False,
                "raw_unexplained_vectors": has_raw_unexplained,
                "first_fired": True,
                "first_strength": True,
                "together": True,
                "parents_counts": True,
                "cycles": True,
                "node_counts": True,
                "node_counts_summary": True,
                "birth_config": True,
                "omissions": omissions,
            },
            "payloads": payload_meta,
            "extras": extras or {},
            "status": "published",
        }

    def capture_raw_generation(
        self,
        cascade_id: str,
        piece: str,
        boundary: str,
        cursor: int,
        compact_records: dict | list,
        tag_summary: dict,
        coverage_omissions: list[str] | None = None,
        source_identity: dict | None = None,
        extras: dict | None = None,
    ) -> dict:
        """Intention: atomically publish a raw capture generation with manifest-last commitment."""
        while True:
            # Rescan highest generation on disk to stay strictly monotonic across concurrent writers
            disk_highest = self._scan_highest_generation()
            if disk_highest >= self._generation:
                self._generation = disk_highest
            self._generation += 1

            clean_child = re.sub(r"[^a-zA-Z0-9_\-]", "_", self.child_mark)
            gen_dir_name = f"gen_{self._generation:06d}_{cascade_id[:8]}_{clean_child}"
            target_dir = self.archive_dir / gen_dir_name
            # If target dir exists with a manifest, refuse to overwrite and advance counter
            if (target_dir / "manifest.json").exists():
                continue
            try:
                target_dir.mkdir(parents=True, exist_ok=False)
            except FileExistsError:
                continue
            break

        payload_meta = {}

        # 1. Write compact records payload (compact separators, no redundant whitespace)
        records_json = json.dumps(compact_records, separators=(",", ":"), sort_keys=True).encode("utf-8")
        records_file = target_dir / "compact_records.json"
        write_durable(records_file, records_json)
        payload_meta["compact_records"] = {
            "file": "compact_records.json",
            "size_bytes": len(records_json),
            "sha256": compute_sha256(records_json),
            "kind": "json",
        }

        # 2. Write tag summary payload
        tag_json = json.dumps(tag_summary, separators=(",", ":"), sort_keys=True).encode("utf-8")
        tag_file = target_dir / "tag_summary.json"
        write_durable(tag_file, tag_json)
        payload_meta["tag_summary"] = {
            "file": "tag_summary.json",
            "size_bytes": len(tag_json),
            "sha256": compute_sha256(tag_json),
            "kind": "json",
        }

        # 3. Assemble complete manifest
        manifest_data = self.build_manifest(
            generation=self._generation,
            cascade_id=cascade_id,
            piece=piece,
            boundary=boundary,
            cursor=cursor,
            payload_meta=payload_meta,
            coverage_omissions=coverage_omissions,
            source_identity=source_identity,
            extras=extras,
        )

        # 4. Atomic manifest publication (manifest written last via durable flush/fsync replace)
        manifest_json = json.dumps(manifest_data, separators=(",", ":"), sort_keys=True).encode("utf-8")
        manifest_final = target_dir / "manifest.json"
        write_durable(manifest_final, manifest_json)

        self.last_capture_time = time.time()

        # 5. Return acknowledgment only after durable manifest publication
        return {
            "status": "acknowledged",
            "generation": self._generation,
            "cascade_id": cascade_id,
            "manifest_path": str(manifest_final),
            "manifest_sha256": compute_sha256(manifest_json),
            "target_directory": str(target_dir),
        }

    def maybe_capture_paced(
        self,
        cascade_id: str,
        piece: str,
        boundary: str,
        cursor: int,
        compact_records: dict | list,
        tag_summary: dict,
        force: bool = False,
        **kwargs,
    ) -> dict | None:
        """Intention: flush capture if it is due (`due`) or if forced; the cost of the writing is measured for the pace."""
        if self.due(force):
            began = time.monotonic()
            try:
                ack = self.capture_raw_generation(
                cascade_id=cascade_id,
                piece=piece,
                boundary=boundary,
                cursor=cursor,
                compact_records=compact_records,
                tag_summary=tag_summary,
                **kwargs,
            )
                verified = self._settle(ack, compact_records)
                self._keep_room(ack, verified)
                return ack
            finally:
                self.last_capture_cost = time.monotonic() - began
        return None

    def room_bytes(self) -> int | None:
        """Intention (2026-10-31): the disk this writer's paced generations may hold — the cadence's share of what
        was free on the archive's drive when it first wrote, measured once, never a count (None: no reading)."""
        if self._room_bytes is None:
            try:
                from warp2.work.cadence import SHARE
                self._room_bytes = int(shutil.disk_usage(self.archive_dir).free * float(SHARE))
            except Exception:
                self._room_bytes = None
        return self._room_bytes

    def _settle(self, ack: dict | None, records=None) -> bool:
        """The generation just published, dehydrated into the KG and read back; its original compressed if exact.

        Intention (Andrew, 2026-11-01): "the exact knowledge should go into the kg in dehydrated tags and the original
        should either be deleted or compressed depending on importance." No reading of a capture's importance exists,
        so the original is compressed, never deleted, here (warp2/store/raw_captures.py says why). Returns whether the
        KG gives the generation back exactly; a failure leaves the generation as it was written.
        """
        if not ack or self.kg_state is None:
            return False
        # Intention (BUILD_LOG 2880): A LESSON TURN LEAVES THE SETTLING TO THE BACKLOG STEP. Settling opens the KG's
        # store, which reads the whole lane book (over 200 pages) the first time in a process - measured 2026-12-11,
        # about 4 of a lesson turn's minutes, in a child that ends with the turn. The generation is on disk whole; the
        # warp's own raw_capture_backlog step settles every generation older than raw_captures.LIVE_SECONDS, in order.
        if os.environ.get(SETTLE_LATER):
            return False
        try:
            from warp2.store import raw_captures
            if self._store is None:
                from warp2.store.store import Store, store_home
                self._store = Store(store_home(self.kg_state), run="eye_capture")
            row = raw_captures.settle(self._store, self.kg_state, Path(ack["target_directory"]), records)
            ack["kg_subject"] = row.get("subject")
            return row.get("done") == "verified"
        except Exception as exc:
            try:
                from warp2.record.swallowed import noted
                noted("projects/behemoth_eye/eye/in_flight_capture.py:_settle", exc)
            except Exception:   # fault: ok the note itself failed; the outer error is already handled here
                pass
            return False

    def _keep_room(self, ack: dict | None, verified: bool = False) -> None:
        """What this writer published, kept within its room — and only a generation the KG holds exactly may go.

        Intention (2026-10-31, 2026-11-01): past `room_bytes`, this writer's oldest generations whose KG copy was
        verified go first (as the cold store lets its worst go when it needs space, warp2/models/lifecycle/cold.py),
        each written to the change log. A generation not verified is never let go. Nothing written before this
        writer started, and nothing another process wrote, is touched. Andrew can keep every generation by setting
        WARP3_RAW_CAPTURE_KEEP_ALL=1.
        """
        if not ack or os.environ.get("WARP3_RAW_CAPTURE_KEEP_ALL"):
            return
        try:
            target = Path(ack["target_directory"])
            size = sum(f.stat().st_size for f in target.iterdir() if f.is_file())
            self._mine.append((target, bool(verified), size))
            room = self.room_bytes()
            if room is None:
                return
            while sum(e[2] for e in self._mine) > room:
                gone = next((e for e in self._mine[:-1] if e[1]), None)
                if gone is None:
                    break
                self._mine.remove(gone)
                self._let_go(gone[0], gone[2])
        except Exception as exc:
            try:
                from warp2.record.swallowed import noted
                noted("projects/behemoth_eye/eye/in_flight_capture.py:_keep_room", exc)
            except Exception:   # fault: ok the note itself failed; the outer error is already handled here
                pass

    def _let_go(self, directory: Path, size: int = 0) -> None:
        """Intention: one verified generation this writer published, removed — its manifest first, so no reader ever
        lists a generation whose payloads are half gone — and written to the change log."""
        directory = Path(directory)
        if not directory.name.startswith("gen_") or directory.parent.resolve() != self.archive_dir.resolve():
            return
        try:
            (directory / "manifest.json").unlink(missing_ok=True)
        except OSError:
            pass
        shutil.rmtree(directory, ignore_errors=True)
        if self.kg_state is not None:
            try:
                from warp2.store import raw_captures
                raw_captures.log_change(self.kg_state, {"path": str(directory), "action": "deleted", "bytes": size,
                                                        "why": "room, and the KG holds it exactly"})
            except Exception:   # fault: ok the folder is already gone; a missed change-log line costs nothing kept
                pass

    def pace(self) -> float:
        """Intention (BUILD_LOG 936): the gap between captures — pinned when given; otherwise the last capture's
        measured cost over the cadence's share (cost × (1 − share) / share), so the writing takes that share of the
        time and no more; nought before anything was measured, so the first boundary captures."""
        if self.pace_seconds is not None:
            return float(self.pace_seconds)
        from warp2.work.cadence import SHARE
        share = float(SHARE)
        return float(self.last_capture_cost) * (1.0 - share) / share

    def due(self, force: bool = False) -> bool:
        """Intention: whether a capture would be written now — asked BEFORE the records are built, so nothing is built
        to be thrown away (measured 2026-10-29: the whole record was built on every call and dropped on all but one
        in the pace)."""
        return bool(force) or (time.time() - self.last_capture_time >= self.pace())

    def list_generations(self) -> list[dict]:
        """Intention: enumerate verified published generations in chronological order."""
        published = []
        if not self.archive_dir.exists():
            return published

        for entry in sorted(self.archive_dir.iterdir()):
            if entry.is_dir() and entry.name.startswith("gen_"):
                manifest_path = entry / "manifest.json"
                if manifest_path.exists():
                    try:
                        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                        if manifest.get("status") != "published":
                            continue

                        # Codex-117 integrity validation: verify every payload's length and SHA256 digest
                        payloads = manifest.get("payloads", {})
                        if not payloads:
                            raise ValueError(f"No payloads declared in manifest for {entry.name}")
                        for pname, pmeta in payloads.items():
                            pfile = entry / pmeta.get("file", "")
                            # Intention (2026-11-01): a payload compressed in place once the KG held it exactly
                            # (warp2/store/raw_captures.py) is read through its .gz.
                            packed = pfile.with_name(pfile.name + ".gz")
                            if not pfile.is_file() and not packed.is_file():
                                raise FileNotFoundError(f"Missing payload file {pmeta.get('file')} in {entry.name}")
                            data = pfile.read_bytes() if pfile.is_file() else gzip.decompress(packed.read_bytes())
                            if len(data) != pmeta.get("size_bytes"):
                                raise ValueError(f"Size mismatch for {pname} in {entry.name}: {len(data)} != {pmeta.get('size_bytes')}")
                            if compute_sha256(data) != pmeta.get("sha256"):
                                raise ValueError(f"SHA-256 mismatch for {pname} in {entry.name}")

                        published.append({
                            "generation": manifest.get("generation"),
                            "cascade_id": manifest.get("cascade_id"),
                            "dir": str(entry),
                            "timestamp": manifest.get("timestamp"),
                            "label": manifest.get("label"),
                            "child_mark": manifest.get("child_mark"),
                            "manifest_sha256": compute_sha256(manifest_path.read_bytes()),
                        })
                    except Exception as exc:
                        try:
                            from warp2.record.swallowed import noted
                            noted("projects/behemoth_eye/eye/in_flight_capture.py:list_generations", exc)
                        except Exception:   # fault: ok the note itself failed; the outer error is already handled here
                            pass
                        continue
        return published
