# WARP3/projects/pop_growth_lab/lab/mine.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/mine.py
#  Used by   : the lab chain (python -m pop_growth_lab.lab.mine <seconds> [cap seconds]); lab/mine_watch.py; tests.
#  Uses      : lab/best.py (read, put: the lab's current best), lab/settings.py (all_settings, born_config,
#              _changed, _scaled, NOT_THE_NETWORKS, OTHER_WORDS), lab/shapes.py (build), lab/measure.py (unseen),
#              lab/cost.py (weights_in_use), lab/rest.py (teach_to_rest), lab/stuck.py (ROWS), lab/path_run.py (task_named),
#              lab/real.py (RealStuck); behemoth_eye/eye/keep_if_better.py (share_noise); stdlib json, sys, time,
#              pathlib.
#  Description:
#    THE LAB AS A MINE: ADAPTIVE, WITH MATHEMATICAL LIMITS. One changed configuration of a concept pair's network
#    at a time is read against the current best; the best moves when one is shown better; the mine stops where
#    its measure can show nothing more, and takes up again when there is more data. Nothing in it is a set size:
#    THE PANEL IS WHATEVER DATA THERE IS. Every pair the Eye keeps that holds rows of both answers sits on the
#      panel (read only; half its rows taught, half never shown), beside made-up rungs whose truth is known. The
#      seats with the most rows are read first - they have the least noise, so they say the most. A new dataset
#      brings new seats by itself; a pair that gains rows becomes a new seat (its name with its row count).
#    A TEACHING ENDS WHEN THE NETWORK RESTS, not at a set time: no node came or went for two of its own
#      stretches and its loss is no better than the stretch before (the lab's own rule, lab/stuck.py). The
#      caller's cap is only the user's limit on one teaching; a reading that hit it says so.
#    ONE READING AT A TIME. A step of the mine is one network taught on one seat and seed - never a block of
#      them. What is read is kept by seat, so when data changes only the seats that changed are read again;
#      everything else stands.
#    THE VERDICT - more right with less: on every seat and seed read, at least as right on rows never shown, no
#      more weights, and no more work past what work itself varies by between seeds; and on at least one, better
#      by more than can be put down to noise.
#    THE MATHEMATICAL LIMITS:
#      a. A candidate ends at its first clear loss (it must be nowhere worse, so it cannot win after one), and a
#         teaching ends as soon as it has spent more work than the best did on that seat (it has already lost).
#      b. The step shrinks smoothly: every setting changed alone by x2 and x1/2; when every candidate of a step
#         is read with no winner but with changes that could be told from the best, the next step is its square
#         root. Switches and words are tried at the first step only.
#      c. The mine stops where the measure stops: a share right on n rows cannot be told apart inside
#         sqrt(p(1-p)/n) (eye/keep_if_better.py), work inside its own spread between seeds. When every candidate of
#         a step is read on every seat and none won and none could be told from the best, smaller steps can show
#         nothing either. That is the limit.
#      d. The limit is worked out again from the data each time it is asked: a seat with more rows has a smaller
#         noise and has not been read, so the candidates are no longer all read, and the mine goes on - only on
#         what is new. At its limit the mine leaves a watch (lab/mine_watch.py) that puts it back when that happens.
#      e. THE MINE CHECKS ITSELF: settings that cannot matter to these networks (how pictures are loaded) stay
#         among the candidates. If one is told from the best, or passes as better, that is noise getting through;
#         it is counted and said, and such a setting is never made the best.
#    Every reading is a line in results/mine.jsonl; results/MINE.md says where the mine stands. When its time is
#    up the mine writes its own next line into the chain's list (after everything waiting there), and before it,
#    when the best moved, a line that refines the Eye's pairs with the new best.
#  User intention (Andrew, 2026-11-27 23:02): "make this lab a continued space to mine for better configurations
#    the future continuous improvement." 23:25: "build in mathematical limits to the mine and have that as a
#    stopping point." 23:41: "the math limit to reevaluate when datasets or more data is found". 23:46: "It needs
#    to be adaptive".
# ============================================================================
"""An adaptive mine: one reading at a time against the current best, on all the data there is, to a limit the data sets."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from . import best as best_file
from .cost import weights_in_use
from .rest import teach_to_rest
from .measure import unseen
from .shapes import build
from .stuck import ROWS

RESULTS = Path(__file__).resolve().parents[1] / "results" / "mine.jsonl"
STATE = Path(__file__).resolve().parents[3] / "state"
STEPS = STATE / "control" / "commands" / "lab_chain_steps.txt"

RUNGS = ("2_corner", "3_band", "4_crossed")   # fault: ok the made-up rungs whose truth is known: one line cannot do them, a few nodes can
SEEDS = (1, 2)                                 # fault: ok two seeds: the fewest that show how much work varies by itself
FIRST_STEP = 2.0                               # fault: ok the first step doubles and halves; every later step is its square root
CAP = 600.0                                    # fault: ok the user's limit on one teaching when the caller gives none; a network at rest ends sooner


class Seat:
    """Intention: one place on the panel - a task by name, how many rows it is read on, and how to get the task
    (an Eye pair is only read from its file when a reading on it is needed)."""

    def __init__(self, name: str, rows: int, get) -> None:
        """Intention: hold the three; the task is fetched once."""
        self.name, self.rows, self._get, self._task = str(name), int(rows), get, None

    def task(self):
        """Intention: the task itself."""
        if self._task is None:
            self._task = self._get()
        return self._task

    def key(self, seed: int) -> str:
        """Intention: what a reading on this seat is kept under - a seat with more rows is another seat."""
        return f"{self.name}|{self.rows} rows|seed {seed}"


def _usable(eye_home: Path, stem: str):
    """Intention: an Eye pair as a lab task if it holds rows of both answers (taught and never shown), else None."""
    from .real import RealStuck
    real = RealStuck(eye_home, stem, 1)
    if not real.usable:
        return None
    both = all(len({int(t.argmax()) for _x, t in rows}) > 1 for rows in (real.task.teach, real.task.unseen))
    return real.task if both else None


def panel(state: Path | None = STATE, known: Path | None = None) -> list:
    """Intention: the seats - the made-up rungs, and every pair the Eye keeps that holds rows of both answers,
    most rows first. What was learned of each pair is kept beside the results under the pair's own stamp
    (results/mine_seats.json), so only pairs that changed are read again. With no Eye to read, the rungs alone."""
    from .path_run import task_named
    seats = [Seat(name, ROWS * 2 ** 2, (lambda name=name: task_named(name))) for name in RUNGS]
    if state is None:
        return seats
    eye_home = Path(state) / "models" / "eye"
    known = RESULTS.parent / "mine_seats.json" if known is None else Path(known)
    try:
        seen = json.loads(known.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fault: ok nothing learned of the pairs yet
        seen = {}
    now = {}
    for note in sorted((eye_home / "pair_sizes").glob("*.json")):
        try:
            stamp = str(json.loads(note.read_text(encoding="utf-8")).get("stamp", ""))
        except (OSError, ValueError):  # fault: ok a note being written now: the pair is looked at next time
            continue
        was = seen.get(note.stem)
        if was is None or was["stamp"] != stamp:
            try:
                task = _usable(eye_home, note.stem)
            except Exception as exc:  # fault: ok a pair that cannot be read now is said and looked at next time
                print(f"pair {note.stem} could not be read for the panel: {type(exc).__name__}: {exc}")
                continue
            was = {"stamp": stamp, "name": task.name if task else "", "rows": len(task.unseen) if task else 0}
        now[note.stem] = was
    known.parent.mkdir(parents=True, exist_ok=True)
    known.write_text(json.dumps(now), encoding="utf-8")
    eyes = [Seat(held["name"], held["rows"], (lambda stem=stem: _usable(eye_home, stem))) for stem, held in now.items() if held["rows"]]
    return seats + sorted(eyes, key=lambda seat: (-seat.rows, seat.name))


def configured(task, settings: dict):
    """Intention: the config a network for this task is born with, these settings set on it; None for none (the
    Eye's own)."""
    if not settings:
        return None
    from .settings import _changed, born_config
    made = born_config(task)
    for name, value in settings.items():
        made = _changed(made, name, value)
    return made


def candidates(task, settings: dict, step: float = FIRST_STEP) -> list:
    """Intention: every one-setting change from these settings at this step - (what is said of it, the setting,
    its new value). A number is made `step` times as big and `step` times as small; a switch is turned and a word
    changed for another only at the first step (they have no smaller step)."""
    from .settings import NOT_THE_NETWORKS, OTHER_WORDS, _scaled, all_settings, born_config
    base = configured(task, settings) or born_config(task)
    out = []
    for name, value in all_settings(base).items():
        if name in NOT_THE_NETWORKS:
            continue
        if isinstance(value, bool):
            out += [(f"{name}: {value} -> {not value}", name, not value)] if step == FIRST_STEP else []
        elif isinstance(value, str):
            out += [(f"{name}: {value} -> {word}", name, word) for word in OTHER_WORDS.get(name, ()) if word != value] if step == FIRST_STEP else []
        else:
            for times in (1.0 / step, step):
                new = _scaled(value, times)
                if new != value:
                    out.append((f"{name}: {value!r} x {times:.4g} -> {new!r}", name, new))
    return out


def is_null(name: str) -> bool:
    """Intention: whether a setting cannot matter to these networks - the "data." settings say how pictures are
    loaded for the tested project's own runs; the lab hands every network its rows itself. They are kept among the
    candidates ON PURPOSE as the mine's check on itself: whatever they seem to do is noise. Seen 2026-11-28 in the
    every-setting sweep: data.image_size and data.num_workers "moved" the share right by 0.12 to 0.25."""
    return str(name).startswith("data.")


def read(task, seed: int, settings: dict, cap: float, work_bound: float | None = None) -> dict:
    """Intention: a network born from one node with these settings, taught until it rests (no node came or went
    for two of its own stretches and its loss no better than the stretch before - lab/stuck.py's rule), then read
    on rows never shown. It ends sooner when it has spent more work than `work_bound` (the best's on this seat: it
    has already lost) or at the cap (the user's limit on one teaching); the reading says which."""
    net, number = build(task, seed, (1,), "", config=configured(task, settings))
    net.growth_held = False
    del net._offer_removals
    taught = teach_to_rest(net, task, seed, number, cap, work_bound)
    seen = unseen(net, task, seed)
    return {"right": seen["right"], "weights": weights_in_use(net), "nodes": net.nodes(), "work": taught["work"], "batches": taught["batches"],
            "ended": taught["ended"]}


def work_spread(standing: dict, seat: Seat) -> float:
    """Intention: how much work varies by itself on this seat - the widest gap between the best's own seeds.
    Unknown until every seed of the best is read: then nothing about work can be told apart yet."""
    got = [standing.get(seat.key(seed)) for seed in SEEDS]
    return float("inf") if any(g is None for g in got) else max(g["work"] for g in got) - min(g["work"] for g in got)


def compared(reading: dict, base: dict, rows: int, spread: float) -> dict:
    """Intention: a reading against the best's on the same seat and seed - "worse" (less right, more weights, or
    more work past its own spread), "better" (the same turned round), and "told_apart" (a difference in right
    past sqrt(p(1-p)/n), in weights at all, or in work past its spread)."""
    from behemoth_eye.eye.keep_if_better import share_noise
    noise = share_noise(base["right"], rows)
    right_apart = noise is None or abs(reading["right"] - base["right"]) > noise
    work_apart = abs(reading["work"] - base["work"]) > spread
    worse = reading["right"] < base["right"] or reading["weights"] > base["weights"] or (work_apart and reading["work"] > base["work"])
    better = not worse and ((right_apart and reading["right"] > base["right"]) or reading["weights"] < base["weights"]
                            or (work_apart and reading["work"] < base["work"]))
    return {"worse": worse, "better": better, "told_apart": right_apart or reading["weights"] != base["weights"] or work_apart,
            "lost": worse and (right_apart or reading["weights"] > base["weights"] or work_apart)}


def lines(path: Path) -> list:
    """Intention: the mine's lines so far."""
    try:
        return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:  # fault: ok no lines yet
        return []


class Standing:
    """Intention: where the mine stands for the best as it is now - everything read of the best and of each
    candidate, by seat, from the mine's lines - and what comes next."""

    def __init__(self, rows: list, held: dict, seats: list) -> None:
        """Intention: only lines read against this best (by how many times it has moved) count."""
        self.generation = len(held["settings"]) + len(held["history"])
        self.settings = {name: got["value"] for name, got in held["settings"].items()}
        self.seats, self.best, self.of = list(seats), {}, {}
        self.nulls_won = set()
        for row in rows:
            if row.get("generation") != self.generation:
                continue
            if row["kind"] == "null won":
                self.nulls_won.add((row["step"], row["said"]))
            elif row["kind"] == "best":
                self.best[row["key"]] = row["reading"]
            elif row["kind"] == "reading":
                self.of.setdefault((row["step"], row["said"]), {})[row["key"]] = row.get("reading") or {"error": row.get("error")}

    def keys(self) -> list:
        """Intention: every seat and seed, a whole seed over every seat before the next seed - so a second seed
        is only reached by what stood through the first."""
        return [(seat, seed) for seed in SEEDS for seat in self.seats]

    def state_of(self, step: float, said: str) -> dict:
        """Intention: a candidate as read so far - "next" (the seat and seed to read next, or None when it is
        finished), "lost", "told_apart", "won", and the counts."""
        got = self.of.get((step, said), {})
        out = {"next": None, "lost": False, "told_apart": False, "won": False, "better": 0, "worse": 0, "read": 0, "error": False}
        if (step, said) in self.nulls_won:            # a setting that cannot matter "won": said, never made the best, done
            out.update({"lost": True, "told_apart": True})
            return out
        for seat, seed in self.keys():
            key = seat.key(seed)
            if key not in got:
                out["next"] = out["next"] or (seat, seed)
                continue
            if "error" in got[key]:
                out.update({"error": True, "lost": True, "next": None})
                return out
            if key not in self.best:
                continue
            verdict = compared(got[key], self.best[key], seat.rows, work_spread(self.best, seat))
            out["read"] += 1
            out["better"] += verdict["better"]
            out["worse"] += verdict["worse"]
            out["told_apart"] = out["told_apart"] or verdict["told_apart"]
            if verdict["lost"] or (out["worse"] and out["told_apart"]):
                out.update({"lost": True, "next": None})          # limit a: worse somewhere and told from the best - it cannot win, and it has been seen
                return out
        out["won"] = out["next"] is None and out["worse"] == 0 and out["better"] > 0
        return out

    def next(self) -> dict:
        """Intention: what the mine does next - {"do": "best", seat, seed} (the best is not yet read there),
        {"do": "candidate", step, said, name, value, seat, seed}, {"do": "won", ...} (a finished candidate is the
        new best), or {"do": "limit", step, why}. Steps go down by square roots (limits b and c)."""
        for seat, seed in self.keys():
            if seat.key(seed) not in self.best:
                return {"do": "best", "seat": seat, "seed": seed}
        step = FIRST_STEP
        while True:
            offered = candidates(self.seats[0].task(), self.settings, step)
            if not offered:
                return {"do": "limit", "step": step, "why": f"no setting moves any more at a step of x{step:.4g}"}
            states = [(offer, self.state_of(step, offer[0])) for offer in offered]
            for (said, name, value), state in states:
                if state["won"]:
                    return {"do": "won", "step": step, "said": said, "name": name, "value": value, "state": state}
            for (said, name, value), state in states:
                if state["next"] is not None:
                    seat, seed = state["next"]
                    return {"do": "candidate", "step": step, "said": said, "name": name, "value": value, "seat": seat, "seed": seed}
            if not any(state["told_apart"] or state["error"] for _offer, state in states):
                return {"do": "limit", "step": step, "why": (
                    f"every one of the {len(offered)} changes at a step of x{step:.4g} was read on all {len(self.seats)} seats and "
                    f"{len(SEEDS)} seeds: none won, and none could be told from the best (nothing past sqrt(p(1-p)/n), no weight "
                    f"changed, no work past its own spread) - smaller steps can show nothing")}
            step = step ** 0.5


def said_where(rows: list, held: dict, seats: list) -> str:
    """Intention: where the mine stands - the best now, the panel, how far the reading has gone, the limit if
    it is there, and the candidates still standing."""
    standing = Standing(rows, held, seats)
    out = ["## The best now", ""] + ([f"- {name} = {got['value']!r} ({got['shown_by']})" for name, got in held["settings"].items()]
                                     or ["- the Eye's own settings: nothing has been shown better yet"])
    eyes = [seat for seat in seats if seat.name not in RUNGS]
    out += ["", f"The panel: {len(seats)} seats - {len(seats) - len(eyes)} made-up rungs and {len(eyes)} of the Eye's pairs "
                f"({sum(seat.rows for seat in eyes)} rows never shown in all; most on one seat {max([seat.rows for seat in eyes] or [0])}).",
            f"Readings against this best: the best itself on {len(standing.best)} of {len(standing.keys())} seat-seeds; "
            f"{sum(len(got) for got in standing.of.values())} of candidates ({len(standing.of)} candidates begun)."]
    step = min([key[0] for key in standing.of] or [FIRST_STEP])
    out += [f"Smallest step reached: x{step:.4g}."]
    nulls = [(said, standing.state_of(step_, said)) for (step_, said) in standing.of if is_null(said.split(":")[0])]
    done = [state for _said, state in nulls if state["next"] is None]
    out += [f"The mine's check on itself - settings that cannot matter ({len(nulls)} begun, {len(done)} finished): told from the best in "
            f"{sum(1 for state in done if state['told_apart'])}, passed as better in {len(standing.nulls_won)}. Any of either is the noise the measure lets through."]
    following = standing.next()
    if following["do"] == "limit":
        out += ["", f"**The mine is at its limit:** {following['why']}. It is worked out again from the data whenever it is asked: a seat with more rows, or a new seat, has not been read, and the mine goes on with only that."]
    standing_still = sorted(((said, standing.state_of(step_, said)) for (step_, said) in standing.of), key=lambda item: (-item[1]["better"], item[1]["worse"]))
    out += ["", "## Candidates still standing (not yet lost), the most seats better first", "", "| the change | better on | worse (inside the noise) on | read on |", "|---|---|---|---|"]
    out += [f"| {said} | {state['better']} | {state['worse']} | {state['read']} |" for said, state in standing_still if not state["lost"]][:20]   # fault: ok how many are shown
    return "\n".join(out)


def one_reading(seats: list, cap: float, results: Path, best_path: Path | None, say=print) -> dict:
    """Intention: the mine's next step done - one network taught and read, or the best moved, or the limit said."""
    held = best_file.read(best_path)
    standing = Standing(lines(results), held, seats)
    todo = standing.next()
    with Path(results).open("a", encoding="utf-8") as out:
        def keep(row: dict) -> dict:
            row = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "generation": standing.generation, **row}
            out.write(json.dumps(row) + "\n")
            return row
        if todo["do"] == "limit":
            say(f"{time.strftime('%H:%M:%S')} THE MINE IS AT ITS LIMIT: {todo['why']}")
            return {"kind": "limit", **{key: todo[key] for key in ("step", "why")}}
        if todo["do"] == "won" and is_null(todo["name"]):
            say(f"{time.strftime('%H:%M:%S')} {todo['said']}: A SETTING THAT CANNOT MATTER PASSED AS BETTER - it is not made the best; "
                f"the measure let noise through here (better on {todo['state']['better']} of {todo['state']['read']})")
            return keep({"kind": "null won", "step": todo["step"], "said": todo["said"], "setting": todo["name"], "better": todo["state"]["better"],
                         "read": todo["state"]["read"]})
        if todo["do"] == "won":
            state = todo["state"]
            best_file.put(todo["name"], todo["value"], f"the mine, {time.strftime('%Y-%m-%d %H:%M')}: nowhere worse on {state['read']} seat-seeds "
                          f"({len(seats)} seats), better past the noise on {state['better']}", best_path)
            say(f"{time.strftime('%H:%M:%S')} {todo['said']}: nowhere worse on {state['read']}, better on {state['better']} -> THE NEW BEST")
            return keep({"kind": "won", "step": todo["step"], "said": todo["said"], "setting": todo["name"], "value": todo["value"],
                         "better": state["better"], "read": state["read"]})
        seat, seed = todo["seat"], todo["seed"]
        key = seat.key(seed)
        if todo["do"] == "best":
            reading = read(seat.task(), seed, standing.settings, cap)
            say(f"{time.strftime('%H:%M:%S')} the best on {key}: right {reading['right']:.3f}, weights {reading['weights']}, work {reading['work']}, ended {reading['ended']}")
            return keep({"kind": "best", "key": key, "reading": reading})
        base = standing.best[key]
        try:
            reading = read(seat.task(), seed, {**standing.settings, todo["name"]: todo["value"]}, cap, work_bound=base["work"] + work_spread(standing.best, seat))
        except Exception as exc:  # fault: ok a configuration the network cannot be born or taught with is said, and the candidate is done
            say(f"{time.strftime('%H:%M:%S')} {todo['said']} on {key}: could not be run - {type(exc).__name__}: {exc}")
            return keep({"kind": "reading", "step": todo["step"], "said": todo["said"], "key": key, "error": f"{type(exc).__name__}: {exc}"})
        verdict = compared(reading, base, seat.rows, work_spread(standing.best, seat))
        say(f"{time.strftime('%H:%M:%S')} {todo['said']} on {key}: right {reading['right']:.3f} (best {base['right']:.3f}), weights {reading['weights']} "
            f"({base['weights']}), work {reading['work']} ({base['work']}), ended {reading['ended']}"
            f"{' - a clear loss, it is done' if verdict['lost'] else ''}")
        return keep({"kind": "reading", "step": todo["step"], "said": todo["said"], "setting": todo["name"], "value": todo["value"], "key": key,
                     "reading": reading, **verdict})


def goes_on(steps: Path, seconds: float, cap: float, moved: bool, at_limit: bool = False) -> None:
    """Intention: the mine's own next line in the chain's list, after everything waiting there; before it, when
    the best moved, a line that refines the Eye's pairs with the new best and leaves the better ones in its inbox.
    At its limit the line is the watch for new data (lab/mine_watch.py), which puts the mine back when there is some."""
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    last = (f"the mine is at its limit and watches for new data ({stamp})|pop_growth_lab.lab.mine_watch|{seconds:g}|{cap:g}" if at_limit
            else f"the mine goes on ({stamp})|pop_growth_lab.lab.mine|{seconds:g}|{cap:g}")
    new = ([f"refine with the new best ({stamp})|pop_growth_lab.lab.refine_run|3600|30|-|deliver"] if moved else []) + [last]
    with Path(steps).open("a", encoding="utf-8", newline="") as out:
        out.write("".join(line + "\r\n" for line in new))


def main(seconds: float, cap: float = CAP, say=print, seats: list | None = None, results: Path | None = None,
         best_path: Path | None = None, steps: Path | None = STEPS, state: Path | None = STATE) -> list:
    """Intention: readings until the time is up or the limit is reached; where the mine stands is written; then
    its next line in the chain."""
    results = RESULTS if results is None else Path(results)
    results.parent.mkdir(parents=True, exist_ok=True)
    seats = panel(state, results.parent / "mine_seats.json") if seats is None else list(seats)
    say(f"{time.strftime('%H:%M:%S')} the panel has {len(seats)} seats")
    began, done = time.monotonic(), []
    while not done or (time.monotonic() - began < seconds and done[-1]["kind"] != "limit"):
        done.append(one_reading(seats, cap, results, best_path, say))
    text = said_where(lines(results), best_file.read(best_path), seats)
    (results.parent / "MINE.md").write_text("# The mine: configurations read against the current best\n\n" + text + "\n", encoding="utf-8")
    say(text)
    if steps is not None:
        goes_on(steps, seconds, cap, any(row["kind"] == "won" for row in done), at_limit=done[-1]["kind"] == "limit")
    return done


if __name__ == "__main__":
    main(float(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else CAP)
