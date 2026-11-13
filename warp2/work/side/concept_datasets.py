# WARP2/warp2/work/side/concept_datasets.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/concept_datasets.py
#  Used by   : warp2/work/side/concept_datasets_step.py (its own side step,
#              in the web lane), warp2/work/side/tests/test_concept_datasets.py.
#  Uses      : warp2/ask/concept_worth.py (the report), warp2/train/
#              dataset_curator.py (DatasetCurator — the dataset generation
#              system); (stdlib) json, time.
#  Description:
#    A concept pair that has not learned gets a whole dataset, not a few
#    references: after the picture concepts are measured, the concepts the
#    report says did not beat chance (or are named on every picture) are
#    asked of the dataset generation system, at most PER_TURN a turn, each no
#    more often than ASK_EVERY and at most TIMES times (each time asking for
#    more pictures than the last); what it builds is put in as the concept's
#    references, which its lessons teach — every picture first through the
#    picture head, so the concept learns the true picture (Eye.lesson). What
#    was asked is kept in state/reports/concept_datasets.json.
#  User intention (Andrew, 2026-10-28): "look into wiring the dataset
#    generation system to this part of the eye as well as the normal concept
#    pairs"; "go on and do so". Plan: design/plans/
#    DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md, step 3. BUILD_LOG 863.
#  Intention (BUILD_LOG 868): the measuring step no longer chooses (Codex 864/
#    867: a self-test only measures and stores). The concepts are chosen by
#    thin(): how few usable pictures each concept pair has to learn from —
#    the training data's own size, read without any measurement.
#  Intention (BUILD_LOG 871, Muse-766): inventory() names the pictures each
#    concept was counted on, so the step's receipt carries the selector's
#    own inputs and the choice can be checked without anyone's word.
# ============================================================================
"""Concepts that have not learned get whole datasets from the dataset generation system."""
from __future__ import annotations

import json
import time
from pathlib import Path

# Intention: how many concepts are asked for in one turn (each ask searches the hub and the web).
PER_TURN = 2
# Intention: the least time between two asks for one concept, and how many times one concept is asked for in all.
ASK_EVERY = 24 * 3600.0
TIMES = 3
# Intention: pictures asked for the first time; each later time asks for this many more.
FIRST = 15
# Intention: where what was asked is kept, under state/.
KEPT = Path("reports") / "concept_datasets.json"


class ConceptDatasets:
    """Intention: the concepts that have not learned, each given a dataset by the dataset generation system."""

    def __init__(self, root: Path, state: Path, curator=None) -> None:
        """Intention: the curator (passed in by tests) and the record of what was asked."""
        self.root, self.state = Path(root), Path(state)
        self._curator = curator

    def curator(self):
        """Intention: the dataset generation system, made when first needed."""
        if self._curator is None:
            from warp2.train.dataset_curator import DatasetCurator
            self._curator = DatasetCurator(self.root, self.state)
        return self._curator

    def weak(self) -> list:
        """Intention: the concepts the last report says have not learned (did not beat chance, or named on every
        picture), named on more than one picture, those named on most first."""
        from warp2.ask.concept_worth import REPORT
        try:
            concepts = json.loads((self.state / REPORT).read_text(encoding="utf-8")).get("concepts") or {}
        except (OSError, ValueError):
            return []
        out = [(n, c) for n, c in concepts.items()
               if int(c.get("named", 0)) > 1 and (not c.get("learned") or c.get("everywhere"))]
        return [n for n, _ in sorted(out, key=lambda nc: (-int(nc[1].get("named", 0)), nc[0]))]

    @staticmethod
    def inventory(references: list) -> dict:
        """Intention (BUILD_LOG 871): which usable pictures each concept is named on, by picture id (its path when
        it has none) — pure inventory, the input thin() chooses by, so a receipt can show it."""
        from warp2.ask.concept_worth import named_on
        pictures: dict = {}
        for index, reference in enumerate(references):
            key = str(reference.get("id") or reference.get("path") or f"#{index}")
            for name in named_on(reference):
                pictures.setdefault(name, []).append(key)
        return {name: sorted(keys) for name, keys in pictures.items()}

    @staticmethod
    def thin(references: list, known=None) -> list:
        """Intention: every concept named on more than one usable picture, those with the fewest pictures first —
        chosen by how much each pair has to learn from, never by what a measurement said of it.

        Intention (BUILD_LOG 932): AND ONLY A CONCEPT THE EYE HAS A PAIR FOR, when `known` (the Eye's concept names)
        is given — measured 2026-10-29: the step fed whole datasets to "alike if" and "alike true", caption pieces
        that passed `a_name`, because the fewest pictures are always the junk names'. A name the Eye does not hold is
        not a concept pair to feed; it stays a tag on its pictures.
        """
        counts = {n: len(keys) for n, keys in ConceptDatasets.inventory(references).items()
                  if ConceptDatasets.a_name(n) and (not known or n in known)}
        return [n for n, _ in sorted(((n, c) for n, c in counts.items() if c > 1), key=lambda nc: (nc[1], nc[0]))]

    @staticmethod
    def a_name(name: str) -> bool:
        """Intention (BUILD_LOG 886): a name worth a dataset — words of letters, at least one of three letters or more
        (measured: thin() was asking for "aa" and "af", caption pieces, ahead of real concepts)."""
        words = str(name).replace("-", " ").split()
        return bool(words) and all(w.isalpha() for w in words) and any(len(w) >= 3 for w in words)

    def due(self, now: float | None = None, names: list | None = None) -> list:
        """Intention: the concepts to ask for now (names given, or the weak ones) — not asked within ASK_EVERY,
        asked fewer than TIMES times; the least asked first."""
        now = time.time() if now is None else float(now)
        kept = self._kept()
        chosen = self.weak() if names is None else list(names)
        chosen = sorted(chosen, key=lambda n: int(kept.get(n, {}).get("times", 0)))
        ready = [n for n in chosen if int(kept.get(n, {}).get("times", 0)) < TIMES
                 and now - float(kept.get(n, {}).get("at", 0.0)) >= ASK_EVERY]
        return ready[:PER_TURN]

    def feed(self, now: float | None = None, names: list | None = None) -> list:
        """Intention: each concept due given its dataset, put in as its references; what each got."""
        now = time.time() if now is None else float(now)
        kept, said = self._kept(), []
        for name in self.due(now, names):
            times = int(kept.get(name, {}).get("times", 0))
            got, error = 0, ""
            try:
                for manifest in self.curator().discover_and_create_needed([name], min_samples=FIRST * (times + 1)):
                    samples = list(manifest.get("train_samples") or []) + list(manifest.get("test_samples") or [])
                    got += int(self.curator().ingest_into_visual_learning(samples, name) or 0)
                    if samples:
                        from warp2.tags.media.door import media_door_of, media_home
                        media_door_of(media_home(self.state)).keep_dataset(
                            f"concept_{name}_{times + 1}", name, "picture", samples
                        )
            except Exception as failed:  # noqa: BLE001 — one concept's asking never stops the others
                error = f"{type(failed).__name__}: {failed}"
            kept[name] = {"times": times + 1, "at": now, "got": int(kept.get(name, {}).get("got", 0)) + got}
            said.append({"concept": name, "pictures": got, **({"error": error} if error else {})})
        if said:
            from warp2.record.kept_file import write_kept
            write_kept(self.state / KEPT, kept, indent=1, sort_keys=True)
        return said

    def _kept(self) -> dict:
        """Intention: what was asked for each concept before (no file: nothing; an unreadable file stops the step)."""
        from warp2.record.kept_file import read_kept
        return read_kept(self.state / KEPT, dict)
