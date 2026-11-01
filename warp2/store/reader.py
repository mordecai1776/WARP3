# WARP2/warp2/store/reader.py
# Pathway   : WARP2/warp2/store/reader.py
# Used by   : warp2/external.py; external assistants reading the live graph.
# Uses      : store schema, warp2/store/store.py (`store_home` — the one
#             definition of where the store's bytes live), canonical runtime
#             resolver, sqlite3, warp2/tags/lane.py (lane_path — which lane the KG is in).
# Description: bounded, snapshot-consistent reads without store recovery or writes.
# User intention: outside LLMs can use the graph without owning its writer.
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from warp2.record.stop import runtime_dir
from warp2.store.schema import RELATIONS
from warp2.store.store import store_home
from warp2.util import sha256_hex


class GraphReader:
    """One short read transaction per request, retaining every provenance field."""

    def __init__(self, state, view_path=None):
        """Intention: settle the store folder and pick the view file for it (named from the folder) unless one is
        given.
        """
        self.state = store_home(Path(state).resolve())
        self.identity = sha256_hex(str(self.state).encode("utf-8"))[:12]
        self.path = Path(view_path) if view_path else (
            runtime_dir() / "store" / f"view-{self.identity}.sqlite3")

    def read(self, operation="info", subject="", text="", relation="",
             limit=40, after=0, snapshot="", backward=False):
        """Read a bounded page; reject a cursor whose projection has changed."""
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("limit must be an integer from 1 to 200")
        if type(after) is not int or after < 0:
            raise ValueError("after must be a nonnegative integer")
        if any(not isinstance(x, str) or len(x) > 1000 for x in (subject, text, relation)):
            raise ValueError("query strings must be at most 1000 characters")
        if relation and relation not in RELATIONS:
            raise ValueError("unknown relation; use graph_info for the vocabulary")
        if operation not in ("info", "entity", "search", "neighbors", "history"):
            raise ValueError("unknown graph operation")
        if operation in ("entity", "neighbors", "history") and not subject:
            raise ValueError("a subject is required")
        if after and not snapshot:
            raise ValueError("continuation requires the previous snapshot")
        db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, timeout=2)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            deadline = time.monotonic() + 2
            db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            db.execute("BEGIN")
            meta = dict(db.execute("SELECT name,value FROM meta"))
            from warp2.tags.lane import lane_path
            lane = str(lane_path(self.state).resolve())
            if meta.get("lane") != lane or meta.get("replay_version") != "2":
                raise ValueError("projection identity/version mismatch; recovery belongs to Warp")
            head = meta.get("head", "")
            if snapshot and snapshot != head:
                raise ValueError("snapshot expired; restart the query")
            result = {"graph_id": self.identity, "snapshot": head,
                      "applied": int(meta.get("applied", 0)), "schema_version": 1,
                      "freshness": "projection snapshot; journal may be ahead"}
            if operation == "info":
                return {**result, "relations": RELATIONS, "read_only": True,
                        "limits": {"rows": 200, "bytes": 65536, "seconds": 2,
                                   "neighbor_depth": 1}}
            where, params = ["f.id > ?"], [after]
            if operation != "history":
                where.extend(["f.valid_to IS NULL", "(f.attr IS NULL OR NOT EXISTS "
                    "(SELECT 1 FROM fact n WHERE n.subject=f.subject AND n.attr=f.attr "
                    "AND n.valid_to IS NULL AND n.id>f.id))"])
            if operation in ("entity", "history"):
                where.append("f.subject=?")
                params.append(subject)
            if operation == "neighbors":
                where.extend([f"f.{'object' if backward else 'subject'}=?", "f.object IS NOT NULL"])
                params.append(subject)
            if relation:
                where.append("f.relation=?")
                params.append(relation)
            join = ""
            if operation == "search":
                if not text.strip():
                    raise ValueError("search text is required")
                # Literal phrase, not caller-controlled FTS operators or SQL.
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='fact_text'").fetchone():
                    join = " JOIN fact_text ON fact_text.rowid=f.id"
                    where.append("fact_text MATCH ?")
                    params.append('"' + text.replace('"', '""') + '"')
                else:
                    literal = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                    where.append("(f.subject LIKE ? ESCAPE '\\' OR f.value LIKE ? ESCAPE '\\')")
                    params.extend([f"%{literal}%"] * 2)
            rows = db.execute(f"SELECT f.* FROM fact f{join} WHERE " + " AND ".join(where)
                              + " ORDER BY f.id LIMIT ?", (*params, limit + 1))
            items, used, truncated = [], 0, False
            for raw in rows:
                fact = dict(raw)
                size = len(json.dumps(fact, ensure_ascii=False).encode("utf-8"))
                if len(items) >= limit or used + size > 60000:
                    truncated = True
                    break
                items.append(fact)
                used += size
            if truncated and not items:
                raise ValueError("single fact exceeds response budget")
            return {**result, "items": items, "truncated": truncated,
                    "next_after": items[-1]["id"] if truncated else None}
        finally:
            db.close()
