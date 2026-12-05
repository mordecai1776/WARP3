# WARP3/warp2/sweep/work_sweep.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/work_sweep.py
#  Used by   : warp2/work/side/doctor.py, warp2/run.py (`sweep`).
#  Uses      : warp2/gate/owed.py (the project files, and each file's kind),
#              warp2/gate/contracts.py (the rules), warp2/gate/calls_exist.py
#              (missing_many — every file's calls looked up in one look),
#              warp2/sweep/made_by_the_loop.py (only the loop's own files), warp2/sweep/{seen,archive}.py,
#              warp2/make/judges.py (every model judges a made file).
#  Description:
#    Slop taken out of the work. Two looks:
#    Only files whose bytes are exactly what the loop wrote are looked at
#    (made_by_the_loop.py) — never a person's code.
#      1. by code — every such file, each time its bytes change, against
#         the rules that say code cannot work: it does not parse, defines
#         nothing, has empty bodies, placeholders, TODOs, NotImplementedError,
#         a value stored over its own method, values read that nothing sets,
#         notes saying the work is not done, calls to things that do not
#         exist; a test that has no tests or asserts nothing. (A missing
#         header is not slop — that is an update, not a remake.)
#      2. by every model — one file the loop made a turn, newest first,
#         judged whole against what its area is for; judged wrong (below
#         half, and most of the judges' weight saying it is not right) is slop.
#    Slop is archived and made again (archive.py).
#  User intention (Andrew, 2026-09-24): "we might need to have a doctor sweep of
#    the work and the kg to get rid of slop." Chose: archive and remake.
#  2026-11-17 (BUILD_LOG 1714): the judges see the state here, as everywhere
#    else they judge.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.sweep.archive import archive_and_remake
from warp2.sweep.seen import Seen, looks_of

# Intention: the rules whose refusal means the code cannot work — slop, not debt.
SLOP = ("parses", "has_definitions", "no_empty_bodies", "no_placeholders", "no_todo_markers",
        "no_not_implemented", "no_shadowed_methods", "sets_what_it_reads", "no_placeholder_notes",
        "its_calls_exist", "has_tests", "asserts_behaviour")


def cannot_work(code: str, path: str, root, calls: list | None = None) -> list:
    """The complaints about this file from the rules that say it cannot work.

    Intention: `calls` is what was already found missing for this file in one
    look over many files (calls_exist.missing_many); given, the per-file
    look is not made again.
    """
    from warp2.gate.contracts import contract_for
    from warp2.gate.owed import context_of, kind_of
    contract = contract_for(kind_of(path))
    if contract is None:
        return []
    context = context_of(path, root)
    said = []
    for clause in contract.clauses:
        if clause.name not in SLOP or (clause.name == "its_calls_exist" and calls is not None):
            continue
        complaint = clause.check(code, context)
        if complaint:
            said.append(f"{clause.name}: {complaint}")
    if calls:
        said.append("its_calls_exist: calls things that do not exist: " + ", ".join(calls[:4]))
    return said


def by_code(root, state, store, queue, apply: bool = True) -> dict:
    """Intention: every changed project file checked; slop archived and remade (or only listed)."""
    from warp2.gate.owed import Owed
    from warp2.gate.calls_exist import missing_many
    from warp2.gate.owed import NOT_WORK
    from warp2.sweep.made_by_the_loop import loop_made
    seen = Seen(state, "work")
    found, looked, fresh = [], 0, {}
    made = loop_made(root, state)
    for full in Owed(root, store).files():
        path = full.relative_to(Path(root)).as_posix()
        if full.name in NOT_WORK or path not in made:
            continue
        try:
            code = full.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if seen.fresh(path, looks_of(code)):
            fresh[path] = code
    calls = missing_many(fresh)
    for path, code in fresh.items():
        looks = looks_of(code)
        looked += 1
        said = cannot_work(code, path, root, calls.get(path, []))
        if said:
            done = archive_and_remake(root, store, queue, path, said[0]) if apply else {"path": path}
            found.append(dict(done, why=said))
        seen.looked(path, looks, "; ".join(said) or "clean")
    if apply:
        seen.save()
    return {"looked": looked, "slop": found}


def _intention(projects, path: str) -> str:
    """Intention: what the area this file realises is for, as its project says."""
    for name in projects.names() if projects is not None else []:
        for area in projects.areas(name):
            if area.get("artifact") == path:
                return str(area.get("intention") or area.get("name") or "")
    return ""


def by_models(root, state, store, queue, fleet, ledger, projects) -> dict:
    """Intention: one file the loop made, newest first, judged whole by every model."""
    from warp2.make.judges import Judges
    seen = Seen(state, "work_judged")
    from warp2.sweep.made_by_the_loop import loop_made
    made = sorted(loop_made(root, state),
                  key=lambda p: -(Path(root) / p).stat().st_mtime if (Path(root) / p).is_file() else 0)
    for path in made:
        full = Path(root) / path
        if not full.is_file() or not path.startswith("projects/"):
            continue
        code = full.read_text(encoding="utf-8", errors="replace")
        looks = looks_of(code)
        if not seen.fresh(path, looks):
            continue
        what = _intention(projects, path) or f"the file {path}"
        # Intention (BUILD_LOG 1714): the judges see the state, as everywhere else they judge (1713), so each
        # judge's sight (1708) counts in this verdict.
        verdict = Judges(fleet, ledger, state_dir=state).judge(
            "whole", what, code, ["it does what it is for, and really works"], everyone=True, target=str(path))
        slop = bool(verdict["by"]) and not verdict["passed"] and verdict["right"] < 0.5
        seen.looked(path, looks, f"score {verdict['score']}, right {verdict['right']}")
        seen.save()
        if slop:
            done = archive_and_remake(root, store, queue, path,
                                      f"judged wrong by the models (score {verdict['score']}, right {verdict['right']})")
            return {"did": "swept", "file": path, **done, "receipts": verdict.get("receipts", {}),
                    "panel_seconds": verdict.get("panel_seconds", 0.0)}
        # Intention (BUILD_LOG 2632, Codex 785): the panel's asks and house request ids go into the step's record.
        return {"did": "kept", "file": path, "score": verdict["score"], "right": verdict["right"],
                "receipts": verdict.get("receipts", {}), "panel_seconds": verdict.get("panel_seconds", 0.0)}
    return {"did": "nothing", "why": "every file the loop made has been judged as it is"}
