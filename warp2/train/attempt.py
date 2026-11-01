# WARP2/warp2/train/attempt.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/attempt.py
#  Used by   : warp2/train/bible.py, which is the only thing that reads the
#              result and turns it into a verdict.
#  Uses      : warp2/record/children.py (run_watched — the one supervised child
#              runner), warp2/settings.py; stdlib json, sys, tempfile.
#  Description:
#    Run a piece of work against the worked examples a skill names, in a child
#    that can be stopped, and say what happened to each one.
#  User intention (Andrew, 2026-09-07):
#    A skill bible "just like the code bible" — and the code bible decides by
#    running a check. This is the running half. It states nothing; it reports.
# ============================================================================
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from warp2.record import children
from warp2.record.children import run_watched
from warp2.settings import fraction

# How long one skill attempt may run. Short: an example is a few calls, and
# work that needs longer than this is not showing the skill, it is hanging.
SECONDS = fraction("WARP2_SKILL_SECONDS", 8.0, minimum=1.0)

# Intention: THE ANSWER IS FOUND BY ITS MARKER, NOT BY BEING THE ONLY THING
# PRINTED. Work under test may print whatever it likes at import time, and a
# runner that parses the whole of stdout reports a defect in the work as a
# defect in itself. The last marked line wins.
MARKER = "WARP2_SKILL_RESULT "

_RUNNER = '''
import importlib.util, json, sys

module_path, payload_path = sys.argv[1], sys.argv[2]
with open(payload_path, "r", encoding="utf-8") as fh:
    payload = json.load(fh)
found = importlib.util.spec_from_file_location("shown_work", module_path)
module = importlib.util.module_from_spec(found)
found.loader.exec_module(module)
call = getattr(module, payload["entrypoint"])
seen = []
for index, case in enumerate(payload["examples"]):
    args = case.get("args") or []
    kwargs = case.get("kwargs") or {}
    try:
        got = call(*args, **kwargs)
        seen.append({"case": index, "passed": got == case["output"],
                     "got": repr(got)[:200]})
    except Exception as exc:
        seen.append({"case": index, "passed": False, "got": "",
                     "broke": type(exc).__name__ + ": " + str(exc)})
print("WARP2_SKILL_RESULT " + json.dumps(seen))
'''


def try_it(code: str, entrypoint: str, examples, seconds: float = 0.0,
           stop=None, python: str = "") -> dict:
    """Run `code` against `examples` and say how each one went.

    Intention: FOUR ENDINGS KEPT APART, the same four `run_watched` keeps.
    Work that ran and got an answer wrong, work that would not import, work
    that ran out of time and work that could not be started are four different
    facts about a model's skill, and folding them into "failed" is how a
    curriculum ends up training a model on a problem it never had.
    """
    cases = [dict(case) for case in (examples or ())]
    if not entrypoint or not cases:
        return {"ran": False, "how": "nothing_to_run", "results": [],
                "said": "the skill names no entrypoint or no examples"}
    with tempfile.TemporaryDirectory(prefix="warp2-skill-") as home:
        root = Path(home)
        shown, payload, runner = (root / "shown_work.py", root / "cases.json",
                                  root / "runner.py")
        shown.write_text(code, encoding="utf-8")
        payload.write_text(json.dumps({"entrypoint": entrypoint,
                                       "examples": cases}), encoding="utf-8")
        runner.write_text(_RUNNER, encoding="utf-8")
        # Intention: `-I` — isolated. The work being judged must not reach the
        # tree that is judging it, and must not pick up whatever happens to sit
        # in the caller's environment. A skill proven with a helping hand is
        # not proven.
        done = run_watched([python or sys.executable, "-I", str(runner),
                            str(shown), str(payload)],
                           max(1.0, float(seconds) or float(SECONDS)), stop=stop,
                           cwd=str(root))
    if done["how"] != children.FINISHED:
        return {"ran": False, "how": done["how"], "results": [],
                "said": str(done.get("said", ""))[:400]}
    said = str(done.get("said", ""))
    marked = [line for line in said.splitlines() if line.startswith(MARKER)]
    if not marked:
        return {"ran": False, "how": "no_answer", "results": [],
                "said": said.strip()[-400:] or "the run printed no result"}
    try:
        results = json.loads(marked[-1][len(MARKER):])
    except ValueError as exc:
        return {"ran": False, "how": "no_answer", "results": [],
                "said": f"the result line could not be read: {exc}"}
    return {"ran": True, "how": children.FINISHED, "results": results, "said": ""}


def scored(results) -> dict:
    """How many of the examples the work actually got right.

    Intention: a share, not a verdict. The bible decides what share is enough;
    this only counts, so the bar lives in exactly one place.
    """
    total = len(results or ())
    passed = sum(1 for one in (results or ()) if one.get("passed"))
    return {"total": total, "passed": passed,
            "share": round(passed / total, 4) if total else 0.0}
