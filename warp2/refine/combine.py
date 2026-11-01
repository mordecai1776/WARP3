# WARP2/warp2/refine/combine.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/combine.py
#  Used by   : warp2/work/side/refine.py (one combining step a turn, after the
#              refining), warp2/train/runner.py (an accepted combination that
#              holds the warp's own work adds the other skills' rows).
#  Uses      : warp2/refine/{block,proxy,rows,merge,value}.py; stdlib gzip,
#              json, math, pathlib.
#  Description:
#    Combining skills in one model, worked up to the same way datasets are
#    learned. Each refined dataset is a skill with its own held-out rows. A
#    combination is tried by training the fresh learner on the skills mixed,
#    each at its weight, and scoring every skill on its OWN held-out rows
#    against that skill learned alone. A combination is accepted only if no
#    skill in it gets worse by more than its noise — a skill that drags
#    another down "trains in the wrong way" for it. It works up one skill at a
#    time from the best accepted combination, and a skill that lost ground in
#    the mix weighs more the next time, the way a failing group does.
#  User intention (Andrew, 2026-09-23): "it should also try to work up to
#    combining skills in one model in the same way it learns the datasets."
#    Mixing weights set by how each domain fares is DoReMi's idea (arXiv
#    2305.10429); accepting only mixes that do not hurt any part is the
#    refinery's own rule, one level up.
# ============================================================================
from __future__ import annotations

import gzip
import json
from pathlib import Path

from warp2.refine.block import BlockFiles
from warp2.refine.proxy import NgramLearner
from warp2.refine.rows import text_of

# Intention: the same "sure" as every verdict in the refinery.
Z = 1.96


class Skill:
    """One refined dataset as a skill: its rows to train on, its rows to be judged by, its noise."""

    def __init__(self, state_dir, name: str) -> None:
        """Intention: load one refined dataset's rows into train and held-out test, and its noise level."""
        self.name = str(name)
        files = BlockFiles(state_dir, name)
        self.manifest = files.manifest()
        self.train, self.test = [], []
        for row in _lines(files.home / "block.jsonl"):
            self.train.append(row)
        for row in _gz_lines(files.home / "cold.jsonl.gz"):
            (self.test if row.get("held_out") else self.train).append(dict(row, weight=row.get("weight", 1.0)))
        self.noise = float(self.manifest.get("noise") or 0.0)

    def ready(self) -> bool:
        """Intention: a skill can be combined once it has rows to learn and rows to be judged by."""
        return bool(self.train and self.test)


def _lines(path: Path) -> list:
    """Intention: a jsonl file's rows; [] when it is not there."""
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def _gz_lines(path: Path) -> list:
    """Intention: a compressed jsonl file's rows; [] when it is not there."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]
    except (OSError, ValueError):
        return []


class Combiner:
    """Works up combinations of skills, one skill at a time, keeping only what does not hurt."""

    def __init__(self, state_dir, order: int = 2) -> None:
        """Intention: keep the state folder, the n-gram order, and the file combinations are kept in."""
        self.state_dir = Path(state_dir)
        self.order = int(order)
        self.path = self.state_dir / "refine" / "combos.jsonl"

    def skills(self) -> dict:
        """Intention: every refined dataset that can be a skill, by name."""
        home = self.state_dir / "refine"
        out = {}
        for manifest in sorted(home.glob("*/manifest.json")) if home.is_dir() else []:
            try:
                name = json.loads(manifest.read_text(encoding="utf-8"))["name"]
            except (OSError, ValueError, KeyError):
                continue
            if str(name).startswith("combo:"):
                continue
            skill = Skill(self.state_dir, name)
            if skill.ready():
                out[name] = skill
        return out

    def record(self) -> list:
        """Intention: every combination tried, in order."""
        return _lines(self.path)

    def accepted(self) -> dict:
        """The biggest accepted combination so far, the most recent among equals; {} before any."""
        best = {}
        for tried in self.record():
            if tried.get("accepted") and len(tried["skills"]) >= len(best.get("skills", [])):
                best = tried
        return best

    def trial(self, skills: dict, weights: dict) -> dict:
        """Each skill judged on its own held-out rows, learned alone and learned in the mix.

        Intention: ONE VOCABULARY for every score in the trial, over every
        skill's rows, so alone and mixed are measured on the same scale.
        """
        learner = NgramLearner(self.order).over(text_of(r) for s in skills.values() for r in s.train + s.test)
        mixed_texts, mixed_weights = [], []
        # Intention: EACH SKILL'S SHARE IS ITS WEIGHT, NOT ITS SIZE. A skill of
        # three thousand rows would drown one of fifty; every skill's rows are
        # scaled so its total weight is its weight times the smallest skill's
        # size — the proportions DoReMi mixes domains by.
        least = min(len(s.train) for s in skills.values())
        scales = {}
        for name, skill in skills.items():
            total = sum(float(r.get("weight", 1.0)) for r in skill.train) or 1.0
            scales[name] = float(weights.get(name, 1.0)) * least / total
            for row in skill.train:
                mixed_texts.append(text_of(row))
                mixed_weights.append(float(row.get("weight", 1.0)) * scales[name])
        mixed = learner.fit(mixed_texts, mixed_weights)
        out, fine = {}, True
        for name, skill in skills.items():
            test = [text_of(r) for r in skill.test]
            # Intention: ALONE AT THE SAME SHARE it has in the mix, so the
            # difference is what the other skills do to it — not how much of
            # itself it was given.
            alone = learner.score(learner.fit([text_of(r) for r in skill.train],
                                              [float(r.get("weight", 1.0)) * scales[name] for r in skill.train]),
                                  test)
            together = learner.score(mixed, test)
            delta = together - alone
            hurt = delta < -Z * skill.noise
            fine = fine and not hurt
            out[name] = {"alone": round(alone, 6), "mixed": round(together, 6), "delta": round(delta, 6),
                         "hurt": hurt}
        return {"skills": sorted(skills), "weights": weights, "per_skill": out, "accepted": fine,
                "transfer": round(sum(v["delta"] for v in out.values()), 6)}

    @staticmethod
    def reweigh(weights: dict, per_skill: dict, noise: dict) -> dict:
        """The next weights: a skill that lost ground in the mix weighs more, averaging one.

        Intention: THE RECIPE'S RULE, one level up — (1 + how many noises it
        lost by), capped at double, so a skill the others drag down is pulled
        back up and one that held its own keeps its share.
        """
        moved = {}
        for name, weight in weights.items():
            lost = max(0.0, -float(per_skill.get(name, {}).get("delta", 0.0)))
            size = max(1e-9, float(noise.get(name) or 0.0))
            moved[name] = weight * min(2.0, 1.0 + lost / size)
        mean = sum(moved.values()) / len(moved) if moved else 1.0
        return {name: round(w / mean, 4) for name, w in moved.items()}

    def step(self) -> dict:
        """Try one more skill on top of the best accepted combination; keep the best that hurts nothing.

        Intention: WORK UP ONE AT A TIME. With no combination yet, the start
        is the warp's own work if it is refined, else the skill with the most
        rows. Every candidate is tried at the current weights; the one that
        transfers most without hurting any skill is kept; if none can join,
        the weights move toward the skills that lost, so the next try differs.
        """
        skills = self.skills()
        if len(skills) < 2:
            return {"did": "nothing", "why": "fewer than two refined skills"}
        now = self.accepted()
        base = list(now.get("skills") or [])
        if not base:
            base = ["work:gate_compliance"] if "work:gate_compliance" in skills else \
                [max(skills, key=lambda n: len(skills[n].train))]
        weights = dict(now.get("next_weights") or {n: 1.0 for n in base})
        tried = self.record()
        tries: list = []
        for name in sorted(skills):
            if name in base:
                continue
            members = {n: skills[n] for n in base + [name] if n in skills}
            # Intention: A COMBINATION TRIED BEFORE IS TRIED AGAIN AT THE WEIGHTS
            # ITS LAST TRY LEFT — the skill that lost ground then weighs more now.
            before = [t for t in tried if sorted(t.get("skills", [])) == sorted(members)]
            trying = dict(before[-1]["next_weights"]) if before else dict(weights, **{name: 1.0})
            tries.append(self.trial(members, trying))
        if not tries:
            return {"did": "nothing", "why": "every refined skill is already combined", "skills": base}
        good = [t for t in tries if t["accepted"]]
        pick = max(good or tries, key=lambda t: t["transfer"])
        noise = {n: skills[n].noise for n in pick["skills"]}
        pick["next_weights"] = self.reweigh(pick["weights"], pick["per_skill"], noise)
        pick["step"] = len(tried) + 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(pick, sort_keys=True) + "\n")
        return {"did": "combined" if pick["accepted"] else "tried", "skills": pick["skills"],
                "transfer": pick["transfer"], "accepted": pick["accepted"]}

    def rows_for_training(self, skip: str, rows: int) -> list:
        """The other skills' best rows in the accepted combination that holds `skip`, in their shares.

        Intention: THE COMBINATION REACHES THE REAL MODEL only when it holds the
        warp's own work and was accepted — no skill in it hurt another. Each
        other skill lends its most valuable rows, as many as its weight times
        the work's own `rows` — the same shares the trial measured — so the
        mix, not the size of a download, decides how much of the training it is.
        """
        now = self.accepted()
        if skip not in (now.get("skills") or []) or len(now.get("skills") or []) < 2:
            return []
        weights = now.get("next_weights") or now.get("weights") or {}
        home = float(weights.get(skip, 1.0)) or 1.0
        out = []
        for name in now["skills"]:
            if name == skip:
                continue
            share = round(float(weights.get(name, 1.0)) / home * int(rows))
            best = sorted(Skill(self.state_dir, name).train, key=lambda r: -float(r.get("weight", 1.0)))[:share]
            for row in best:
                if row.get("input") and row.get("targets"):
                    out.append({"instruction": row["input"], "response": row["targets"][0], "kind": "skill",
                                "skill": name, "artifact": f"skill:{name}:{row['id']}",
                                "refined_weight": round(float(row.get("weight", 1.0)) * float(weights.get(name, 1.0)), 4)})
        return out
