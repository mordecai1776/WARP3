# WARP3/warp2/store/reader.py
# Pathway   : WARP3/warp2/store/reader.py
# Used by   : warp2/external.py; external assistants reading the live graph.
# Uses      : store schema, warp2/store/store.py (`store_home` — the one
#             definition of where the store's bytes live), warp2/store/small_kg/kg.py
#             (the KG as the record holds it small - BUILD_LOG 1656c),
#             warp2/tags/lane.py (open_lane — the KG's record), warp2/record/evidence.py.
# Description: bounded reads without store recovery or writes, answered from the
#             dehydrated tag KG (no view file any more).
# User intention: outside LLMs can use the graph without owning its writer. (Andrew,
#             2026-11-15 13:59: "The KG should be the dehydrated tag one.")
from __future__ import annotations

import json
from pathlib import Path

from warp2.store.schema import RELATIONS
from warp2.store.store import store_home
from warp2.util import sha256_hex


class GraphReader:
    """One bounded read per request, retaining every provenance field."""

    def __init__(self, state, view_path=None):
        """Intention: settle the store folder; the KG is opened at the first read and kept (`view_path` is taken
        for old callers and not used - there is no view)."""
        self.state = store_home(Path(state).resolve())
        self.identity = sha256_hex(str(self.state).encode("utf-8"))[:12]
        self._kg = None

    def kg(self):
        """Intention: the small KG of this store, opened once, read only (nothing here writes the lane)."""
        if self._kg is None:
            from warp2.record.evidence import Evidence
            from warp2.store.small_kg.kg import shared_kg
            from warp2.tags.lane import open_lane
            self._kg = shared_kg(self.state, open_lane(self.state), Evidence(self.state / "evidence"))
        return self._kg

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
        kg = self.kg()
        with kg._lock:
            kg.catch_up()
            head = str(kg.edge.lane._last_entry().get("hash") or "")
            if snapshot and snapshot != head:
                raise ValueError("snapshot expired; restart the query")
            from warp2.tags.lane import lane_path
            result = {"graph_id": self.identity, "snapshot": head, "applied": int(kg.edge.seq) + 1,
                      "schema_version": 1, "freshness": "the record as written, to its last entry",
                      "lane": str(lane_path(self.state))}
            if operation == "info":
                return {**result, "relations": RELATIONS, "read_only": True,
                        "limits": {"rows": 200, "bytes": 65536, "seconds": 2, "neighbor_depth": 1}}
            if operation in ("entity", "history"):
                found = kg.history(subject) if operation == "history" else kg.current(subject=subject)
            elif operation == "neighbors":
                found = [row for row in (kg.current(obj=subject) if backward else kg.current(subject=subject))
                         if row.get("object") is not None]
            else:
                if not text.strip():
                    raise ValueError("search text is required")
                found = kg.search(text, limit=after + limit * 8 + 1)
            if operation != "history":
                newest: dict = {}
                for row in found:
                    if row.get("attr") is not None:
                        pair = (row["subject"], row["attr"])
                        newest[pair] = max(newest.get(pair, 0), int(row["id"]))
                found = [row for row in found if row.get("attr") is None
                         or newest[(row["subject"], row["attr"])] == int(row["id"])]
            rows = sorted((row for row in found if int(row["id"]) > after
                           and (not relation or row.get("relation") == relation)), key=lambda row: int(row["id"]))
            items, used, truncated = [], 0, False
            for fact in rows:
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
