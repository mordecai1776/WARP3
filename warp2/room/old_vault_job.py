# WARP3/warp2/room/old_vault_job.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/old_vault_job.py
#  Used by   : warp2/room/odd_jobs.py (JOBS, after the transfer), tests.
#  Uses      : warp2/room/odd_job.py (OddJob, room_folder), warp2/vault/reader.py (Vault - read only),
#              warp2/corpus/convert/outside.py (BringIn, OneAtATime - the warp's own door),
#              warp2/corpus/convert/memory.py (free_bytes), warp2/record/kept_file.py; stdlib json, os, tempfile, pathlib.
#  Description:
#    THE OLD VAULT TAKEN INTO THE KG, FILE BY FILE. The old vault (state/room/old_vault.json names its folder) is
#    the only copy of the trees it holds, packed with zlib. Its packs cannot go in as they are (they would be no
#    smaller, and they are zip). So each file is taken out of it: a handful at a time - as many as the memory free
#    can lift - each file read from the vault (every piece checked against its sha256 by the reader), written to
#    a folder outside the state, and handed to the warp's own door, which dehydrates it, codes its part, proves
#    the KG gives back its very bytes, tells the KG, and removes the written copy. A file whose very bytes the KG
#    already holds is not read out at all: the KG is told it is the same. How far it has got is kept
#    (state/room/old_vault_at.json), so it goes on from there after any stop. A file the door does not take
#    (kept no smaller, too big to lift, already dehydrated) is written down (state/room/old_vault_left.jsonl) and
#    stays in the vault. The vault is only ever read here. When every file of every tree is in the KG and none
#    was left, the packs are removed (each of their files is proved in the KG by then); with any left, the packs
#    stay and the count is said. (BUILD_LOG 2312) A file of any size is read out a stored piece at a time, and a
#    big one goes in by pieces; once the packs are gone the vault's own record - its index and manifests, with
#    every tag record - is brought in through the same door.
#  User intention (Andrew, 2026-11-26 23:03): "make sure everything gets dehydrated and then internally compressed
#    as needed and make sure it is not putting in things that are already in the kg"; 23:18: "have it delete that
#    outside storage as it goes into the kg"; 23:38: "then get to the things that you still need to build".
#    BUILD_LOG 2307.
# ============================================================================
"""The old vault's files brought into the KG a handful at a time, and its packs removed when all are in."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.room.odd_job import OddJob, room_folder


def out_folder() -> Path:
    """Intention: where a file read out of the vault waits for the door - outside the state and off OneDrive."""
    return Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "WARP3" / "old_vault_out"


class Place:
    """Intention: what the job keeps - where the vault is, how far each tree has got, and what was left."""

    def __init__(self, state) -> None:
        """Intention: the three files, under state/room."""
        home = room_folder(state)
        self.named, self.at_file, self.left_file = home / "old_vault.json", home / "old_vault_at.json", home / "old_vault_left.jsonl"

    def vault(self) -> Path | None:
        """Intention: the old vault's folder, when one is named and still has its index."""
        folder = (read_kept(self.named, dict) or {}).get("vault")
        return Path(folder) if folder and (Path(folder) / "index.sqlite3").is_file() else None

    def at(self) -> dict:
        """Intention: how far it has got - {"trees": {tree: last path done}, "finished": [trees], counts}."""
        got = read_kept(self.at_file, dict) or {}
        got.setdefault("trees", {})
        got.setdefault("finished", [])
        for count in ("in", "same", "left"):
            got.setdefault(count, 0)
        return got

    def keep(self, at: dict) -> None:
        """Intention: how far it has got, written whole."""
        write_kept(self.at_file, at)

    def leave(self, tree: str, path: str, why: str) -> None:
        """Intention: one file that stays in the vault written down, with why."""
        self.left_file.parent.mkdir(parents=True, exist_ok=True)
        with self.left_file.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"tree": tree, "path": path, "why": why}) + "\n")


class Handful:
    """Intention: the next files of one tree, as many as the memory free now can lift, read from the vault's list."""

    def __init__(self, vault, tree: str, after: str) -> None:
        """Intention: one page of the tree's list from where it had got to; the files of it that fit together."""
        from warp2.corpus.convert.memory import free_bytes
        page = vault.entries(tree, after=after)
        self.last, self.files, self.others, held = after, [], 0, 0
        for entry in page:
            size = int(entry.get("size") or 0)
            if entry["kind"] == "file" and self.files and held + size > free_bytes() // 2 ** 3:
                break
            self.last = entry["path"]
            if entry["kind"] != "file":
                self.others += 1
                continue
            self.files.append(entry)
            held += size
        self.ended = not page


class OldVault(OddJob):
    """Intention: the old vault's files into the KG through the warp's own door, the vault only read; its packs
    removed when every file is in and none was left."""

    name = "the_old_vault"
    adapts = True

    def waits(self, state) -> bool:
        """Intention: there is work while a vault is named, has its packs, and not every tree has been gone through."""
        place = Place(state)
        vault = place.vault()
        if vault is None or place.at().get("all"):
            return False
        return (vault / "packs").is_dir() and any((vault / "packs").iterdir())

    def work(self, state, stop, say) -> None:
        """Intention: each tree in turn, a handful at a time, until done or told to stop; then the packs, if all is in."""
        from warp2.vault.reader import Vault
        place = Place(state)
        folder = place.vault()
        if folder is None:
            return
        self._state = Path(state)
        vault = Vault(folder)
        try:
            for tree in [r["name"] for r in vault.roots()]:
                if stop():
                    return
                if tree not in place.at()["finished"]:
                    self._tree(state, place, vault, tree, stop, say)
            at = place.at()
            every = all(r["name"] in at["finished"] for r in vault.roots())
            if every:
                # every tree has been gone through: the job has no more work, whatever was left in the vault
                at["all"] = True
                place.keep(at)
        finally:
            vault.close()
        if every and not stop():
            self._packs(folder, at, say)

    def _tree(self, state, place: Place, vault, tree: str, stop, say) -> None:
        """Intention: one tree's files through the door, handful after handful, from where it had got to."""
        from warp2.corpus.convert.outside import BringIn, OneAtATime
        collection, out = f"old_vault_{tree}", out_folder() / tree
        out.mkdir(parents=True, exist_ok=True)
        one = OneAtATime(state, collection)
        if one.other():
            say(f"another run (process {one.other()}) is bringing {collection} in; this one does nothing")
            return
        one.take()
        door = BringIn(state, collection, out, say)
        try:
            while not stop():
                at = place.at()
                hand = Handful(vault, tree, at["trees"].get(tree, ""))
                if hand.ended:
                    at["finished"].append(tree)
                    place.keep(at)
                    say(f"old vault: {tree} is finished - {at['in']:,} in, {at['same']:,} already in the KG, {at['left']:,} left in the vault")
                    return
                self._hand(place, vault, tree, hand, door, out, at, stop)
                at["trees"][tree] = hand.last
                place.keep(at)
                say(f"old vault: {tree} at {hand.last} - {at['in']:,} in, {at['same']:,} already in the KG, {at['left']:,} left")
        finally:
            door.close()
            one.give()

    def _hand(self, place: Place, vault, tree: str, hand: Handful, door, out: Path, at: dict, stop) -> None:
        """Intention: one handful - a file the KG already holds is told the same and not read out; the others are
        read out of the vault, handed to the door, and counted in or left by whether the door removed them."""
        import shutil
        from warp2.corpus.convert import in_pieces
        written = []
        for entry in hand.files:
            path, sha, size = entry["path"], entry.get("file_sha256") or "", int(entry.get("size") or 0)
            held = door.already.where(sha) if sha else None
            if held is not None:
                said = {"kind": "kept_file", "sha256": sha, "bytes": size, "same_as": held, "came_from": f"old vault {tree}:{path}"}
                for attr, value in said.items():
                    door.store.assert_fact(f"{door.collection}/{path}", "has", attr=attr, value=value)
                at["same"] += 1
                continue
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            self._read_out(vault, tree, path, target)
            written.append((path, target))
        seen = [(target, target.stat().st_mtime_ns, target.stat().st_size) for _path, target in written]
        if seen:
            door.folder(seen, None, None)
        for path, target in written:
            if target.exists():
                target.unlink()
                # the pieces cut from a big file the door did not take are this run's own copies; the file is in the vault
                shutil.rmtree(in_pieces.pieces_folder(out, target), ignore_errors=True)
                place.leave(tree, path, "the door did not take it (kept no smaller, or not given back)")
                at["left"] += 1
            else:
                at["in"] += 1

    @staticmethod
    def _read_out(vault, tree: str, path: str, target: Path) -> None:
        """Intention (BUILD_LOG 2312): one file written out of the vault a stored piece at a time, so a file of any
        size is read out without lifting it whole; the whole file's sha256 and size are checked as it is written."""
        import hashlib
        row = vault.entry(tree, path)
        whole, size = hashlib.sha256(), 0
        with target.open("wb") as out:
            for sha in json.loads(row["chunks_json"] or "[]"):
                raw = vault.object(sha)
                out.write(raw)
                whole.update(raw)
                size += len(raw)
        if (row["file_sha256"] and whole.hexdigest() != row["file_sha256"]) or size != int(row["size"]):
            target.unlink(missing_ok=True)
            raise ValueError(f"{tree}:{path} did not come out of the vault as the file it holds")

    def _packs(self, folder: Path, at: dict, say) -> None:
        """Intention (Andrew 2026-11-26 23:18: "have it delete that outside storage as it goes into the kg"): with
        every tree finished and no file left, each pack is removed - every file in it is proved in the KG. With any
        left, the packs stay and it is said."""
        if at["left"]:
            say(f"old vault: every tree is finished; {at['left']:,} files were left, so the packs stay (state/room/old_vault_left.jsonl)")
            return
        for pack in sorted((folder / "packs").iterdir()):
            pack.unlink()
        say(f"old vault: all of it is in the KG ({at['in']:,} in, {at['same']:,} already there); the packs are removed")
        # Intention (BUILD_LOG 2312): what is left of the vault is its own record - the index and the manifests,
        # with every tag record it held - and that goes into the KG too, through the same door (big ones by pieces).
        from warp2.corpus.convert.outside import bring_in
        bring_in(self._state, "old_vault_records", folder, say=say)
