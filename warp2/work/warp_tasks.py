# WARP3/warp2/work/warp_tasks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/warp_tasks.py
#  Used by   : warp2/app/parts/warp_tasks_view.py, warp2/work/queue.py.
#  Uses      : warp2/store/store.py, warp2/work/queue.py, warp2/util.py.
#  Description:
#    Unified manager for autonomous internal warp-tasked work (skills, code
#    derivations, module splits, improvements, and system verifications).
#  User intention (Andrew, 2026-09-27):
#    "make it its own pathway and make something smaller that just shows a min
#    of them below it for warp task like that and have them follow the same
#    striengent path as user task. They should be seprate though to define
#    user task as the thing to interact with and the others to be dealt with
#    by the warp."
# ============================================================================
from __future__ import annotations

from pathlib import Path
from typing import Any

from warp2.store.store import Store
from warp2.record.swallowed import noted


def _clean_name(target: str) -> str:
    """Format target path/symbol into a clean compact identifier."""
    t = str(target or "").replace("\\", "/")
    if t.startswith("projects/skills/"):
        return t.replace("projects/skills/", "skills/")
    if t.startswith("projects/"):
        parts = t.split("/")
        if len(parts) >= 3:
            return f"{parts[1]}/{'/'.join(parts[2:])}"
        return t.replace("projects/", "")
    if t.startswith("area:"):
        return t.replace("area:", "")
    if "::" in t:
        file_part, func_part = t.split("::", 1)
        return f"{Path(file_part).name}::{func_part}"
    return Path(t).name or t


def get_warp_tasks(state: Path | str, store: Store | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Retrieve active internal warp engine tasks.

    Internal warp tasks:
      - Skills (code/logic), splits, builds, tests, improvements, verifications.
      - Autonomous: dealt with by the warp engine without asking for user rating/redo.
      - Stringent: strictly enforced until_it_passes=True; cannot stop until verified.
    """
    state_dir = Path(state)
    owned = store is None
    if store is None:
        store_path = state_dir / "store"
        if store_path.is_dir():
            try:
                store = Store(store_path)
            except Exception:
                store = None

    if store is None:
        return []

    try:
        return _tasks_from_store(store, limit)
    finally:
        if owned:
            store.close()


def _tasks_from_store(store: Store, limit: int) -> list[dict[str, Any]]:
    """Intention: read plain task rows; the caller owns the connection's lifetime."""
    from warp2.work.queue import WorkQueue
    queue = WorkQueue(store)
    open_items = queue.open_items()

    tasks: list[dict[str, Any]] = []
    seen: set[str] = set()

    # Prioritize items currently open in the work queue that are autonomous warp tasks
    for item in open_items:
        subj = item.get("item") or ""
        if not subj or subj in seen:
            continue

        req_by = str(item.get("requested_by") or "").lower()
        if req_by == "user":
            # Reserved strictly for the User Tasks pathway
            continue

        kind = str(item.get("kind") or "task").lower()
        target = str(item.get("target") or subj)

        # Exclude questions and internal need stubs that are not active work units
        if subj.startswith("question:") or subj.startswith("need:"):
            continue

        # Extract retry reason if retrying
        retry_facts = store.current(subject=subj, attr="retry_reason")
        retry_reason = str(retry_facts[-1].get("value") or "") if retry_facts else ""
        is_retrying = bool(retry_reason) or bool(item.get("attempts", 0) > 0)

        # Formatting compact title
        compact_target = _clean_name(target)
        if kind == "build" and "skills" in target:
            title = f"Skill: {compact_target}"
        elif kind == "split":
            title = f"Split: {compact_target}"
        elif kind == "improve":
            title = f"Improve: {compact_target}"
        elif kind == "test":
            title = f"Test: {compact_target}"
        elif kind == "confirm":
            title = f"Confirm: {compact_target}"
        elif kind == "revise":
            title = f"Revise: {compact_target}"
        else:
            title = f"{kind.capitalize()}: {compact_target}"

        verification = str(item.get("verification") or f"verified by {kind} contract")

        tasks.append({
            "id": subj,
            "kind": kind,
            "title": title,
            "target": target,
            "compact_target": compact_target,
            "status": "retrying_until_passes" if is_retrying else "in_progress",
            "until_it_passes": True,  # User intention: same stringent path as user task
            "retry_reason": retry_reason,
            "verification": verification,
            "rank": float(item.get("rank") or 0.0),
            "autonomous": True,  # User intention: dealt with by the warp
        })
        seen.add(subj)
        if len(tasks) >= limit:
            break

    # If queue is light, inspect store for open skill areas
    if len(tasks) < limit:
        try:
            for fact in store.current(attr="state"):
                if fact.get("value") != "open":
                    continue
                subj = str(fact.get("subject") or "")
                if subj in seen or not subj.startswith("area:skills/"):
                    continue
                name_facts = store.current(subject=subj, attr="name")
                name = str(name_facts[-1].get("value") or subj.replace("area:skills/", "")) if name_facts else subj
                tasks.append({
                    "id": subj,
                    "kind": "skill",
                    "title": f"Skill: {name}",
                    "target": subj,
                    "compact_target": name,
                    "status": "in_progress",
                    "until_it_passes": True,
                    "retry_reason": "",
                    "verification": "all property tests and contract checks pass",
                    "rank": 0.5,
                    "autonomous": True,
                })
                seen.add(subj)
                if len(tasks) >= limit:
                    break
        except Exception as exc:
            noted("warp2/work/warp_tasks.py:get_warp_tasks", exc)

    return tasks[:limit]


def enforce_warp_task_stringency(store: Store, subject: str, verification: str = "") -> None:
    """Ensure an autonomous warp task enforces until_it_passes and requested_by: warp."""
    try:
        store.assert_fact(subject, "has", attr="requested_by", value="warp")
        store.assert_fact(subject, "has", attr="until_it_passes", value="true")
        store.assert_fact(subject, "has", attr="state", value="open")
        if verification:
            store.assert_fact(subject, "has", attr="verification", value=str(verification))
    except Exception as exc:
        noted("warp2/work/warp_tasks.py:enforce_warp_task_stringency", exc)
