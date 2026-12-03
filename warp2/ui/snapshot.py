# WARP3/warp2/ui/snapshot.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ui/snapshot.py
#  Used by   : warp2/ui/observer.py, warp2/app/feed.py (each part of the
#              reading on its own - PARTS, read_part, compose; BUILD_LOG
#              1644c), callers.
#  Uses      : warp2.record.stop, warp2.util, warp2/store/store.py
#              (`store_home` — the one definition of where the store lives;
#              its view's weight() - every fact counted on the numbers, BUILD_LOG 1655c),
#              warp2/progress/gather.py (is it improving, is it healthy).
#  Description:
#    Headless state gatherer for the dashboard and cockpit. Collects a complete,
#    read-only view of WARP3's standing without requiring tkinter or GUI libraries.
#    The whole-table counts (facts per relation, facts per web, every fact
#    ever) and the lens boards are read again only as often as their own
#    measured cost allows (SavePace: about a tenth of the time), not every 25 s.
#    Each part of the reading can be read on its own (read_part) and the
#    whole put together from parts read now and parts kept from before
#    (compose), so the window shows each part as soon as it is read
#    (BUILD_LOG 1644c).
#  User intention (Andrew):
#    The data gatherer stands alone so scripts and tests can inspect system state
#    cleanly on headless hosts.
#    2026-11-09 16:19: "look for more things to make the warp run leaner"
#    (BUILD_LOG 1480). Measured that day on 7 million facts: the three whole-
#    table counts took 220 s of each window reading (128 s, 75 s, 16 s) and the
#    lens boards 8 s, and the window read again every few minutes.
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from warp2.record.stop import Halt
from warp2.util import now_iso
from warp2.record.swallowed import noted

# Short TTL cache for heavy whole-database aggregation scans so snapshot gathers run in ~1s
_AGGREGATE_CACHE: dict[str, dict[str, Any]] = {}

# Intention (BUILD_LOG 1480): one pace per costly reading per state, kept for the life of the process.
_PACES: dict = {}


class CostPace:
    """When a costly reading is next worth taking: its own measured cost decides (SavePace), not a set time."""

    def __init__(self, state: str, name: str) -> None:
        """Intention: the shared pace for this reading of this state."""
        from projects.behemoth_eye.eye.save_pace import SavePace
        self.pace = _PACES.setdefault((state, name), SavePace())

    def due(self, kept: bool) -> bool:
        """Intention: read again when nothing is kept yet, or the pace says it is time."""
        return not kept or self.pace.due()

    def read(self, how):
        """Intention: the reading taken and its cost learned."""
        began = self.pace.began()
        try:
            return how()
        finally:
            self.pace.ended(began)


# Intention (BUILD_LOG 1644c): THE READING'S PARTS, each with its reader - so the window can read each part as often as
# its own cost allows and show it as soon as it is read, instead of waiting on the slowest part every time. Measured on
# the live state 2026-11-14 14:22: the ledger 17 s, the lens boards 25 s, the knowledge graph over 4 minutes in a new
# process (its whole-table counts), the rest under a second each. The order is the one a first reading takes, the
# parts measured cheap first; after that each part's own measured cost orders it (warp2/app/feed.py).
PARTS = {
    "models": "_read_models",
    "model_analysis": "_read_model_analysis",
    "projects": "_read_projects",
    "recent": "_read_recent_activity",
    "gate": "_read_gate",
    "open_items": "_read_open_items",
    "progress": "_read_progress",
    "problem_web": "_read_problem_web",
    "ledger": "_read_ledger",
    "lens_profiles": "_read_lens_profiles",
    "kg": "_read_kg",
}


# Intention (BUILD_LOG 1656c): one store per state folder for this process, kept open between rounds. Every reading
# asks the small KG by a lowercase beginning (`concept:`), which is a range of the book's names in text order - the
# case-sensitive prefix reads (2026-11-01) the old view needed are how the KG reads anyway.
_STORES: dict = {}


def shared_store(state):
    """Intention (BUILD_LOG 2550; Andrew, 2026-12-02 22:19: "why is the gui still freezing up"): THE ONE STORE THIS
    PROCESS READS, for a reader outside the snapshot - opened once for the state folder and kept (`_STORES`), or None
    where there is no store yet. The window's task card opened a whole store of its own on every read and closed
    it again (warp2/work/warp_tasks.py with no store given): measured 2026-12-02, opening the store is 20 s of
    Python work in a quiet process, done on a thread of the window while the window tries to draw."""
    from warp2.store.store import Store, store_home
    home = store_home(state)
    if not home.is_dir():
        return None
    if str(home) not in _STORES:
        _STORES[str(home)] = Store(home)
    return _STORES[str(home)]


class ObserverSnapshot:
    """Read-only gather of current WARP3 state."""

    def __init__(self, root: Path | str, state: Path | str) -> None:
        """Intention: hold the root and state paths and the stop flag that every reading of the snapshot uses."""
        self.root = Path(root).resolve()
        self.state = Path(state).resolve()
        self.stop = Halt(self.state)
        # Intention: set here as well as in `gather`, so a reader called on its
        # own can never meet an attribute that only exists once a full gather
        # has started.
        self.could_not_read: list[str] = []

    def gather(self) -> dict[str, Any]:
        """Gather full system snapshot.

        Intention: ONE STORE PER GATHER. The ledger and the open items are two
        questions about the same store, and each opened its own — so every
        refresh paid the open twice. Opening is no longer expensive (the
        projection stopped rebuilding itself on 2026-09-04) but twice is still
        twice, and this runs on a timer.
        """
        self.begin()
        try:
            return self.compose({name: self.read_part(name) for name in PARTS})
        finally:
            self.end()

    def begin(self) -> None:
        """Intention: a round of reading begun - no store open yet, nothing yet unread.

        Intention: DEFECT 39 — WHAT THIS COULD NOT READ, SAID OUT LOUD. Two
        readers fall back to a file when the store will not answer, and both
        did it behind `except Exception: pass` — so a cockpit whose store was
        unreadable showed numbers off an old file and looked exactly like a
        cockpit that was working. This tree already has the rule from the
        graph-wipe incident: never trust a reading without knowing where it
        came from.
        """
        self._store = None
        self.could_not_read = []

    def end(self) -> None:
        """Intention: the round's one store closed, if a part opened it."""
        # Intention (BUILD_LOG 1656c): the store stays open between rounds (_STORES) - the KG it reads is the record
        # held small plus the lane read as written, so a reader kept open holds no database and only reads what
        # was written since; opening it every round would read the lane's open part again each time.
        self._store = None

    def read_part(self, name: str):
        """Intention (BUILD_LOG 1644c): one part of the reading, by its name (PARTS) - so a part can be read on its own,
        as often as its own cost allows, and shown as soon as it is read."""
        return getattr(self, PARTS[name])()

    def compose(self, parts: dict) -> dict[str, Any]:
        """Intention: read every part of WARP3's state once and put it in the one dict the cockpit paints from - from
        parts read now, or (BUILD_LOG 1644c) some of them kept from before; what costs nothing (the stop, the workers,
        the lanes' beats) is read here, every time."""
        halted = self.stop.raised()
        halted_why = str(self.stop.record().get("reason", "")) if halted else ""
        ledger = dict(parts.get("ledger") or {})
        from warp2.record.processes import Processes
        workers = [p for p in Processes().snapshot() if p.get("role") in ("run", "web")]
        lanes_dir = self.state / "lanes"
        def fresh(name):
            """Intention: true when a lane's beat file was touched in the last 120 seconds, so that lane counts as alive."""
            path = lanes_dir / name
            try:
                return path.is_file() and time.time() - path.stat().st_mtime <= 120
            except OSError:
                return False
        card_alive, web_alive = fresh("card.beat"), fresh("web.beat")
        worker_running = any(p.get("state") == "running" and p.get("role") == "run" for p in workers) or card_alive

        total = ledger.get("done", 0) + ledger.get("open", 0) + ledger.get("sunk", 0)
        share_done = (ledger.get("done", 0) / total) if total > 0 else 0.0

        return {
            "at": now_iso(),
            # Intention: an empty list means every number here came from the
            # store. Anything in it names a reading that fell back to a file
            # and may be old.
            "could_not_read": list(self.could_not_read),
            "root": str(self.root),
            "state": str(self.state),
            "halted": halted,
            "halted_why": halted_why,
            "ledger": {
                **ledger,
                "total": total,
                "share_done": round(share_done, 3),
            },
            "worker_running": worker_running,
            "workload": {"runner_alive": card_alive, "web_alive": web_alive,
                         "degraded": bool(card_alive and not web_alive),
                         "state": "healthy" if card_alive and web_alive else
                                  "degraded" if card_alive else "stopped"},
            "workers": workers,
            "gate": parts.get("gate") or {},
            "models": parts.get("models") or [],
            "lens_profiles": parts.get("lens_profiles") or [],
            "model_analysis": parts.get("model_analysis") or [],
            "problem_web": parts.get("problem_web") or {},
            "projects": parts.get("projects") or [],
            "recent": parts.get("recent") or [],
            "open_items": parts.get("open_items") or [],
            "kg": parts.get("kg") or {},
            # Intention (2026-10-16): is it improving, and is it healthy —
            # read from the files the warp writes (warp2/progress/).
            "progress": parts.get("progress") or {},
        }

    def _read_progress(self) -> dict[str, Any]:
        """Intention: the progress and health readings (warp2/progress/gather.py); {} with its error named when they cannot be read."""
        try:
            from warp2.progress.gather import Progress
            return Progress(self.root, self.state).gather()
        except Exception as exc:
            self.could_not_read.append(f"progress: {type(exc).__name__}: {exc}"[:200])
            return {}

    # Intention: the store this gather is reading, opened at most once. Held
    # for the length of one gather only — a cockpit that kept a store open
    # would be a second long-lived reader of a database the loop is writing.
    def _shared_store(self):
        from warp2.store.store import Store, store_home
        if getattr(self, "_store", None) is None:
            home = str(store_home(self.state))
            if home not in _STORES:
                _STORES[home] = Store(store_home(self.state))
            self._store = _STORES[home]
        return self._store

    def _read_ledger(self) -> dict[str, int]:
        """Read work ledger stats from store or file."""
        try:
            from warp2.store.store import store_home
            from warp2.work.queue import WorkQueue
            store_dir = store_home(self.state)
            if store_dir.is_dir():
                store = self._shared_store()
                queue = WorkQueue(store)
                led = queue.ledger()
                return {
                    "done": led.get("done", 0),
                    "open": led.get("open", 0),
                    "sunk": led.get("sunk", 0),
                }
        except Exception as exc:
            self.could_not_read.append(f"the ledger, from the store: {exc!r}")

        queue_file = self.state / "work" / "queue.jsonl"
        done, open_cnt, sunk = 0, 0, 0
        if queue_file.is_file():
            try:
                for line in queue_file.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    state = item.get("state", "open")
                    if state == "done":
                        done += 1
                    elif state == "sunk":
                        sunk += 1
                    else:
                        open_cnt += 1
            except (OSError, ValueError):
                pass
        return {"done": done, "open": open_cnt, "sunk": sunk}

    def _read_models(self) -> list[dict[str, Any]]:
        """Read roster of models on machine."""
        roster_file = self.root / "models.json"
        if not roster_file.is_file():
            return []
        try:
            data = json.loads(roster_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                return data.get("models", [])
        except (OSError, ValueError):
            pass
        return []

    def _read_lens_profiles(self) -> list[dict[str, Any]]:
        """What the context boards have learned, per model and kind of work.

        Intention: the lens web was folded into the tag network on 2026-09-18.
        This used to show the lens's fixed dials, which never moved. It now
        shows the real thing: how much each reading ("near", "wide") is worth
        on each model's board for each kind, and how many uses stand behind
        it. It only reads — a snapshot must never write to the store.
        """
        try:
            cache_key = str(self.state)
            now_ts = time.time()
            cached = _AGGREGATE_CACHE.setdefault(cache_key, {})
            pace = CostPace(cache_key, "lens_profiles")
            if not pace.due("lens_profiles" in cached):
                return list(cached["lens_profiles"])
            began = pace.pace.began()
            store = self._shared_store()
            from warp2.store.context_reading import ContextReading
            from warp2.store.tagnet import TagNet
            net = TagNet(store)
            boards = ContextReading(net, ("near", "wide"))
            out = []
            for m in self._read_models():
                m_name = m.get("name") if isinstance(m, dict) else str(m)
                kinds = (m.get("kinds") if isinstance(m, dict) else None) or ("build", "test")
                for kind in kinds:
                    chain = boards.boards(str(kind), str(m_name))
                    weights = {r: net.weight(r, chain[0], chain[1:]) for r in ("near", "wide")}
                    out.append({"model": m_name, "task_kind": str(kind), "readings": weights,
                                "favoured": max(weights, key=lambda r: (weights[r], r)),
                                "trials": sum(net.trials(r, chain[0]) for r in ("near", "wide"))})
            cached["lens_profiles"] = out
            cached["lens_profiles_at"] = now_ts
            pace.pace.ended(began)
            return out
        except Exception:
            return []

    def _read_model_analysis(self) -> list[dict[str, Any]]:
        """Read model competence fingerprints and signature flaws.

        Intention: provides empirical model competence cards to the UI.
        """
        try:
            store = self._shared_store()
            from warp2.models.analysis import ModelAnalyzer
            analyzer = ModelAnalyzer(store=store)
            out = []
            for m in self._read_models():
                m_name = m.get("name") if isinstance(m, dict) else str(m)
                fp = analyzer.fingerprint(m_name)
                if fp.total_trials > 0:
                    out.append(fp.as_dict())
                else:
                    # Intention: NO TRIALS IS NOT A ZERO SCORE
                    # (2026-09-20). Rates read as not measured, so the card
                    # cannot be mistaken for a model measured at 0%.
                    out.append({
                        "model": m_name,
                        "total_trials": 0,
                        "success_rate": None,
                        "syntax_rate": None,
                        "gate_pass_rate": None,
                        "signature_flaws": [],
                    })
            return out
        except Exception:
            return []

    def _read_problem_web(self) -> dict[str, Any]:
        """Read problem web taxonomy, recurring hotspots, and category health."""
        try:
            from warp2.store.problem_web import ProblemWeb
            store = self._shared_store()
            pweb = ProblemWeb(store=store, state_dir=self.state)
            hotspots = pweb.get_hotspots(limit=15)
            tree = pweb.get_tree()
            return {
                "total_incidents": tree.get("total_incidents", 0),
                "hotspots": hotspots,
                "pillars": tree.get("pillars", []),
                "root": tree.get("root"),
            }
        except Exception as exc:
            self.could_not_read.append(f"problem web: {exc!r}")
            return {
                "total_incidents": 0,
                "hotspots": [],
                "pillars": [],
                "root": None,
            }

    def _python_files_in(self, folder: Path) -> int:
        """How many Python files a project holds — counted again only now and then.

        Intention: walking every project's whole tree cost 3 s of every
        two-second cockpit reading (measured 2026-09-18). The count changes
        slowly, so it is recounted when it has been left as long as thirty
        walks of it would take — a slow walk is repeated less often, a fast
        one more often, with no fixed clock.
        """
        held = getattr(self, "_file_counts", None)
        if held is None:
            held = self._file_counts = {}
        now = time.monotonic()
        count, took, when = held.get(str(folder), (0, 0.0, None))
        if when is not None and now - when < 30.0 * took:
            return count
        began = time.monotonic()
        count = sum(1 for _ in folder.glob("**/*.py"))
        held[str(folder)] = (count, time.monotonic() - began, time.monotonic())
        return count

    def _read_projects(self) -> list[dict[str, Any]]:
        """Read active projects."""
        proj_dir = self.root / "projects"
        if not proj_dir.is_dir():
            return []
        results = []
        for d in sorted(proj_dir.iterdir()):
            if d.is_dir():
                n_files = self._python_files_in(d)
                results.append({
                    "name": d.name,
                    "path": str(d),
                    "python_files": n_files,
                })
        return results

    def _read_recent_activity(self, limit: int = 25) -> list[dict[str, Any]]:
        """Read the tail of recent actions from journals or action logs."""
        recent = []
        # 1. Primary: active execution journal (continuous.jsonl or run.jsonl, picked by mtime)
        journals_dir = self.state / "journals"
        candidates = []
        if journals_dir.is_dir():
            for name in ("continuous.jsonl", "web.jsonl", "run.jsonl"):
                p = journals_dir / name
                if p.is_file():
                    try:
                        candidates.append((p.stat().st_mtime, p))
                    except OSError:
                        pass
            candidates.sort(reverse=True)

        for _, journal_file in candidates:
            try:
                # Intention: THE END OF THE FILE, NOT ALL OF IT. This read the
                # whole execution lane — 20 MB and twenty-one thousand lines on
                # Andrew's machine on 2026-09-12 — every two seconds, to show
                # twenty-five rows. See `last_lines` in warp2/record/journal.py.
                from warp2.record.journal import last_lines
                lines = last_lines(journal_file, limit)
                for line in reversed(lines):
                    try:
                        rec = json.loads(line)
                        if not isinstance(rec, dict):
                            continue
                        recent.append({
                            "timestamp": rec.get("ts", rec.get("at", "")),
                            "verb": rec.get("verb", ""),
                            "target": rec.get("target", ""),
                            "outcome": rec.get("outcome", ""),
                            "score": rec.get("score"),
                            "seconds": rec.get("seconds"),
                        })
                        if len(recent) >= limit:
                            return recent
                    except ValueError:
                        continue
                if recent:
                    return recent
            except (OSError, ValueError):
                pass

        # 2. Fallback: records/actions/*.jsonl
        actions_dir = self.state / "records" / "actions"
        if actions_dir.is_dir():
            try:
                for log_file in sorted(actions_dir.glob("*.jsonl"), reverse=True)[:3]:
                    for line in reversed(log_file.read_text(encoding="utf-8").splitlines()):
                        if not line.strip():
                            continue
                        try:
                            rec = json.loads(line)
                            recent.append({
                                "timestamp": rec.get("at", ""),
                                "verb": rec.get("verb", ""),
                                "target": rec.get("target", ""),
                                "outcome": rec.get("outcome", ""),
                                "score": rec.get("score"),
                                "seconds": rec.get("seconds"),
                            })
                            if len(recent) >= limit:
                                return recent
                        except ValueError:
                            continue
            except (OSError, ValueError):
                pass
        return recent

    def _read_gate(self) -> dict[str, Any]:
        """Read gate standing."""
        from warp2.gate.guard import Gate
        health = Gate(self._shared_store()).health()
        defects = health.get("unpassable", []) + health.get("unactionable", [])
        # Intention: the gate has no single score, so none is offered. It
        # used to return `"score": None` for a tile that could never fill
        # (2026-09-20). What it does have is its standing and its clauses.
        return {"status": "REVIEW" if defects else "CHECKED",
                "safeguards_monitored": len(health.get("clauses", [])),
                "health": health}

    def _read_open_items(self, limit: int = 15) -> list[dict[str, Any]]:
        """Read open work units from store or queue file."""
        try:
            from warp2.store.store import store_home
            from warp2.work.queue import WorkQueue
            store_dir = store_home(self.state)
            if store_dir.is_dir():
                store = self._shared_store()
                queue = WorkQueue(store)
                items = queue.open_items()
                return [
                    {
                        "item": it.get("item", ""),
                        "kind": it.get("kind", ""),
                        "target": it.get("target", ""),
                        "rank": it.get("rank", 0.0),
                    }
                    for it in items[:limit]
                ]
        except Exception as exc:
            self.could_not_read.append(f"the open items, from the store: {exc!r}")

        queue_file = self.state / "work" / "queue.jsonl"
        items = []
        if queue_file.is_file():
            try:
                for line in queue_file.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if item.get("state") not in ("done", "sunk"):
                        items.append({
                            "item": item.get("item", ""),
                            "kind": item.get("kind", ""),
                            "target": item.get("target", ""),
                            "rank": item.get("rank", 0.0),
                        })
                        if len(items) >= limit:
                            break
            except (OSError, ValueError):
                pass
        return items

    def _read_kg(self) -> dict[str, Any]:
        """Read multi-domain Knowledge Graph topology, lineage, concepts, recipes, and overgraph."""
        empty_kg = {
            "total_facts": 0,
            "total_historical": 0,
            "relations": {},
            "concepts": [],
            "alternatives": [],
            "areas": [],
            "findings": [],
            "recipes": [],
            "points": [],
            "skills": [],
            "proofs": [],
            "problems": [],
            "games": [],
            "logic_tags": [],
            "webs": [],
            "evals": [],
            "training_blocks": [],
            "training_modalities": {},
            "nodes": [],
            "edges": [],
            "web_growth": {},
            "growth_rate": None,
            "velocity_today": 0,
        }
        try:
            from warp2.store.store import store_home
            store_dir = store_home(self.state)
            if not store_dir.is_dir():
                return empty_kg
            store = self._shared_store()
            if store is None:
                return empty_kg

            # 1. Relation counts & Total facts (live and historical, cached 25s)
            cache_key = str(self.state)
            now_ts = time.time()
            cached = _AGGREGATE_CACHE.setdefault(cache_key, {})
            if not CostPace(cache_key, "rel_counts").due("rel_counts" in cached):
                rel_counts = dict(cached["rel_counts"])
                total_facts = int(cached["total_facts"])
                total_historical = int(cached["total_historical"])
            else:
                rel_rows, hist_row = CostPace(cache_key, "rel_counts").read(lambda: (
                    [{"relation": relation, "count": count} for relation, count in store.relation_counts().items()],
                    [{"total_hist": store.facts_held()}]))   # Intention (BUILD_LOG 1655c): counted on the
                # held numbers - through the view every name of every fact would be looked up only to be counted
                # (measured 2026-11-15 on the live store: 98 s that way)
                rel_counts = {str(r.get("relation") or ""): int(r.get("count", 0) or r.get("count(*)", 0))
                              for r in rel_rows}
                total_facts = sum(rel_counts.values())
                total_historical = int(hist_row[0].get("total_hist", 0)) if hist_row else total_facts
                cached["rel_counts"] = rel_counts
                cached["total_facts"] = total_facts
                cached["total_historical"] = total_historical
                cached["rel_counts_at"] = now_ts

            nodes: list[dict[str, Any]] = []
            edges: list[dict[str, Any]] = []
            seen_node_ids: set[str] = set()

            # 2. Concepts & Definitions
            concept_rows = store.facts(subject_begins="concept:", newest_first=True, limit=2500)   # fault: ok how many the cockpit shows - the bound its old reading had
            concepts_map: dict[str, dict[str, Any]] = {}
            for r in concept_rows:
                subj = str(r.get("subject") or "")
                if not subj.startswith("concept:"):
                    continue
                if subj not in concepts_map:
                    concepts_map[subj] = {
                        "id": subj,
                        "name": subj.replace("concept:", "").replace("_", " ").title(),
                        "definition": "",
                        "alternative_to": "",
                        "source_url": "",
                        # Intention: NO SEEDED SURENESS (2026-09-20). This
                        # was 700, so a concept with nothing recorded was
                        # shown as 70% sure. None reads as "—".
                        "confidence": None,
                        "confirmed_at": str(r.get("valid_from") or ""),
                    }
                attr = str(r.get("attr") or "")
                val = str(r.get("value") or "")
                if attr == "name" and val:
                    concepts_map[subj]["name"] = val
                elif attr == "definition" and val:
                    concepts_map[subj]["definition"] = val
                elif attr == "alternative_to" and val:
                    concepts_map[subj]["alternative_to"] = val
                elif attr == "source_url" and val:
                    concepts_map[subj]["source_url"] = val
                elif attr == "confirmed_at" and val:
                    concepts_map[subj]["confirmed_at"] = val
                conf = r.get("confidence")
                if conf:
                    concepts_map[subj]["confidence"] = int(conf)

            # Alternate paths registered on targets and concepts
            alt_rows = store.facts(attr="alternate_path", limit=100)   # fault: ok how many the cockpit shows - the bound its old reading had
            alternatives = [
                {"target": str(r.get("subject") or ""), "paths": str(r.get("value") or "")}
                for r in alt_rows
            ]
            for c in concepts_map.values():
                if c.get("alternative_to"):
                    alternatives.append({"target": c["alternative_to"], "paths": c["id"]})

            for c in concepts_map.values():
                cid = c["id"]
                is_alt = bool(c.get("alternative_to"))
                nodes.append({
                    "id": cid,
                    "label": c.get("name") or cid,
                    "domain": "concept",
                    "kind": "alternative" if is_alt else "concept",
                    "definition": c.get("definition") or "(no definition recorded)",
                    "details": {
                        "alternative_to": c.get("alternative_to", ""),
                        "source_url": c.get("source_url", ""),
                        "confidence": c.get("confidence", 700),
                        "confirmed_at": c.get("confirmed_at", ""),
                    },
                })
                seen_node_ids.add(cid)
                if is_alt:
                    alt_target = c["alternative_to"]
                    edges.append({"from": cid, "to": alt_target, "relation": "alternative_to"})
                    seen_node_ids.add(alt_target)

            # 3. System Architecture: Project Areas
            area_rows = store.facts(subject_or_object_begins="area:", limit=300)   # fault: ok how many the cockpit shows - the bound its old reading had
            areas_map: dict[str, dict[str, Any]] = {}
            for r in area_rows:
                s = str(r.get("subject") or "")
                o = str(r.get("object") or "")
                rel = str(r.get("relation") or "")
                for item in (s, o):
                    if item.startswith("area:") and item not in areas_map:
                        raw = item.replace("area:", "")
                        proj = raw.split("/")[0] if "/" in raw else "system"
                        name = raw.split("/")[1] if "/" in raw else raw
                        areas_map[item] = {
                            "id": item,
                            "name": name.replace("_", " "),
                            "project": proj,
                            "dependencies": [],
                            "supports": [],
                        }
                if s.startswith("area:") and rel == "depends_on" and o:
                    areas_map[s]["dependencies"].append(o)
                if s.startswith("area:") and rel == "supports" and o:
                    areas_map[s]["supports"].append(o)

            for a in areas_map.values():
                aid = a["id"]
                if aid not in seen_node_ids:
                    nodes.append({
                        "id": aid,
                        "label": a["name"],
                        "domain": "architecture",
                        "kind": "area",
                        "definition": f"Project Area in [{a['project']}]: {a['name']}",
                        "details": {
                            "project": a["project"],
                            "dependencies": a["dependencies"],
                            "supports": a["supports"],
                        },
                    })
                    seen_node_ids.add(aid)

            # 4. Research Findings
            finding_rows = store.facts(subject_begins="finding:", limit=300)   # fault: ok how many the cockpit shows - the bound its old reading had
            findings_map: dict[str, dict[str, Any]] = {}
            for r in finding_rows:
                s = str(r.get("subject") or "")
                if s not in findings_map:
                    findings_map[s] = {
                        "id": s,
                        "question": "",
                        "finding": "",
                        "source_url": "",
                        "confidence": None,
                        "found_at": str(r.get("valid_from") or ""),
                    }
                attr = str(r.get("attr") or "")
                val = str(r.get("value") or "")
                if attr == "question":
                    findings_map[s]["question"] = val
                elif attr == "source_url":
                    findings_map[s]["source_url"] = val
                elif attr in ("value", "summary", "text", "body"):
                    findings_map[s]["finding"] = val
                conf = r.get("confidence")
                if conf:
                    findings_map[s]["confidence"] = int(conf)

            for f in findings_map.values():
                fid = f["id"]
                q = f["question"] or fid
                label = q.replace("what is the best known practice for ", "")
                label = label.replace("what is the usual way to do the test of ", "test: ")
                label = label.replace("what are the leading alternative approaches and methods for ", "alt: ")
                if fid not in seen_node_ids:
                    nodes.append({
                        "id": fid,
                        "label": label[:30],
                        "domain": "research",
                        "kind": "finding",
                        "definition": f["question"] or f"Research Finding {fid}",
                        "details": {
                            "question": f["question"],
                            "finding": f["finding"],
                            "source_url": f["source_url"],
                            "confidence": f["confidence"],
                            "found_at": f["found_at"],
                        },
                    })
                    seen_node_ids.add(fid)

            # 5. Cookbook Recipes
            recipe_rows = store.facts(subject_begins="recipe:", limit=300)   # fault: ok how many the cockpit shows - the bound its old reading had
            recipes_map: dict[str, dict[str, Any]] = {}
            for r in recipe_rows:
                s = str(r.get("subject") or "")
                if s not in recipes_map:
                    recipes_map[s] = {
                        "id": s,
                        "name": s.replace("recipe:", "")[:12],
                        "from_file": "",
                        "proved_by": "",
                        # Intention: NOT RECORDED IS NOT ZERO (2026-09-20).
                        # A recipe whose facts carry no counter read "used
                        # 0", which says it was never used.
                        "bytes": "",
                        "used": "",
                        "served": "",
                        "offered": "",
                        "promoted_at": "",
                    }
                attr = str(r.get("attr") or "")
                val = str(r.get("value") or "")
                if attr == "from":
                    recipes_map[s]["from_file"] = val
                    recipes_map[s]["name"] = val.rsplit("/", 1)[-1]
                elif attr == "proved_by":
                    recipes_map[s]["proved_by"] = val
                elif attr == "bytes":
                    recipes_map[s]["bytes"] = val
                elif attr == "used":
                    recipes_map[s]["used"] = val
                elif attr == "served":
                    recipes_map[s]["served"] = val
                elif attr == "offered":
                    recipes_map[s]["offered"] = val
                elif attr == "promoted_at":
                    recipes_map[s]["promoted_at"] = val
                elif attr == "composite":
                    recipes_map[s]["composite"] = (val == "true")
                elif attr == "composes":
                    recipes_map[s]["composes"] = val

            for rc in recipes_map.values():
                rid = rc["id"]
                if rid not in seen_node_ids:
                    is_comp = rc.get("composite", False)
                    label = f"⚙️ Comp: {rc['name'][:16]}" if is_comp else f"Recipe: {rc['name'][:20]}"
                    kind = "composite_recipe" if is_comp else "recipe"
                    definition = (f"Composite code recipe composing {rc.get('composes', '')}"
                                  if is_comp else
                                  f"Proven code recipe from {rc['from_file']} (proved by {rc['proved_by']})")
                    nodes.append({
                        "id": rid,
                        "label": label,
                        "domain": "cookbook",
                        "kind": kind,
                        "definition": definition,
                        "details": rc,
                    })
                    seen_node_ids.add(rid)

            # 6. Overgraph: Distilled Semantic Points & Phrases
            points_rows = [{"subject": subject, "count": count}
                           for subject, count in store.subject_counts(("point:",), 25)]   # fault: ok the cockpit shows 25 - the old reading's bound
            points_list = [
                {
                    "id": str(r.get("subject") or ""),
                    "name": str(r.get("subject") or "").replace("point:", ""),
                    "occurrences": int(r.get("count", 0)),
                    "kind": "point",
                }
                for r in points_rows
            ]

            phrase_rows = [{"subject": subject, "count": count}
                           for subject, count in store.subject_counts(("phrase:",), 25)]   # fault: ok the cockpit shows 25 - the old reading's bound
            for r in phrase_rows:
                points_list.append({
                    "id": str(r.get("subject") or ""),
                    "name": str(r.get("subject") or "").replace("phrase:", ""),
                    "occurrences": int(r.get("count", 0)),
                    "kind": "phrase",
                })

            for p in points_list:
                pid = p["id"]
                if pid not in seen_node_ids:
                    nodes.append({
                        "id": pid,
                        "label": p["name"][:22],
                        "domain": "overgraph",
                        "kind": p["kind"],
                        "definition": f"Overgraph semantic {p['kind']} (covers {p['occurrences']} facts)",
                        "details": p,
                    })
                    seen_node_ids.add(pid)

            # 6.5 Skills & Model Mastery Curriculum
            skill_rows = store.facts(subject_begins="skill:", limit=250)   # fault: ok how many the cockpit shows - the bound its old reading had
            skills_map: dict[str, dict[str, Any]] = {}
            for r in skill_rows:
                s = str(r.get("subject") or "")
                if s not in skills_map:
                    skills_map[s] = {
                        "id": s,
                        "name": s.replace("skill:", ""),
                        "intention": "",
                        "decided_by": "",
                        "entrypoint": "",
                        "tested": "",
                        "passes": "",
                        # Intention: where a skill came from is only said
                        # when it is recorded (2026-09-20).
                        "source": "",
                    }
                attr = str(r.get("attr") or "")
                val = str(r.get("value") or "")
                if attr == "intention":
                    skills_map[s]["intention"] = val
                elif attr == "decided_by":
                    skills_map[s]["decided_by"] = val
                elif attr == "entrypoint":
                    skills_map[s]["entrypoint"] = val
                elif attr == "tested":
                    skills_map[s]["tested"] = val
                elif attr == "passes":
                    skills_map[s]["passes"] = val
                elif attr == "dynamic":
                    skills_map[s]["source"] = "discovered"
                elif attr == "composite":
                    skills_map[s]["composite"] = (val == "true")
                elif attr == "composed_of":
                    skills_map[s]["composed_of"] = val

            for sk in skills_map.values():
                sid = sk["id"]
                if sid not in seen_node_ids:
                    is_comp = sk.get("composite", False)
                    label = f"🧩 Comp: {sk['name'][:16]}" if is_comp else f"Skill: {sk['name'][:18]}"
                    kind = "composite_skill" if is_comp else "skill"
                    definition = (f"Composite skill composed of {sk.get('composed_of', '')}"
                                  if is_comp else
                                  (sk["intention"] or f"Curriculum skill {sk['name']}"))
                    nodes.append({
                        "id": sid,
                        "label": label,
                        "domain": "skills",
                        "kind": kind,
                        "definition": definition,
                        "details": sk,
                    })
                    seen_node_ids.add(sid)

            # Model Proof Standings
            proof_rows = store.facts(subject_begins="proof:", limit=250)   # fault: ok how many the cockpit shows - the bound its old reading had
            proofs_map: dict[str, dict[str, Any]] = {}
            for r in proof_rows:
                s = str(r.get("subject") or "")
                if s not in proofs_map:
                    raw = s.replace("proof:", "")
                    learner, _, sk_name = raw.partition("/")
                    proofs_map[s] = {
                        "id": s,
                        "learner": learner,
                        "skill": sk_name,
                        # Intention: a standing nobody recorded is not a
                        # failed standing (2026-09-20).
                        "score": "",
                        "level": "",
                        "attempts": "",
                        "passes": "",
                        "in_a_row": "",
                        "last_tested": "",
                    }
                attr = str(r.get("attr") or "")
                val = str(r.get("value") or "")
                if attr in ("score", "level", "attempts", "passes", "last_tested", "learner", "skill"):
                    proofs_map[s][attr] = val
                elif attr == "passes_in_a_row":
                    proofs_map[s]["in_a_row"] = val

            for pr in proofs_map.values():
                pid = pr["id"]
                if pid not in seen_node_ids:
                    nodes.append({
                        "id": pid,
                        "label": f"{pr['learner']}:{pr['skill'][:12]}",
                        "domain": "skills",
                        "kind": "proof",
                        # Intention: what is recorded, and nothing else
                        # (2026-09-20: an absent standing read as "unproven
                        # (score 0.0)", which is a measurement nobody made).
                        "definition": (f"Mastery standing: {pr['learner']} is {pr['level']} at "
                                       f"{pr['skill']} (score {pr['score']})" if pr["level"]
                                       else f"{pr['learner']} at {pr['skill']}: no standing recorded"),
                        "details": pr,
                    })
                    seen_node_ids.add(pid)
                target_sk = f"skill:{pr['skill']}"
                edges.append({
                    "from": pid,
                    "to": target_sk,
                    "relation": "practices",
                    # Intention: a proof's score is its score. It used to be
                    # multiplied by 1000 and shown as sureness, and a
                    # missing score became sureness 0 (2026-09-20).
                    "confidence": None,
                    "score": pr.get("score") or "",
                })

            # 7. Cross-Cutting Directed Edges
            edge_rows = store.facts(
                relations=("supports", "derives", "depends_on", "defines", "contains", "composes", "composed_of"),
                subject_or_object_begins=("concept:", "area:", "recipe:", "finding:", "skill:", "project:"),
                newest_first=True, limit=1500)   # fault: ok how many the cockpit shows - the bound its old reading had
            for r in edge_rows:
                s = str(r.get("subject") or "")
                rel = str(r.get("relation") or "")
                o = str(r.get("object") or "")
                if s and o:
                    edges.append({
                        "from": s,
                        "to": o,
                        "relation": rel,
                        "confidence": r.get("confidence"),
                    })
                    if s not in seen_node_ids:
                        lbl = s.rsplit("/", 1)[-1].replace(".py", "") if "/" in s else s
                        nodes.append({
                            "id": s,
                            "label": lbl[:24],
                            "domain": "architecture" if "/" in s or "project" in s else "other",
                            "kind": "component" if "/" in s else ("project" if s.startswith("project:") else "entity"),
                            "definition": "(no definition recorded)",
                            "details": {},
                        })
                        seen_node_ids.add(s)
                    if o not in seen_node_ids:
                        lbl = o.rsplit("/", 1)[-1].replace(".py", "") if "/" in o else o
                        nodes.append({
                            "id": o,
                            "label": lbl[:24],
                            "domain": "architecture" if "/" in o or "project" in o else "other",
                            "kind": "component" if "/" in o else ("project" if o.startswith("project:") else "entity"),
                            "definition": "(no definition recorded)",
                            "details": {},
                        })
                        seen_node_ids.add(o)

            # 8. Common Problem Taxonomy & Defect Nodes
            problems_list: list[dict[str, Any]] = []
            try:
                from warp2.store.problem_taxonomy import TAXONOMY_NODES
                ledger_path = self.state / "knowledge" / "problem_web.json"
                hits_map: dict[str, int] = {}
                if ledger_path.is_file():
                    import json
                    raw_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
                    # Intention: the key the problem web WRITES — `counts`
                    # (warp2/store/problem_web.py `_save_ledger`). This read
                    # `incidents_by_category`, which nothing writes, so every
                    # problem showed 0 hits (found 2026-09-18).
                    hits_map = raw_ledger.get("counts", {})

                # Intention (2026-10-02: "make sure the gui does not show
                # things it does not do"): the taxonomy is the code's fixed
                # list of kinds of problem. In the graph, only the kinds that
                # have happened (and the kinds above them) are drawn; the full
                # list is still in problems_list for the Problems page.
                parent_of = {e.id: e.parent_id for e in TAXONOMY_NODES}
                happened = set()
                for kind_id, count in hits_map.items():
                    walk = kind_id if count else None
                    while walk and walk not in happened:
                        happened.add(walk)
                        walk = parent_of.get(walk)
                for entry in TAXONOMY_NODES:
                    hits = hits_map.get(entry.id, 0)
                    prob_dict = {
                        "id": entry.id,
                        "name": entry.name,
                        "tier": entry.tier,
                        "description": entry.description,
                        "parent_id": entry.parent_id or "",
                        "remediation": entry.remediation_batch,
                        "severity": entry.severity,
                        "hits": hits,
                    }
                    problems_list.append(prob_dict)
                    if entry.id not in happened:
                        continue

                    if entry.id not in seen_node_ids:
                        nodes.append({
                            "id": entry.id,
                            "label": entry.name[:24],
                            "domain": "problem",
                            "kind": "problem",
                            "definition": entry.description,
                            "details": prob_dict,
                        })
                        seen_node_ids.add(entry.id)

                    if entry.parent_id:
                        edges.append({
                            "from": entry.parent_id,
                            "to": entry.id,
                            "relation": "contains",
                            "confidence": None,
                        })
                    if entry.remediation_batch and f"recipe:{entry.remediation_batch}" in seen_node_ids:
                        edges.append({
                            "from": entry.id,
                            "to": f"recipe:{entry.remediation_batch}",
                            "relation": "remedies",
                            "confidence": None,
                        })
            except Exception as exc:
                noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)

            # 9. Reference Games & Verification Proving Ground
            games_list: list[dict[str, Any]] = []
            try:
                games_dir = self.state / "games"
                ref_dir = games_dir / "references"
                game_stats: dict[str, dict[str, Any]] = {}
                hist_file = games_dir / "history.jsonl"
                if hist_file.is_file():
                    import json
                    for line in hist_file.read_text(encoding="utf-8").splitlines():
                        if not line.strip():
                            continue
                        try:
                            row = json.loads(line)
                            gname = str(row.get("game", "")).strip().lower()
                            if gname not in game_stats:
                                game_stats[gname] = {"runs": 0, "wins": 0, "last_score": 0.0, "message": ""}
                            game_stats[gname]["runs"] += 1
                            if row.get("won"):
                                game_stats[gname]["wins"] += 1
                            game_stats[gname]["last_score"] = float(row.get("score") or 0.0)
                            game_stats[gname]["message"] = str(row.get("message") or "")
                        except Exception as exc:
                            noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)

                if ref_dir.is_dir():
                    import json
                    for f in sorted(ref_dir.glob("*_reference.json")):
                        try:
                            data = json.loads(f.read_text(encoding="utf-8"))
                            g_title = data.get("title") or f.stem.replace("_reference", "").replace("-", " ").title()
                            g_id = f"game:{f.stem.replace('_reference', '').lower()}"
                            st = game_stats.get(g_title.lower(), game_stats.get(f.stem.replace("_reference", "").lower(), {}))
                            runs = st.get("runs", 0)
                            wins = st.get("wins", 0)
                            win_rate = f"{int(wins / runs * 100)}%" if runs > 0 else "—"
                            g_dict = {
                                "id": g_id,
                                "name": g_title,
                                "runs": runs,
                                "wins": wins,
                                "win_rate": win_rate,
                                "last_score": st.get("last_score", 0.0),
                                "rules": data.get("rules", []),
                                "description": data.get("description", f"Reference Game Specification: {g_title}"),
                            }
                            games_list.append(g_dict)

                            if g_id not in seen_node_ids:
                                nodes.append({
                                    "id": g_id,
                                    "label": g_title[:20],
                                    "domain": "games",
                                    "kind": "game",
                                    "definition": g_dict["description"],
                                    "details": g_dict,
                                })
                                seen_node_ids.add(g_id)

                            edges.append({
                                "from": g_id,
                                "to": "area:game_builder",
                                "relation": "verifies",
                                "confidence": None,
                            })
                        except Exception as exc:
                            noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)
            except Exception as exc:
                noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)

            # 10. Logic Web & Directional Reasoning Tags
            logic_list: list[dict[str, Any]] = []
            try:
                from warp2.store.logic import LogicStore
                lstore = LogicStore(store)
                raw_tags = lstore.all_tags()
                for lt in raw_tags:
                    lt_dict = lt.as_dict()
                    lt_dict["type_name"] = lt.type_name
                    logic_list.append(lt_dict)
                    s = lt.source
                    t = lt.target
                    rel = lt.type_name
                    temp = lt.temp

                    edges.append({
                        "from": s,
                        "to": t,
                        "relation": rel,
                        # Intention: a logic edge's sureness is its own
                        # temperature, or nothing (2026-09-20: it was 850).
                        "confidence": int((temp + 1.0) * 500) if temp is not None else None,
                        "temp": temp,
                    })

                    for endpoint in (s, t):
                        if endpoint not in seen_node_ids:
                            lbl = endpoint.rsplit(":", 1)[-1].replace("_", " ").title()
                            dom = "logic" if endpoint.startswith("logic:") else ("concept" if endpoint.startswith("concept:") else "general")
                            nodes.append({
                                "id": endpoint,
                                "label": lbl[:20],
                                "domain": dom,
                                "kind": "logic" if endpoint.startswith("logic:") else "concept",
                                "definition": f"Logic node: {endpoint}",
                                "details": {"logic_tag": lt_dict},
                            })
                            seen_node_ids.add(endpoint)
            except Exception as exc:
                noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)

            # 11. Web Formations & Lens Systems
            webs_list: list[dict[str, Any]] = []
            try:
                from warp2.store.webs import WebFormer
                former = WebFormer(store=store)
                # Intention: through the public list, not the private dict,
                # so the web former owns its own shape (2026-09-18 sweep).
                for w_dict in former.list_webs():
                    w_name = str(w_dict.get("name") or "")
                    webs_list.append(w_dict)
                    w_id = f"web:{w_name}"
                    if w_id not in seen_node_ids:
                        nodes.append({
                            "id": w_id,
                            "label": f"Web: {w_name.title()}",
                            "domain": "webs",
                            "kind": "web",
                            "definition": w_dict.get("description", f"Knowledge web lens: {w_name}"),
                            "details": w_dict,
                        })
                        seen_node_ids.add(w_id)
            except Exception as exc:
                noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)

            # 12. Model Analysis & Evaluations
            evals_list: list[dict[str, Any]] = []
            try:
                analysis_path = self.state / "diagnostics" / "model_analysis.json"
                if analysis_path.is_file():
                    import json
                    a_data = json.loads(analysis_path.read_text(encoding="utf-8"))
                    for m_name, m_info in a_data.items():
                        m_id = f"model:{m_name}"
                        evals_list.append({"model": m_name, "info": m_info})
                        if m_id not in seen_node_ids:
                            nodes.append({
                                "id": m_id,
                                "label": m_name[:20],
                                "domain": "models",
                                "kind": "eval",
                                "definition": f"Model Analysis Evaluation for {m_name}",
                                "details": m_info if isinstance(m_info, dict) else {},
                            })
                            seen_node_ids.add(m_id)
            except Exception as exc:
                noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)

            # 13. Training Web & Contrastive Boundaries (cached 25s)
            if "t_blocks" in cached and (now_ts - cached.get("t_blocks_at", 0)) < 25:
                training_blocks_list = list(cached["t_blocks"])
                modality_counts = dict(cached["t_modalities"])
                for ndata in cached["t_nodes"]:
                    nid = ndata["id"]
                    if nid not in seen_node_ids:
                        nodes.append(ndata)
                        seen_node_ids.add(nid)
                for edge in cached["t_edges"]:
                    edges.append(edge)
            else:
                training_blocks_list = []
                modality_counts = {}
                t_nodes_cached = []
                t_edges_cached = []
                try:
                    from warp2.train.training_blocks import TrainingBlockIngestor
                    t_ingestor = TrainingBlockIngestor(self.state, store=None)
                    for b in t_ingestor.load_blocks(limit=150):
                        training_blocks_list.append(b.as_summary_dict() if hasattr(b, "as_summary_dict") else b.as_dict())
                        mod = b.modality or "(none recorded)"
                        modality_counts[mod] = modality_counts.get(mod, 0) + 1

                    for nid, ndata in t_ingestor.kg_nodes.items():
                        shown_node = _shown(ndata)
                        t_nodes_cached.append(shown_node)
                        if nid not in seen_node_ids:
                            nodes.append(shown_node)
                            seen_node_ids.add(nid)
                    for edge in t_ingestor.kg_edges:
                        t_edges_cached.append(edge)
                        edges.append(edge)
                except Exception as exc:
                    noted("warp2/ui/snapshot.py:ObserverSnapshot._read_kg", exc)
                cached["t_blocks"] = training_blocks_list
                cached["t_modalities"] = modality_counts
                cached["t_nodes"] = t_nodes_cached
                cached["t_edges"] = t_edges_cached
                cached["t_blocks_at"] = now_ts

            # 14. What each overarching web really holds (warp2/ui/web_counts.py, cached 25s)
            if not CostPace(cache_key, "web_growth").due("web_growth" in cached):
                web_growth = dict(cached["web_growth"])
                new_today = int(cached["new_today"])
            else:
                from warp2.ui import web_counts
                real_anchors: dict[str, list[str]] = {
                    "semantic": [c.get("name", "") for c in list(concepts_map.values())[:3]],
                    "structural": [a.get("name", "") for a in list(areas_map.values())[:3]],
                    "action": [rc.get("name", "") for rc in list(recipes_map.values())[:3]],
                    "logic": [lt.get("source", "").replace("concept:", "").replace("_", " ").title()
                              for lt in logic_list[:3]],
                    "problem": [p.get("name", "") for p in problems_list[:3]],
                    "training": [f"{b.get('modality', '')}:{b.get('id', '')[:8]}" for b in training_blocks_list[:3]],
                }
                web_growth = CostPace(cache_key, "web_growth").read(lambda: web_counts.read(store, real_anchors))
                for w_key, row in web_growth.items():
                    from warp2.ui.theme import WEB_DESCRIPTIONS, WEB_ICONS, WEB_TITLES
                    row["title"] = WEB_TITLES.get(w_key, w_key.title())
                    row["icon"] = WEB_ICONS.get(w_key, "\U0001f578\ufe0f")
                    row["description"] = WEB_DESCRIPTIONS.get(w_key, "")
                # Exactly equal to whole-table count, but reads directly from the already-computed web counts
                new_today = web_counts.velocity(store, web_growth)
                cached["web_growth"] = web_growth
                cached["new_today"] = new_today
                cached["web_growth_at"] = now_ts
            was = total_facts - new_today
            growth_rate = round(new_today * 100.0 / was, 1) if was > 0 else None

            return {
                "total_facts": total_facts,
                "total_historical": total_historical,
                "relations": rel_counts,
                "concepts": list(concepts_map.values()),
                "alternatives": alternatives,
                "areas": list(areas_map.values()),
                "findings": list(findings_map.values()),
                "recipes": list(recipes_map.values()),
                "points": points_list,
                "skills": list(skills_map.values()),
                "proofs": list(proofs_map.values()),
                "problems": problems_list,
                "games": games_list,
                "logic_tags": logic_list,
                "webs": webs_list,
                "evals": evals_list,
                "training_blocks": training_blocks_list,
                "training_modalities": modality_counts,
                "nodes": nodes,
                "edges": edges,
                "web_growth": web_growth,
                "growth_rate": growth_rate,
                "velocity_today": new_today,
            }
        except Exception as exc:
            self.could_not_read.append(f"the knowledge graph, from the store: {exc!r}")
            return empty_kg

    def get_entity_subgraph(self, subject: str, depth: int = 1) -> dict[str, Any]:
        """Fetch 1-hop or 2-hop neighborhood connections and temporal history for an entity."""
        empty_res = {
            "subject": subject,
            "inbound": [],
            "outbound": [],
            "history": [],
            "sub_nodes": [subject],
            "sub_edges": [],
        }
        try:
            store = self._shared_store()
            if store is None:
                return empty_res

            out_rows = store.related(subject, depth=depth, backward=False)
            in_rows = store.related(subject, depth=depth, backward=True)
            history_rows = store.history(subject)

            outbound = []
            for r in out_rows:
                outbound.append({
                    "relation": str(r["relation"] or ""),
                    "target": str(r["object"] or ""),
                    "confidence": r["confidence"],
                })

            inbound = []
            for r in in_rows:
                inbound.append({
                    "source": str(r["subject"] or ""),
                    "relation": str(r["relation"] or ""),
                    "confidence": r["confidence"],
                })

            history = []
            for h in history_rows[-25:]:
                history.append({
                    "id": h["id"],
                    "relation": str(h["relation"] or ""),
                    "object": str(h["object"] or ""),
                    "attr": str(h["attr"] or ""),
                    "value": str(h["value"] or "")[:70],
                    "valid_from": str(h["valid_from"] or ""),
                    "valid_to": str(h["valid_to"] or ""),
                    "recorded_at": str(h["recorded_at"] or ""),
                })

            sub_nodes_set = {subject}
            sub_edges = []
            for r in out_rows:
                s, rel, o = str(r["subject"] or ""), str(r["relation"] or ""), str(r["object"] or "")
                if s and o:
                    sub_nodes_set.add(s)
                    sub_nodes_set.add(o)
                    sub_edges.append({"from": s, "to": o, "relation": rel})

            for r in in_rows:
                s, rel, o = str(r["subject"] or ""), str(r["relation"] or ""), str(r["object"] or "")
                if s and o:
                    sub_nodes_set.add(s)
                    sub_nodes_set.add(o)
                    sub_edges.append({"from": s, "to": o, "relation": rel})

            if subject.startswith("problem:"):
                try:
                    from warp2.store.problem_taxonomy import TAXONOMY_NODES
                    curr = next((e for e in TAXONOMY_NODES if e.id == subject), None)
                    if curr:
                        if curr.parent_id:
                            inbound.append({"source": curr.parent_id, "relation": "contains", "confidence": None})
                            sub_nodes_set.add(curr.parent_id)
                            sub_edges.append({"from": curr.parent_id, "to": subject, "relation": "contains"})
                        for child in TAXONOMY_NODES:
                            if child.parent_id == subject:
                                outbound.append({"target": child.id, "relation": "contains", "confidence": None})
                                sub_nodes_set.add(child.id)
                                sub_edges.append({"from": subject, "to": child.id, "relation": "contains"})
                        if curr.remediation_batch:
                            t_rec = f"recipe:{curr.remediation_batch}"
                            outbound.append({"target": t_rec, "relation": "remedies", "confidence": None})
                            sub_nodes_set.add(t_rec)
                            sub_edges.append({"from": subject, "to": t_rec, "relation": "remedies"})
                except Exception as exc:
                    noted("warp2/ui/snapshot.py:ObserverSnapshot.get_entity_subgraph", exc)

            if subject.startswith("game:"):
                outbound.append({"target": "area:game_builder", "relation": "verifies", "confidence": None})
                sub_nodes_set.add("area:game_builder")
                sub_edges.append({"from": subject, "to": "area:game_builder", "relation": "verifies"})

            if subject.startswith("web:"):
                try:
                    from warp2.store.webs import WebFormer
                    w_name = subject.replace("web:", "")
                    w_obj = WebFormer().get_web(w_name)
                    if w_obj:
                        for atype in sorted(w_obj.allowed_types):
                            t_node = f"type:{atype}"
                            outbound.append({"target": t_node, "relation": "governs", "confidence": None})
                            sub_nodes_set.add(t_node)
                            sub_edges.append({"from": subject, "to": t_node, "relation": "governs"})
                except Exception as exc:
                    noted("warp2/ui/snapshot.py:ObserverSnapshot.get_entity_subgraph", exc)

            return {
                "subject": subject,
                "inbound": inbound,
                "outbound": outbound,
                "history": history,
                "sub_nodes": list(sub_nodes_set),
                "sub_edges": sub_edges,
            }
        except Exception as exc:
            self.could_not_read.append(f"subgraph for {subject}: {exc!r}")
            return empty_res


# Intention (2026-10-02, measured): WHAT THE WINDOW IS SHOWN OF A BLOCK. A
# training block's details carried its whole concept-space map — every pair
# of its items, keyed by whole model prompts — and the snapshot copied it
# into the KG's nodes: last_snapshot.json reached 3.46 GB, and the window held
# 28.9 GB eighty seconds after it opened. The view shows a block, not its
# pair table; these two are left out of what it is shown (the block itself
# is untouched).
_NOT_SHOWN = ("concept_space_map", "concept_space_pairs")


def _shown(node: dict) -> dict:
    """Intention: a KG node as the window shows it — a block's signals without its concept-space map and pair table."""
    details = node.get("details") if isinstance(node, dict) else None
    signals = details.get("signals") if isinstance(details, dict) else None
    if not isinstance(signals, dict) or not any(k in signals for k in _NOT_SHOWN):
        return node
    kept = {k: v for k, v in signals.items() if k not in _NOT_SHOWN}
    kept["concept_space_items"] = len(signals.get("concept_space_map") or {})
    return {**node, "details": {**details, "signals": kept}}

