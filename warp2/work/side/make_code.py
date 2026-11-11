# WARP2/warp2/work/side/make_code.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/make_code.py
#  Used by   : warp2/work/side/turns.py (ORDER),
#              warp2/work/side/tests/test_the_code_turn_finds_writes_and_rewrites.py.
#  Uses      : warp2/makers/{asker,code_tasks,code_choice,code_loop,code_ways}.py,
#              warp2/work/side/step.py.
#  Description:
#    The code turn. Each turn, one small piece of each:
#      look    - one new coding task with its tests (Exercism) and one page of
#                examples (Rosetta Code) looked for and kept with their licence;
#      write   - the task that is newest and still being learned
#                (code_choice.py) is written, tested in the sandbox, and fixed
#                while it passes more cases (code_loop.py); its share passed
#                goes into the skills table;
#      rewrite - one task solved in full is written one way it has not been
#                yet (a loop, recursion, comprehensions, functional, a class),
#                with an example written that way beside it, and kept only
#                when it passes every case and really is written that way
#                (code_ways.py).
#    How many of the examples seen are written each way is said too.
#    Each piece says what it did; one that cannot be done says why and the
#    rest still go. The words go into the Action Centre thread.
#  User intention (Andrew, 2026-11-08 20:44): "As far as code goes, it should
#    be looking for new types of code. It should look at the codes it has seen
#    and try to figure out different ways to write different types of codes.
#    It should also be looking for examples as well, the same as games."
#    23:40: "Build the whole system." (BUILD_LOG 1466.)
# ============================================================================
"""Find coding tasks and examples, write and fix the newest, and write solved ones other ways."""
from __future__ import annotations

from warp2.work.side.step import Step


class MakeCodeStep(Step):
    """Look for tasks and examples, write and fix one task, and write one solved task another way."""

    verb = "make_code"
    target = "practice:code"
    produced = ("state:code",)
    learning = True

    def asker(self):
        """Intention: where the coding tasks and examples are asked for - the network; a test hands in its own."""
        from projects.game_builder.fetch_copy import Asker
        return Asker()

    def body(self) -> dict:
        """Intention: look, write, rewrite - in that order, each said in the thread."""
        from warp2.makers.asker import model_asker
        from warp2.makers.code_tasks import fetch_one_of_each
        from warp2.makers.sandbox import Sandbox
        state = self.shared.state
        loop = self.shared.loop
        ask = model_asker(loop, "build")
        stop = getattr(getattr(loop, "pathway", None), "stop", None)
        looked = fetch_one_of_each(state, self.asker())
        if ask is None:
            wrote, rewrote = ({"did": "nothing", "why": "no model takes build work"},
                              {"way": "", "said": "no model takes build work"})
        else:
            wrote = self._piece("wrote", lambda: self._write(state, ask, Sandbox(stop=stop)))
            rewrote = self._piece("rewrote", lambda: self._rewrite(state, ask, Sandbox(stop=stop)))
        from warp2.makers.code_ways import seen_ways
        seen = seen_ways(state)
        self.shared.tell("Code: " + "; ".join(self._words(looked, wrote, rewrote))
                         + "; ways in the examples seen: " + ", ".join(f"{w} {n}" for w, n in seen.items()))
        return {"looked": looked, "wrote": wrote, "rewrote": rewrote, "seen_ways": seen}

    @staticmethod
    def _write(state, ask, sandbox) -> dict:
        """Intention: the task newest and still being learned, written, tested and fixed."""
        from warp2.makers.code_choice import next_task
        from warp2.makers.code_loop import CodeLoop
        slug = next_task(state)
        if not slug:
            return {"did": "nothing", "why": "no coding task is kept yet, or every one is solved"}
        return CodeLoop(state, ask, slug, sandbox).run()

    @staticmethod
    def _rewrite(state, ask, sandbox) -> dict:
        """Intention: one solved task written one way it has not been yet."""
        from warp2.makers.code_ways import Ways
        return Ways(state).try_one(ask, sandbox)

    @staticmethod
    def _piece(name: str, run) -> dict:
        """Intention: one piece of the turn; one that fails says why, and the rest still goes."""
        try:
            return run()
        except Exception as exc:
            from warp2.record.swallowed import noted
            noted(f"warp2/work/side/make_code.py:MakeCodeStep.{name}", exc)
            return {"did": "nothing", "why": f"{type(exc).__name__}: {exc}"}

    @staticmethod
    def _words(looked: dict, wrote: dict, rewrote: dict) -> list:
        """Intention: what the turn did, in plain words."""
        out = []
        for name, got in looked.items():
            out.append(f"took {name} {got['took']}" if got.get("took") else f"{name}: {got.get('said', '')}")
        if wrote.get("did") == "practised":
            out.append(f"wrote {wrote['task']}: {round(100 * wrote['right'])}% of {wrote['of']} cases pass "
                       f"({wrote['why']})")
        else:
            out.append(f"wrote nothing: {wrote.get('why', '')}")
        if rewrote.get("way") and rewrote.get("task"):
            out.append(f"{rewrote['task']} as {rewrote['way']}: " + ("kept" if rewrote.get("kept")
                                                                        else rewrote.get("why", "not kept")))
        else:
            out.append(f"no new way: {rewrote.get('said', rewrote.get('why', ''))}")
        return out

    def level(self, value) -> float | None:
        """Intention: the share of cases the task worked this turn now passes - this step's learning level."""
        wrote = (value or {}).get("wrote") or {}
        return float(wrote["right"]) if isinstance(wrote.get("right"), (int, float)) else None
