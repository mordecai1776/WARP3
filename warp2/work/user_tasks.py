# WARP2/warp2/work/user_tasks.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/user_tasks.py
#  Used by   : warp2/app/parts/now_view.py (right sidebar user tasks view),
#              warp2/work/queue.py, warp2/ask/taking.py.
#  Uses      : warp2/ask/inbox.py, warp2/ask/thread.py, warp2/util.py,
#              warp2/store/store.py, warp2/work/queue.py.
#  Description:
#    Unified manager for user-tasked work and active workflows.
#    Ensures user tasks stay visible on the right until done, cannot stop
#    until they pass verification, and gives the user full power to rate the
#    job and redo it with a statement if they think it is not done yet.
#  User intention (Andrew, 2026-09-27):
#    "lets work on the workflow and user tasked work system it should show up
#    on the right until it is done and should not be able to stop until it passes
#    what it has done and allow the user to rate the job if the user thinks it
#    is not done with a statement and redo it."
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from warp2.ask.thread import ANDREW, WARP, Thread
from warp2.util import ensure_dir, now_iso, sha256_hex
from warp2.record.swallowed import noted


RATINGS_FILE = "ratings.jsonl"


# Intention: Safely read a JSON dictionary from disk without failing on missing file or syntax error.
def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _ratings_map(state_dir: Path) -> dict[str, dict]:
    """Load existing user ratings keyed by task_id."""
    ratings_path = state_dir / "asked" / RATINGS_FILE
    out = {}
    if ratings_path.is_file():
        try:
            for line in ratings_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    try:
                        row = json.loads(line)
                        if "task_id" in row:
                            out[str(row["task_id"])] = row
                    except Exception:
                        continue
        except Exception as exc:
            noted("warp2/work/user_tasks.py:_ratings_map", exc)
    return out


def get_user_tasks(state: Path | str, store=None, limit: int = 15) -> dict[str, list[dict[str, Any]]]:
    """Retrieve active and recently completed user-tasked work and workflows.

    Active items:
      - Tasks that have not finished and must stay on the right until done.
    Completed items:
      - Finished tasks eligible for user rating and redo-with-statement.
    """
    state_dir = Path(state)
    active: list[dict[str, Any]] = []
    completed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    ratings = _ratings_map(state_dir)

    # 1. Inspect state/asked/ inbox for tasks waiting or answered
    asked_dir = state_dir / "asked"
    if asked_dir.is_dir():
        for req_file in sorted(asked_dir.glob("*.json"), reverse=True):
            if req_file.stem in ("ratings", "files", "waiting"):
                continue
            req = _read_json(req_file)
            if not req or not req.get("id"):
                continue
            task_id = str(req["id"])
            if task_id in seen_ids:
                continue
            seen_ids.add(task_id)

            kind = str(req.get("kind") or "task")
            # User intention (Andrew, 2026-09-27): "that should only be for user asked things"
            # and "the cube was a training thing it should have not been closed out it just should
            # have been put somewhere else". The user tasked work system on the right sidebar
            # must ONLY show things the user directly tasked. Background training assets,
            # synthetic 3D runs, and model image feedback belong in the training subsystem.
            said = str(req.get("said") or req.get("about") or "")
            target = str(req.get("about") or req.get("target") or req.get("name") or "")
            asked_at = str(req.get("asked_at") or "")

            # Intention: a redo request is about a task already listed, not a
            # task of its own (check G5, 2026-10-09).
            if (
                kind in ("feedback", "redo")
                or req.get("source") in ("training", "synthetic")
                or req.get("synthetic")
                or req.get("is_training")
                or target.startswith("projects/skills/")
                or "/skills/" in target
            ):
                continue

            ans_file = req_file.with_suffix(".answer")
            is_answered = ans_file.is_file()
            ans = _read_json(ans_file) if is_answered else {}

            # Check if this ask led to a work item in the store
            made_target = ans.get("made") or ""
            work_item_id = f"work:revise:{made_target}" if made_target.endswith(".py") else (
                made_target if str(made_target).startswith("work:") else ""
            )

            # Check store state if available
            store_state = ""
            retry_reason = ""
            if store is not None and work_item_id:
                state_facts = store.current(subject=work_item_id, attr="state")
                if state_facts:
                    store_state = str(state_facts[-1].get("value") or "")
                retry_facts = store.current(subject=work_item_id, attr="retry_reason")
                if retry_facts:
                    retry_reason = str(retry_facts[-1].get("value") or "")

            # User intention (Andrew, 2026-09-27):
            # "when a user ask for something it should not let it go until it can produce it at a 100 from the reader"
            # It must not let it go / mark completed until it is produced at 100% (1.0) from the reader.
            r_ev = ans.get("evidence") if isinstance(ans, dict) else None
            r_score = ans.get("reader_score") if isinstance(ans, dict) else None
            is_100_percent = False
            if ans.get("approved") is True:
                is_100_percent = True
            elif r_score is not None and float(r_score) >= 0.999:
                is_100_percent = True
            elif isinstance(r_ev, dict) and r_ev.get("minimum") == 1.0 and r_ev.get("complete") is True:
                is_100_percent = True

            # If not answered, not 100% verified by reader, or store work item is still open -> ACTIVE
            if not is_answered or not is_100_percent or store_state == "open":
                status = "retrying_until_passes" if retry_reason else "in_progress"
                active.append({
                    "id": task_id,
                    "work_item_id": work_item_id or task_id,
                    "title": said or f"{kind.capitalize()} task",
                    "target": target or made_target or task_id,
                    "kind": kind,
                    "status": status,
                    "until_it_passes": True,
                    "retry_reason": retry_reason,
                    "asked_at": asked_at,
                    "source": "inbox",
                })
            else:
                # Answered & verified 100% passed by reader
                rating_info = ratings.get(task_id, {})
                completed.append({
                    "id": task_id,
                    "work_item_id": work_item_id or task_id,
                    "title": said or f"{kind.capitalize()} task",
                    "target": target or made_target or task_id,
                    "kind": kind,
                    "status": "passed",
                    "until_it_passes": True,
                    "finished_at": ans.get("at") or asked_at,
                    "rating": rating_info.get("rating"),
                    "statement": rating_info.get("statement", ""),
                    "source": "inbox",
                })

    # 2. Inspect store for work items explicitly tasked by the user
    if store is not None:
        try:
            # Query work items explicitly requested by user
            # User intention (Andrew, 2026-09-27): "that is meant for just user asked tasked".
            # Background warp work, automated skills, and internal loops must never appear here.
            user_req_facts = [
                f for f in store.current(attr="requested_by")
                if str(f.get("value", "")).lower() == "user"
            ]
            candidate_subjects = {f["subject"] for f in user_req_facts if f.get("subject")}

            for subj in candidate_subjects:
                if subj in seen_ids:
                    continue
                # Exclude internal warp skills and automated background engine work
                # User intention (Andrew, 2026-09-27): "the warp work is going up in the right side
                # that is meant for just user asked tasked".
                if (
                    subj.startswith("projects/skills/")
                    or "/skills/" in subj
                    or "centering_image" in subj
                    or subj.startswith("area:")
                    or subj.startswith("question:")
                    or subj.startswith("need:")
                ):
                    continue
                seen_ids.add(subj)

                state_facts = store.current(subject=subj, attr="state")
                curr_state = str(state_facts[-1].get("value") or "open") if state_facts else "open"

                intent_facts = store.current(subject=subj, attr="user_intention")
                intention = str(intent_facts[-1].get("value") or "") if intent_facts else ""

                said_facts = store.current(subject=subj, attr="user_said")
                said = str(said_facts[-1].get("value") or "") if said_facts else intention

                retry_facts = store.current(subject=subj, attr="retry_reason")
                retry_reason = str(retry_facts[-1].get("value") or "") if retry_facts else ""

                # Extract kind and target from subject
                kind = "task"
                target = subj
                if subj.startswith("work:"):
                    parts = subj.split(":", 2)
                    if len(parts) >= 3:
                        kind, target = parts[1], parts[2]
                    elif len(parts) == 2:
                        kind, target = parts[1], parts[1]
                elif subj.startswith("project:"):
                    kind = "project"
                    target = subj.split(":", 1)[1]

                title = intention or said or f"{kind.capitalize()}: {target}"

                # Try resolving action workflow if procedural memory attached
                workflow_steps = []
                try:
                    if hasattr(store, "procedural") and store.procedural is not None:
                        workflow_steps = store.procedural.get_workflow(target, depth=1)
                except Exception as exc:
                    noted("warp2/work/user_tasks.py:get_user_tasks", exc)

                if curr_state not in ("done", "sunk"):
                    status = "retrying_until_passes" if retry_reason else "in_progress"
                    active.append({
                        "id": subj,
                        "work_item_id": subj,
                        "title": title,
                        "target": target,
                        "kind": kind,
                        "status": status,
                        "until_it_passes": True,
                        "retry_reason": retry_reason,
                        "workflow_steps": workflow_steps,
                        "source": "store",
                    })
                elif curr_state == "done":
                    rating_info = ratings.get(subj, {})
                    completed.append({
                        "id": subj,
                        "work_item_id": subj,
                        "title": title,
                        "target": target,
                        "kind": kind,
                        "status": "passed",
                        "until_it_passes": True,
                        "finished_at": now_iso(),
                        "rating": rating_info.get("rating"),
                        "statement": rating_info.get("statement", ""),
                        "source": "store",
                    })
        except Exception as exc:
            noted("warp2/work/user_tasks.py:get_user_tasks", exc)

    return {
        "active": active[:limit],
        "completed": completed[:limit],
    }


def rate_user_task(state: Path | str, task_id: str, rating: int | float, statement: str = "",
                   store=None) -> dict[str, Any]:
    """Record user rating and evaluation statement for a finished task.

    User intention: allow the user to rate the job with feedback that feeds
    back into the learning loop.
    """
    state_dir = Path(state)
    asked_dir = ensure_dir(state_dir / "asked")
    record = {
        "task_id": str(task_id),
        "rating": int(rating),
        "statement": str(statement).strip(),
        "at": now_iso(),
    }

    # Append to ratings.jsonl
    ratings_file = asked_dir / RATINGS_FILE
    with ratings_file.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    # Store fact assertions if store is active
    if store is not None:
        try:
            store.assert_fact(task_id, "has", attr="user_rating", value=str(rating))
            if statement:
                store.assert_fact(task_id, "has", attr="user_statement", value=str(statement))
        except Exception as exc:
            noted("warp2/work/user_tasks.py:rate_user_task", exc)

    # Feed rating into training blocks
    try:
        from warp2.train.training_blocks import TrainingBlockIngestor
        ingestor = TrainingBlockIngestor(state_dir)
        ingestor.ingest_feedback(
            item=task_id,
            rating=float(rating),
            statement=statement,
            kind="task_rating",
        )
    except Exception as exc:
        noted("warp2/work/user_tasks.py:rate_user_task", exc)

    # Post acknowledgement to thread
    try:
        thread = Thread(state_dir)
        stars = "★" * int(rating) + "☆" * (5 - int(rating))
        thread.add(ANDREW, f"[Task Rating for {task_id}]: {stars} ({rating}/5)" +
                   (f" — \"{statement}\"" if statement else ""))
        thread.add(WARP, f"Received your rating ({rating}/5 stars). Feedback recorded!")
    except Exception as exc:
        noted("warp2/work/user_tasks.py:rate_user_task", exc)

    return {"status": "rated", "task_id": task_id, "rating": rating, "statement": statement}


def redo_user_task(state: Path | str, task_id: str, statement: str, store=None,
                   queue=None) -> dict[str, Any]:
    """Reopen a user task with the user's critique statement and enforce until_it_passes.

    User intention: if the user thinks the job is not done, let them provide
    a statement explaining why and redo it. It will not stop until it passes.
    """
    state_dir = Path(state)
    stmt = str(statement).strip() or "User requested redo: task is not done yet"

    # 1. Record the statement in ratings / feedback
    rate_user_task(state_dir, task_id, rating=1, statement=f"Redo requested: {stmt}", store=store)

    # 2. If it is an inbox request, remove the answer file so it is picked up again
    asked_dir = state_dir / "asked"
    ans_file = asked_dir / f"{task_id}.answer"
    if ans_file.is_file():
        try:
            ans_file.unlink()
        except OSError:
            pass

    # 3. Intention (2026-10-09, check G5): THE WINDOW ASKS, THE RUNNER
    # REOPENS. This read a store and a queue the window never had, so it
    # reopened nothing while saying it had. The redo is put in the inbox; the
    # runner reopens the item through its queue on its next pass
    # (warp2/ask/taking.py `_redo_a_task`). `store` and `queue` are no longer
    # used here.
    from warp2.ask.inbox import REDO, Inbox
    asked = Inbox(state_dir).put(REDO, said=stmt, about=task_id)

    # 4. Announce the redo on the conversation thread — what was done, not more.
    try:
        thread = Thread(state_dir)
        thread.add(ANDREW, f"[Task Not Done — Redo Request for {task_id}]: {stmt}")
        thread.add(
            WARP,
            f"Asked the warp to redo \"{task_id}\" with your words: \"{stmt}\". "
            f"It reopens it on its next pass and works on it until it passes.",
            target=task_id,
            status="asked",
        )
    except Exception as exc:  # the ask stands even when it cannot be said
        print(f"redo asked; could not say so in the thread: {exc!r}")

    return {
        "status": "asked",
        "task_id": task_id,
        "statement": stmt,
        "until_it_passes": True,
        "asked": asked["id"],
    }
