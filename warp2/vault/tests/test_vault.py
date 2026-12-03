# WARP3/warp2/vault/tests/test_vault.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/tests/test_vault.py
#  Used by   : pytest.
#  Uses      : warp2/vault/reader.py, warp2/vault/verify.py.
#  Description:
#    Holds the vault reader to giving back exactly what was stored, refusing
#    loudly when it cannot, and never writing. Builds a small vault in the same
#    format as the real one so none of this is tested against a double.
#  User intention (Andrew):
#    The vault holds the only copy of THE_LOOM — 640,860 files, 126 GB, sources
#    deleted. Every test here is a way that could be quietly wrong.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import sqlite3
import zlib

import pytest

from warp2.vault import verify as V
from warp2.vault.reader import HEADER, MAGIC, CODEC, Vault, VaultError


def _make_vault(tmp_path, files: dict, chunk: int = 16):
    """Write a vault in WARP's format. Tests may write; the reader may not."""
    root = tmp_path / "vault"
    (root / "packs").mkdir(parents=True)
    db = sqlite3.connect(root / "index.sqlite3")
    db.executescript("""
        CREATE TABLE roots (name TEXT PRIMARY KEY, source_path TEXT NOT NULL,
            started_at TEXT NOT NULL, completed_at TEXT, source_fingerprint TEXT,
            manifest_path TEXT, manifest_sha256 TEXT, entries INTEGER NOT NULL DEFAULT 0,
            files INTEGER NOT NULL DEFAULT 0, original_bytes INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE entries (root_name TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL,
            size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL, mode INTEGER NOT NULL,
            attrs INTEGER NOT NULL, file_sha256 TEXT, chunks_json TEXT NOT NULL DEFAULT '[]',
            link_target TEXT, PRIMARY KEY (root_name, path));
        CREATE TABLE objects (sha256 TEXT PRIMARY KEY, pack_no INTEGER NOT NULL,
            payload_offset INTEGER NOT NULL, compressed_bytes INTEGER NOT NULL,
            original_bytes INTEGER NOT NULL, codec TEXT NOT NULL);
        CREATE TABLE errors (root_name TEXT NOT NULL, path TEXT NOT NULL, error TEXT NOT NULL,
            recorded_at TEXT NOT NULL, PRIMARY KEY (root_name, path));
    """)
    pack = root / "packs" / "pack-00000.wvp"
    handle = pack.open("wb")
    total = 0
    for path, body in files.items():
        pieces = [body[i:i + chunk] for i in range(0, len(body), chunk)] or [b""]
        shas = []
        for piece in pieces:
            sha = hashlib.sha256(piece).hexdigest()
            shas.append(sha)
            if db.execute("SELECT 1 FROM objects WHERE sha256=?", (sha,)).fetchone():
                continue
            packed = zlib.compress(piece)
            handle.write(HEADER.pack(MAGIC, bytes.fromhex(sha), len(piece), len(packed), CODEC))
            offset = handle.tell()
            handle.write(packed)
            db.execute("INSERT INTO objects VALUES (?,?,?,?,?,?)",
                       (sha, 0, offset, len(packed), len(piece), "zlib"))
        db.execute("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?)",
                   ("R", path, "file", len(body), 0, 0o644, 0,
                    hashlib.sha256(body).hexdigest(), json.dumps(shas), None))
        total += len(body)
    handle.close()
    db.execute("INSERT INTO roots (name, source_path, started_at, completed_at, entries,"
               " files, original_bytes) VALUES ('R','C:/old','t0','t1',?,?,?)",
               (len(files), len(files), total))
    db.commit()
    db.close()
    return root


def test_a_captured_file_comes_back_byte_for_byte(tmp_path):
    body = b"def build():\n    return 1\n" * 40
    vault = Vault(_make_vault(tmp_path, {"src/a.py": body}))
    assert vault.read("R", "src/a.py") == body


def test_a_file_split_over_many_chunks_is_reassembled_in_order(tmp_path):
    # Intention: the whole file's digest is checked as well as each chunk's, so
    # a file cannot come back wrong because two right chunks were joined the
    # wrong way round. The real vault has files of 61 chunks.
    body = bytes(range(256)) * 12
    vault = Vault(_make_vault(tmp_path, {"big.bin": body}, chunk=7))
    assert len(json.loads(vault.entry("R", "big.bin")["chunks_json"])) > 20
    assert vault.read("R", "big.bin") == body


def test_the_same_bytes_are_stored_once(tmp_path):
    vault = Vault(_make_vault(tmp_path, {"a.txt": b"same" * 8, "b.txt": b"same" * 8}))
    assert vault.counts()["objects"] < 4
    assert vault.read("R", "a.txt") == vault.read("R", "b.txt")


def test_a_damaged_object_is_named_not_swallowed(tmp_path):
    """Intention: on the only copy of something, a silent mismatch is the
    failure that cannot be noticed later. The digest is checked on the way out
    and the error says which object."""
    root = _make_vault(tmp_path, {"a.txt": b"the original bytes"})
    pack = root / "packs" / "pack-00000.wvp"
    raw = bytearray(pack.read_bytes())
    raw[-1] ^= 0xFF                      # flip a bit in the stored payload
    pack.write_bytes(bytes(raw))
    vault = Vault(root)
    with pytest.raises(VaultError) as broke:
        vault.read("R", "a.txt")
    assert "a.txt" in str(broke.value) or "decompress" in str(broke.value) or "digest" in str(broke.value)


def test_an_object_the_index_does_not_know_is_refused(tmp_path):
    vault = Vault(_make_vault(tmp_path, {"a.txt": b"x"}))
    with pytest.raises(VaultError) as missing:
        vault.object("0" * 64)
    assert "not in vault index" in str(missing.value)


def test_a_file_that_is_not_there_says_so(tmp_path):
    vault = Vault(_make_vault(tmp_path, {"a.txt": b"x"}))
    with pytest.raises(VaultError):
        vault.read("R", "nope.txt")


def test_it_can_be_searched_and_listed_a_page_at_a_time(tmp_path):
    # Intention: 642,307 entries in one tree — every listing is bounded and
    # resumable, or the reader cannot be used on the tree it was written for.
    files = {f"src/mod_{i:03d}.py": f"body {i}".encode() for i in range(30)}
    vault = Vault(_make_vault(tmp_path, files))
    first = vault.entries("R", limit=10)
    assert len(first) == 10
    second = vault.entries("R", limit=10, after=first[-1]["path"])
    assert second[0]["path"] > first[-1]["path"]
    assert [e["path"] for e in vault.find("R", "mod_007")] == ["src/mod_007.py"]


def test_restoring_writes_the_exact_bytes_to_disk(tmp_path):
    body = b"restore me exactly\n" * 5
    vault = Vault(_make_vault(tmp_path, {"a.txt": body}))
    out = vault.restore("R", "a.txt", tmp_path / "out" / "a.txt")
    assert out.read_bytes() == body


def test_the_reader_cannot_write_to_the_vault(tmp_path):
    """THE RULE THAT MATTERS MOST HERE.

    Intention: the index is opened read-only and immutable. When the archive is
    the only copy, the safest reader is one that could not damage it if it
    tried — so this asserts the connection itself refuses a write.
    """
    vault = Vault(_make_vault(tmp_path, {"a.txt": b"x"}))
    with pytest.raises(sqlite3.OperationalError):
        vault.db.execute("DELETE FROM objects")


def test_the_deep_verify_checks_everything_and_says_how_much(tmp_path):
    vault = Vault(_make_vault(tmp_path, {"a.txt": b"a" * 40, "b.txt": b"b" * 40}, chunk=8))
    report = V.verify_objects(vault, seconds=10.0)
    assert report["done"] is True
    assert report["checked"] == vault.counts()["objects"]
    assert report["failed"] == [] and report["ok"] == report["checked"]


def test_the_verify_resumes_exactly_where_it_stopped(tmp_path):
    # Intention: 645,951 objects cannot be checked in one sitting. The cursor is
    # the digest order, so nothing is repeated and nothing is skipped.
    vault = Vault(_make_vault(tmp_path, {f"f{i}.txt": f"body {i}".encode() for i in range(12)}))
    first = V.verify_objects(vault, seconds=0.0, batch=3)
    assert first["done"] is False
    total = first["checked"]
    report = first
    while not report["done"]:
        report = V.verify_objects(vault, after=report["cursor"], seconds=0.0, batch=3)
        total += report["checked"]
    assert total == vault.counts()["objects"]


def test_the_verify_does_not_stop_at_the_first_broken_object(tmp_path):
    """Intention: the first broken object is the least interesting fact about a
    damaged archive. You want the full extent."""
    root = _make_vault(tmp_path, {"a.txt": b"one", "b.txt": b"two", "c.txt": b"three"})
    pack = root / "packs" / "pack-00000.wvp"
    raw = bytearray(pack.read_bytes())
    for spot in (HEADER.size + 1, len(raw) - 2):
        raw[spot] ^= 0xFF
    pack.write_bytes(bytes(raw))
    report = V.verify_objects(Vault(root), seconds=10.0)
    assert report["done"] is True
    assert len(report["failed"]) >= 1
    assert report["checked"] == 3


def test_a_file_pointing_at_a_missing_object_is_found(tmp_path):
    """Intention: the hole the object walk cannot see — the missing object is
    not there to be walked, so only the reference check finds it."""
    root = _make_vault(tmp_path, {"a.txt": b"x"})
    db = sqlite3.connect(root / "index.sqlite3")
    db.execute("UPDATE entries SET chunks_json = ? WHERE path = 'a.txt'",
               (json.dumps(["f" * 64]),))
    db.commit(); db.close()
    report = V.verify_references(Vault(root), "R", seconds=10.0)
    assert report["missing"] and report["missing"][0]["sha256"] == "f" * 64


def test_a_partial_check_never_reads_as_a_clean_bill(tmp_path):
    # Intention: "verify passed" is not a receipt. It has to say what it does
    # NOT establish, or a partial pass gets read as a whole one.
    vault = Vault(_make_vault(tmp_path, {f"f{i}.txt": f"b{i}".encode() for i in range(10)}))
    partial = V.verify_objects(vault, seconds=0.0, batch=2)
    note = V.receipt(vault, partial, {"files": 0, "missing": [], "done": False})
    assert note["complete"] is False
    assert "unverified" in note["establishes"]
    whole = V.verify_objects(vault, seconds=30.0)
    good = V.receipt(vault, whole, {"files": 10, "missing": [], "done": True})
    assert good["complete"] is True


def _write_manifest(root_dir, entries_rows, name="R"):
    """Write a manifest the way WARP's capture wrote it: one zlib stream of
    canonical JSON lines, and the digest of the UNCOMPRESSED lines."""
    import zlib as _zlib
    manifests = root_dir / "manifests"
    manifests.mkdir(exist_ok=True)
    raw = hashlib.sha256()
    compressor = _zlib.compressobj(level=9)
    out = (manifests / f"{name}.manifest.jsonl.zlib").open("wb")
    for record in entries_rows:
        line = (json.dumps(record, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")) + "\n").encode("utf-8")
        raw.update(line)
        out.write(compressor.compress(line))
    out.write(compressor.flush())
    out.close()
    db = sqlite3.connect(root_dir / "index.sqlite3")
    db.execute("UPDATE roots SET manifest_sha256 = ? WHERE name = ?", (raw.hexdigest(), name))
    db.commit(); db.close()
    return raw.hexdigest()


def _rows_of(vault, root="R"):
    rows = []
    for r in vault.db.execute("SELECT * FROM entries WHERE root_name=? ORDER BY path", (root,)):
        record = dict(r)
        record["chunks"] = json.loads(record.pop("chunks_json"))
        rows.append(record)
    return rows


def test_the_manifest_is_the_independent_witness(tmp_path):
    """THE CHECK THE OTHER TWO CANNOT MAKE.

    Intention: the object walk proves what is stored is intact; the reference
    walk proves every file points at something that exists. Neither notices if
    the INDEX ITSELF has drifted since capture — they would agree on the wrong
    answer. The manifest was written once, at capture, and its digest recorded.
    """
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one", "b.txt": b"two"})
    vault = Vault(root)
    _write_manifest(root, _rows_of(vault))
    got = M.check_root(Vault(root), "R")
    assert got["ok"] is True
    assert got["entries_agree"] is True
    assert got["manifest_lines"] == 2


def test_a_manifest_that_changed_since_capture_is_caught(tmp_path):
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one"})
    _write_manifest(root, _rows_of(Vault(root)))
    path = root / "manifests" / "R.manifest.jsonl.zlib"
    tampered = _rows_of(Vault(root))
    tampered[0]["size"] = 999
    _write_manifest(root, tampered)          # rewrites the file...
    db = sqlite3.connect(root / "index.sqlite3")
    db.execute("UPDATE roots SET manifest_sha256 = 'a' * 0 || ?",
               ("0" * 64,))                  # ...but the recorded digest is the old one
    db.commit(); db.close()
    got = M.check_root(Vault(root), "R")
    assert got["ok"] is False
    assert "does not match" in got["reason"]
    assert path.exists()


def test_a_missing_manifest_is_reported_not_ignored(tmp_path):
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one"})
    got = M.check_root(Vault(root), "R")
    assert got["ok"] is False
    assert "missing" in got["reason"]


def test_the_index_drifting_from_the_manifest_is_found_entry_by_entry(tmp_path):
    # Intention: the digest says the manifest is unchanged. This says the index
    # still agrees with it — same size, same digest, same chunk list.
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one", "b.txt": b"two"})
    _write_manifest(root, _rows_of(Vault(root)))
    db = sqlite3.connect(root / "index.sqlite3")
    db.execute("UPDATE entries SET size = 999 WHERE path = 'b.txt'")
    db.commit(); db.close()
    report = M.compare_entries(Vault(root), "R", seconds=10.0)
    assert report["done"] is True
    assert report["differs"] == ["b.txt"]


def test_an_entry_the_index_lost_is_found(tmp_path):
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one", "b.txt": b"two"})
    _write_manifest(root, _rows_of(Vault(root)))
    db = sqlite3.connect(root / "index.sqlite3")
    db.execute("DELETE FROM entries WHERE path = 'b.txt'")
    db.commit(); db.close()
    report = M.compare_entries(Vault(root), "R", seconds=10.0)
    assert report["absent"] == ["b.txt"]


def test_hashing_the_manifest_does_not_parse_it(tmp_path):
    """Intention: the digest is over the raw bytes, so splitting them into
    lines to hash them is work that changes nothing — and it WAS the whole
    cost. Measured: THE_LOOM's 642,307-entry manifest could not be hashed
    inside 42 seconds by the line-splitting version, and takes 0.81s this way."""
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {f"f{i}.txt": f"body {i}".encode() for i in range(50)})
    _write_manifest(root, _rows_of(Vault(root)))
    path = root / "manifests" / "R.manifest.jsonl.zlib"
    fast = M.digest(path)
    slow = M.digest(path, parse=True)
    assert fast["sha256"] == slow["sha256"]
    assert fast["lines"] == slow["lines"] == 50
    assert fast["files"] == 0 and slow["files"] == 50   # counts only when asked


def _write_tag_manifest(root_dir, tags, name="R"):
    """Write a tag-web manifest the way `tagify` wrote it, and record its digest."""
    import zlib as _zlib
    manifests = root_dir / "manifests"
    manifests.mkdir(exist_ok=True)
    raw = hashlib.sha256()
    compressor = _zlib.compressobj(level=9)
    out = (manifests / f"{name}.tag-web.jsonl.zlib").open("wb")
    for record in tags:
        line = (json.dumps(record, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")) + "\n").encode("utf-8")
        raw.update(line)
        out.write(compressor.compress(line))
    out.write(compressor.flush())
    out.close()
    db = sqlite3.connect(root_dir / "index.sqlite3")
    for column in ("tagged_at TEXT", "tag_count INTEGER", "tag_manifest_path TEXT",
                   "tag_manifest_sha256 TEXT"):
        try:
            db.execute(f"ALTER TABLE roots ADD COLUMN {column}")
        except sqlite3.OperationalError:
            pass
    db.execute("UPDATE roots SET tagged_at='t2', tag_count=?, tag_manifest_sha256=? "
               "WHERE name=?", (len(tags), raw.hexdigest(), name))
    db.commit(); db.close()
    return raw.hexdigest()


def test_the_tag_manifest_is_checked_like_the_entry_one(tmp_path):
    # Intention: the vault holds more than files — 1,337,646 dehydrated tag
    # records across its two roots — and that second manifest has its own
    # digest recorded at capture.
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one"})
    _write_tag_manifest(root, [{"tag_id": "t1", "body_sha256": "a" * 64},
                               {"tag_id": "t2", "body_sha256": "b" * 64}])
    got = M.check_tags(Vault(root), "R")
    assert got["ok"] is True
    assert got["manifest_tags"] == got["index_tags"] == 2


def test_a_root_that_was_never_tagified_says_so_rather_than_failing_silently(tmp_path):
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one"})
    got = M.check_tags(Vault(root), "R")
    assert got["ok"] is False and "never tagified" in got["reason"]


def test_a_tag_count_that_disagrees_is_caught(tmp_path):
    from warp2.vault import manifest as M
    root = _make_vault(tmp_path, {"a.txt": b"one"})
    _write_tag_manifest(root, [{"tag_id": "t1"}, {"tag_id": "t2"}])
    db = sqlite3.connect(root / "index.sqlite3")
    db.execute("UPDATE roots SET tag_count = 99 WHERE name='R'")
    db.commit(); db.close()
    got = M.check_tags(Vault(root), "R")
    assert got["ok"] is False and got["tags_agree"] is False


def test_the_reader_reports_every_column_the_capture_recorded(tmp_path):
    """THE BUG THIS TEST EXISTS FOR.

    Intention: the first `roots()` named nine columns and the real table has
    fifteen, so the tag manifest's digest and count were invisible — and the
    check reported "never tagified" about a root holding 1,243,295 tag records.
    A reader over an archive does not get to decide which of its facts matter.
    """
    root = _make_vault(tmp_path, {"a.txt": b"one"})
    _write_tag_manifest(root, [{"tag_id": "t1"}])
    row = Vault(root).roots()[0]
    for column in ("tagged_at", "tag_count", "tag_manifest_sha256",
                   "source_fingerprint", "manifest_sha256"):
        assert column in row, f"roots() hides {column}"
