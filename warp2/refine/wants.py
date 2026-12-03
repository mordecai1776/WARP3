# WARP3/warp2/refine/wants.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/wants.py
#  Used by   : warp2/work/side/refine.py (RefineStep — the next thing to learn).
#  Uses      : warp2/research/need.py (Needs — what the warp has said it does
#              not know), warp2/train/bible.py (every skill it practises),
#              warp2/refine/recipe.py (which parts of the training path still
#              fail), warp2/refine/block.py and ledger.py (what has been
#              refined, and whether it is still teaching), the Blender projects'
#              random training (`wanted` — what they look for),
#              warp2/capability/notes.py (how the Eye does at each model task); stdlib json, re.
#  Description:
#    What to learn next, found — not listed. Every turn the candidates are
#    gathered from everything the warp knows it lacks: what Andrew asked for,
#    its open research needs, the skills it practises, the files its training
#    path still fails on, and topics whose learning curve was still rising
#    the last time they were read. Each carries a weight — how much it is
#    needed, times how new it still is — and the heaviest is next. Nothing
#    is ever finished for good: a topic comes round again, less often the more
#    it has been read and the less it still teaches.
#  User intention (Andrew, 2026-09-23): "it should be constantly looking for new
#    things to learn".
# ============================================================================
from __future__ import annotations

import json
import re

# Intention: a word may start with a digit when it has a letter in it —
# "3d" names a whole kind of dataset and was being dropped (2026-09-24).
_WORD = re.compile(r"[A-Za-z0-9]*[A-Za-z][A-Za-z0-9_]*")
# Intention: words that say nothing about WHAT to learn, so a topic is its
# subject and not its grammar.
_EMPTY = {"what", "which", "how", "does", "the", "and", "for", "with", "that", "this", "from", "into",
          "should", "would", "could", "about", "there", "their", "they", "have", "been", "when",
          "where", "why", "are", "was", "its", "not", "any", "can", "all", "use", "used", "using",
          "intention", "write", "make"}


def topic_of(text: str, most: int = 6) -> str:
    """Intention: a sentence as the few words that name its subject, in order, each once."""
    seen, out = set(), []
    for word in _WORD.findall(str(text or "").replace("_", " ")):
        low = word.lower()
        if low in _EMPTY or low in seen or (len(low) < 3 and not any(ch.isdigit() for ch in low)):
            continue
        seen.add(low)
        out.append(low)
        if len(out) >= most:
            break
    return " ".join(out)


class Wants:
    """The candidates to learn, weighed, and the next one."""

    def __init__(self, state_dir, store=None) -> None:
        """Intention: keep the state folder and the optional store the candidates are read from."""
        from pathlib import Path
        self.state_dir = Path(state_dir)
        self.store = store

    def asked(self) -> list:
        """Intention: what Andrew listed — the heaviest need there is."""
        try:
            listed = json.loads((self.state_dir / "refine" / "wanted.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            listed = []
        return [(str(t), 1.0, "asked for") for t in listed if str(t).strip()]

    def needs(self) -> list:
        """Intention: every open research need — a thing the warp has said it does not know."""
        if self.store is None:
            return []
        from warp2.research.need import Needs
        out = []
        for need in Needs(self.store).open_needs():
            words = topic_of(need.get("question") or need.get("about"))
            if words:
                out.append((words, 1.0 / (1.0 + int(need.get("attempts") or 0)), "an open need"))
        return out

    def skills(self) -> list:
        """Every skill it practises, as what a dataset of it would be called.

        Intention: A SKILL IS SEARCHED BY ITS NAME IN ITS LANGUAGE. Tried on
        the bible 2026-09-23: its intentions ("give built part caller remove")
        are sentences for a model, not words a dataset is named by; "python
        repair" and "python testing" are.
        """
        from warp2.train import bible
        return [(topic_of(f"python {skill.name}"), 0.5, f"the skill {skill.name}")
                for skill in bible.every() if topic_of(skill.name)]

    def projects(self) -> list:
        """What each Blender project says it looks for online.

        Intention: Andrew, 2026-09-24 — "those projects should also look for
        datasets and be able to make their own like elsewhere." Each project's
        random training states its `wanted` topics; they are candidates like
        any other and grow less often read as they are read.
        """
        from projects.image_video_to_blender.random_training import RandomTraining
        from projects.photogrammetry_to_blender_adoption.random_materials import RandomMaterials
        # Intention: WEIGHED BY WHAT IT WOULD ADD (Andrew, 2026-09-24: "it
        # should be trying to add capability"). The need is how much the Eye
        # still gets wrong in that project's own random training — its last
        # turn's right-before share, read from the log — so the project where
        # it is weakest is searched for first, and a project it has mastered
        # asks for little. Never measured is the whole need.
        out = []
        for kind in (RandomTraining, RandomMaterials):
            missing = self._still_wrong(kind.name)
            out += [(topic_of(topic), 0.5 + 0.5 * missing, f"the project {kind.name} wants it "
                     f"(the Eye still gets {round(100 * missing)}% of it wrong)")
                    for topic in kind.wanted if topic_of(topic)]
        return out

    def model_tasks(self) -> list:
        """Every task models are trained for, weighed by how far the Eye still is from doing it.

        Intention: Andrew, 2026-09-24 — "look for anything a model has been
        trained to do and try to get the eye to do it". The list is the one
        the capability step last read from the hub (state/capability/
        tasks.json); a task never tried is the whole need, one the Eye does
        well asks for little.
        """
        try:
            tasks = json.loads((self.state_dir / "capability" / "tasks.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        from warp2.capability.notes import TaskNotes
        notes = TaskNotes(self.state_dir)
        out = []
        for task in tasks:
            best = notes.summary(task["id"]).get("best_over_guessing")
            gap = 1.0 if best is None else max(0.0, 1.0 - max(0.0, float(best)))
            words = topic_of(task.get("label") or task["id"])
            if words:
                out.append((words, 0.5 + 0.5 * gap, f"models are trained for {task['id']}"))
        return out

    def _still_wrong(self, project: str) -> float:
        """Intention: 1 − the Eye's latest right-before share in a Blender project's random training; 1.0 unmeasured."""
        log = self.state_dir / "visual_learning" / "blender_random.jsonl"
        try:
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError):
            return 1.0
        mine = [r for r in rows if r.get("project") == project and r.get("right_before")]
        if not mine:
            return 1.0
        shares = list(mine[-1]["right_before"].values())
        return round(1.0 - sum(shares) / len(shares), 6)

    def weak_spots(self, skill: str = "gate_compliance") -> list:
        """Intention: the files the training path still fails on, weighted by how much of them fails."""
        from warp2.refine.recipe import Recipe
        recipe = Recipe(self.state_dir, skill)
        web = recipe._web().get("groups", {})
        out = []
        for runs in recipe.data.get("models", {}).values():
            if not runs:
                continue
            for group, passed in runs[-1].get("groups", {}).items():
                for artifact in web.get(group, {}).get("artifacts", []):
                    words = topic_of(artifact.rsplit("/", 1)[-1].replace(".py", "") + " python")
                    out.append((words, 1.0 - float(passed), f"{artifact} still fails"))
        return out

    def still_rising(self) -> list:
        """Intention: hub topics whose curve was still going up — more of them will still teach."""
        from warp2.refine.block import BlockFiles
        out = []
        home = self.state_dir / "refine"
        for manifest in sorted(home.glob("hub_*/manifest.json")) if home.is_dir() else []:
            try:
                made = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            rise = float((made.get("expected") or {}).get("next_doubling") or 0.0)
            if rise > float(made.get("noise") or 0.0):
                out.append((str(made["name"]).split(":", 1)[-1].split("|", 1)[0], min(1.0, rise), "still teaching"))
        return out

    def times_read(self) -> dict:
        """Intention: how often each topic has been refined, from the refinery's own record."""
        from warp2.refine.ledger import Ledger
        counts: dict = {}
        for run in Ledger(self.state_dir).runs():
            name = str(run.get("name", ""))
            # Intention (2026-10-09, fix 5.6, R4): a dataset built from the
            # warp's own examples is a read of the topic too — only "hub:" runs
            # were counted, so a built topic never got lighter and was refined
            # every 27 minutes for 10 hours, in every modality.
            if name.startswith(("hub:", "built:")):
                topic = name.split(":", 1)[1].split("|", 1)[0]
                counts[topic] = counts.get(topic, 0) + 1
        return counts

    def ranked(self) -> list:
        """Every candidate as {topic, weight, why}, heaviest first.

        Intention: WEIGHT = NEED × NEWNESS. The same topic from several places
        adds its needs together; newness is 1 / (1 + times read), so nothing
        is ever dropped, only read less often as it is read more.
        """
        read = self.times_read()
        found: dict = {}
        # Intention: on a tie, the source listed first wins — what Andrew
        # asked for is first, so it is never out-ranked by an equal weight.
        for place, source in enumerate((self.asked, self.needs, self.skills, self.projects,
                                        self.model_tasks, self.weak_spots, self.still_rising)):
            try:
                rows = source()
            except Exception:
                rows = []
            for topic, need, why in rows:
                cell = found.setdefault(topic, {"topic": topic, "need": 0.0, "why": [], "first": place})
                cell["need"] += float(need)
                if why not in cell["why"]:
                    cell["why"].append(why)
        for cell in found.values():
            cell["weight"] = round(cell["need"] / (1.0 + read.get(cell["topic"], 0)), 6)
        return sorted(found.values(), key=lambda c: (-c["weight"], c["first"], c["topic"]))

    def next(self) -> dict:
        """Intention: the one to learn now; {} only when the warp knows of nothing it lacks."""
        ranked = self.ranked()
        return ranked[0] if ranked else {}
