# WARP3/warp2/refine/refinery.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/refinery.py
#  Used by   : warp2/work/side/refine.py (RefineStep), warp2/refine/__init__.py.
#  Uses      : warp2/refine/{sources,merge,groups,proxy,value,curve,ledger,
#              block,rows,built}.py (built — a dataset made from examples
#              when none can be pulled); warp2/store/store.py (the result goes into the
#              KG); stdlib random.
#  Description:
#    One refinement, end to end: rows from their sources crossed into one pool
#    without repeats; grouped; each group weighed by a fresh learner against
#    chance; helping groups kept and weighted, groups that make no difference
#    compressed, groups that train the wrong way removed; the level the block
#    trains to measured, and compared with a random block of the same size —
#    which is how the refinement proves it did something, and what the ledger
#    learns the refinery's own settings from.
#    A hub dataset is read a page at a time for as long as each page still
#    teaches the learner something new — the data's own need sets how much.
#    Each page's rows are added to the counts so far, never the whole pool
#    fitted again (`_Reading`; fix 6.5).
#  User intention (Andrew, 2026-09-23): see warp2/refine/__init__.py.
# ============================================================================
from __future__ import annotations

import random

from warp2.refine.block import BlockFiles
from warp2.refine.curve import LearningCurve
from warp2.refine.groups import group
from warp2.refine.ledger import Ledger
from warp2.refine.merge import Merge
from warp2.refine.proxy import NgramLearner
from warp2.refine.rows import text_of
from warp2.refine.sources import Sources
from warp2.refine.value import GroupValue, held_out
from warp2.record.swallowed import noted


class Refinery:
    """Find, cross, weigh, keep, compress, remove — and learn how to do it better."""

    def __init__(self, state_dir, store=None, get=None) -> None:
        """Intention: keep the state folder and store, and set up the row sources and the run ledger."""
        self.state_dir = state_dir
        self.store = store
        self.sources = Sources(state_dir, get=get)
        self.ledger = Ledger(state_dir)

    # -- where the rows come from -------------------------------------------

    @staticmethod
    def gather(pools: list) -> Merge:
        """Intention: every source's rows into one pool, repeats joined."""
        merged = Merge()
        for rows in pools:
            merged.add(rows)
        return merged

    def from_hub(self, words: str, modality: str = "", datasets: int = 0) -> dict:
        """Refine what the hub has for these words in one modality ("" for any) — one refined skill.

        Intention: EVERY MODALITY, ONE AT A TIME. Each (words, modality) is its
        own refined dataset, so a turn reads one and hands control back, and
        the modalities of one subject are crossed afterwards the way skills
        are (warp2/refine/combine.py). Each dataset is read while it still
        teaches; the search stops when a whole dataset teaches nothing new.
        `datasets` > 0 reads only that many of the search's answers. WHERE
        THE HUB HAS NO PICTURES for the words, pictures are made
        (Sources.curated).
        """
        merged = Merge()
        learner = NgramLearner(self.ledger.choose("hub")["order"])
        names = self.sources.hub_names(words, modality)
        for name in names[:datasets] if datasets else names:
            if not self._read(name, merged, learner):
                break
        # Intention: NOTHING TO PULL, SO ONE IS BUILT (Andrew, 2026-09-25):
        # from every example the warp can find, in any modality — pictures
        # are made for pictures there (warp2/refine/built.py).
        if not merged.rows:
            return self.build(words, modality)
        return self.refine(f"hub:{words}|{modality or 'any'}", merged)

    def build(self, topic: str, modality: str = "") -> dict:
        """A dataset built from every example found for a topic, refined like any other, its kept rows put in the training web.

        Intention: THE SAME REFINEMENT AS A PULLED DATASET — grouped, weighed,
        and proven against a random block of its size. Research is asked for
        more examples whether or not any were found; with none, nothing is
        refined and the need is what is left behind.
        """
        from warp2.refine.block import BlockFiles
        from warp2.refine.built import Built, name_of
        built = Built(self.state_dir, self.store, self.sources)
        rows = built.gather(topic, modality)
        built.ask_for_more(topic, modality)
        found = built.found(rows)
        name = name_of(topic, modality)
        if not rows:
            built.made(topic, modality, 0)
            return {"name": name, "rows": 0, "kept": 0, "cold": 0, "removed": 0, "gain": 0.0,
                    "written": False, "built": {"examples": 0, "into_web": 0,
                                                "why": "no examples found yet; research asked for some"}}
        merged = Merge()
        merged.add(rows)
        manifest = self.refine(name, merged)
        # Intention: EVERY EXAMPLE FOUND GOES INTO THE WEB, weighted by what the
        # refinement made of it — a kept row by its group's weight, the rest by
        # how much it is about the topic. The web holds the examples; the
        # refined block decides what a round trains on.
        weights = BlockFiles(self.state_dir, name).weights()
        into_web = built.into_web(topic, modality, [dict(r, weight=weights.get(r["id"], r.get("on_topic") or 0.0),
                                                         kept=r["id"] in weights) for r in rows])
        built.made(topic, modality, found)
        manifest["built"] = {"examples": found, "into_web": into_web}
        return manifest

    def _read(self, name: str, merged: Merge, learner) -> bool:
        """Read one dataset page by page; whether it taught anything new at all.

        Intention: THE SAME HELD-OUT ROWS judge the pool before and after each
        page, so the page is measured and not the test.
        Intention (2026-10-09, fix 6.5, check E7): A PAGE IS ADDED, NOT THE
        POOL FITTED AGAIN. Each page fitted the whole pool twice, so the work
        grew with the square of the pages (over 40 minutes in one test). Now
        the counts so far are kept (`_Reading`), a page's new rows are added
        to them, and the held-out rows are scored before and after, over the
        same vocabulary — the same measure, the same place to stop.
        """
        reading = _Reading(merged, learner)
        page, taught = 0, False
        while True:
            rows = self.sources.hub_page(name, page)
            if not rows:
                return taught or page == 0 and not reading.trained
            train, test = reading.take(rows)
            # Intention: a page that added nothing new ends this dataset.
            if not train:
                return taught
            if reading.trained and reading.test:
                before = reading.score()
                reading.add(train)
                if reading.score() <= before:
                    return taught
            else:
                reading.add(train)
            taught = True
            page += 1

    def from_work(self, skill: str = "gate_compliance") -> dict:
        """Intention: the warp's own verified work, any local datasets, and every graded answer any model gave, crossed and refined."""
        merged = self.gather([self.sources.work(skill), self.sources.local(), self.sources.outputs()])
        return self.refine(f"work:{skill}", merged)

    # -- the refinement -----------------------------------------------------

    def refine(self, name: str, merged: Merge) -> dict:
        """Weigh the pool's groups, write the block, measure it against a random block, and record the run."""
        kind = name.split(":", 1)[0]
        settings = self.ledger.choose(kind)
        pool = merged.pool()
        # Intention: EVERY MODALITY READ (warp2/refine/modality.py): each row's
        # numbers and media become features the learner reads with its text;
        # what no reader exists for yet is counted, and asked for.
        from warp2.refine.modality import Readers
        readers = Readers(self.state_dir)
        for row in pool:
            if row.get("media") or row.get("numbers"):
                row["features"] = readers.tokens(row)
        missing = dict(readers.missing)
        learner = NgramLearner(settings["order"]).over(text_of(r) for r in pool)
        groups = group(pool, settings["offset"])
        weighed = GroupValue(learner, settings["z"]).weigh(groups)
        kept, cold, removed = self._sort(groups, weighed)
        test = [text_of(r) for r in pool if held_out(r)]
        curve = LearningCurve(learner).of([text_of(r) for r in kept], [r["weight"] for r in kept], test) \
            if kept and test else {"points": [], "level": 0.0, "next_doubling": 0.0}
        chance = self._random_level(learner, pool, len(kept), test)
        gain = round(curve["level"] - chance, 6) if kept else 0.0
        web = {"groups": {key: {"rows": [r["id"] for r in rows],
                                # Intention: which files a group's rows are
                                # about, so a benchmark job on a file can be
                                # traced to the groups that teach it.
                                "artifacts": sorted({str((r.get("example") or {}).get("artifact"))
                                                     for r in rows if (r.get("example") or {}).get("artifact")}),
                                "verdict": weighed["groups"].get(key, {}).get("verdict", "held_out_only"),
                                "value": weighed["groups"].get(key, {}).get("value", 0.0)}
                          for key, rows in groups.items()},
               "sources": {r["id"]: r["sources"] for r in pool}}
        manifest = {"name": name, "settings": settings, "merged": merged.said, "rows": len(pool),
                    "groups": len(groups), "kept": len(kept), "cold": len(cold), "removed": len(removed),
                    "base": weighed["base"], "noise": weighed["noise"], "held_out": weighed.get("held_out", 0),
                    "expected": curve, "random_block_level": chance, "gain": gain,
                    # Intention: AND AGAINST EVERYTHING. A block that beats a
                    # random one of its size can still teach less than all the
                    # rows together; then the rows that made no difference are
                    # trained on too, and only what harms is left out.
                    "whole_level": weighed["base"], "missing": missing,
                    "modalities": sorted({m["kind"] for r in pool for m in r.get("media") or []} |
                                         ({"tabular"} if any(r.get("numbers") for r in pool) else set()) |
                                         ({"text"} if any(r.get("input") or r.get("targets") for r in pool) else set())),
                    "block_is_enough": bool(kept) and curve["level"] >= weighed["base"]}
        # Intention: THE BEST PROVEN BLOCK STAYS until something better, or new
        # data, replaces it. The ledger tries other settings on purpose; a run
        # that tried and did worse on the same rows must not overwrite the
        # block training reads (warp2/train/runner.py `refined`).
        import hashlib
        manifest["pool"] = hashlib.sha256("".join(sorted(r["id"] for r in pool)).encode()).hexdigest()[:16]
        files = BlockFiles(self.state_dir, name)
        live = files.manifest()
        if live.get("pool") != manifest["pool"] or gain >= float(live.get("gain") or 0.0):
            files.write(kept, cold, removed, web, manifest)
            manifest["written"] = True
        else:
            manifest["written"] = False
        self.ledger.write({"name": name, "kind": kind, "settings": settings, "gain": gain, "rows": len(pool),
                           "kept": len(kept), "level": curve["level"]})
        self._into_kg(name, manifest)
        self._ask_for(missing)
        return manifest

    def _ask_for(self, missing: dict) -> None:
        """Intention: A KIND WITH NO READER IS A NEED — raised in the KG, so research looks for how to read it and the refinery's wants go and find data about it."""
        if self.store is None:
            return
        from warp2.research.need import Needs
        for kind in sorted(missing):
            if kind.endswith("_unreadable"):
                continue
            try:
                Needs(self.store).raise_need(f"modality:{kind}",
                                             f"How can {kind} data be turned into features a small learner can train on?",
                                             seed="the dataset refinery found data it could not read")
            except Exception as exc:
                noted("warp2/refine/refinery.py:Refinery._ask_for", exc)

    @staticmethod
    def _sort(groups: dict, weighed: dict) -> tuple:
        """(kept rows with weights, cold rows with scores, removed ids with scores).

        Intention: A HELPING GROUP'S WEIGHT IS WHAT IT IS WORTH A ROW, against
        the average helping group — so the mean weight of the block is one, the
        same rule every training weight in the tree keeps (warp2/train/weights.py).
        """
        verdicts = weighed.get("groups", {})
        helping = {k: v for k, v in verdicts.items() if v["verdict"] == "helps" and v["rows"]}
        per_row = {k: v["value"] / v["rows"] for k, v in helping.items()}
        mean = (sum(per_row[k] * helping[k]["rows"] for k in helping) /
                max(1, sum(v["rows"] for v in helping.values()))) if helping else 1.0
        kept, cold, removed = [], [], []
        for key, rows in groups.items():
            found = verdicts.get(key)
            for row in rows:
                # Intention: the rows every verdict was measured on are kept
                # too — compressed with the rest, marked, never trained on.
                if held_out(row):
                    cold.append(dict(row, group=key, value=(found or {}).get("value", 0.0), held_out=True))
                    continue
                if found and found["verdict"] == "helps":
                    kept.append(dict(row, group=key, weight=round(per_row[key] / mean, 4) if mean else 1.0))
                elif found and found["verdict"] == "harms":
                    removed.append({"id": row["id"], "group": key, "value": found["value"],
                                    "sources": row["sources"]})
                else:
                    cold.append(dict(row, group=key, value=(found or {}).get("value", 0.0)))
        return kept, cold, removed

    @staticmethod
    def _random_level(learner, pool: list, size: int, test: list) -> float:
        """Intention: THE PLACEBO — the level a random block of the same size reaches, fixed seed."""
        train = [r for r in pool if not held_out(r)]
        if not size or not train or not test:
            return 0.0
        picked = random.Random(len(pool)).sample(train, min(size, len(train)))
        return round(learner.score(learner.fit([text_of(r) for r in picked]), test), 6)

    def _into_kg(self, name: str, manifest: dict) -> None:
        """Intention: the refinement is a fact about the dataset, in the KG with everything else."""
        if self.store is None:
            return
        subject = f"dataset:{name}"
        for attr in ("rows", "kept", "cold", "removed", "gain"):
            self.store.assert_fact(subject, "has", attr=attr, value=manifest[attr])
        self.store.assert_fact(subject, "has", attr="expected_level", value=manifest["expected"]["level"])


class _Reading:
    """One dataset's reading: the counts of the rows trained so far, the held-out rows, and the vocabulary they share.

    Intention (2026-10-09, fix 6.5): the pool is counted once, then each page
    only adds its own new rows (warp2/refine/proxy.py Counts.add), so reading
    a dataset costs the rows read, not the rows read times the pages.
    """

    def __init__(self, merged: Merge, learner) -> None:
        """Intention: start from what the pool already holds (earlier datasets of this search)."""
        from warp2.refine.proxy import words
        self.merged, self.learner, self._words = merged, learner, words
        pool = merged.pool()
        self.seen = {r["id"] for r in pool}
        train = [text_of(r) for r in pool if not held_out(r)]
        self.test = [text_of(r) for r in pool if held_out(r)]
        self.trained = len(train)
        self.counts = learner.fit(train)
        self.vocab = set()
        for text in train + self.test:
            self.vocab.update(words(text))

    def take(self, rows: list) -> tuple:
        """The page's rows into the pool; (its new rows to train on, its new held-out rows), as texts.

        Intention: a row that repeats one already in the pool joins it
        (warp2/refine/merge.py) and is not new; the held-out rows join the
        test and every new word joins the vocabulary at once, so the score
        before and after the page is over the same words.
        """
        self.merged.add(rows)
        fresh = []
        for row in rows:
            key = row.get("id")
            if key in self.merged.rows and key not in self.seen:
                self.seen.add(key)
                fresh.append(self.merged.rows[key])
        train = [text_of(r) for r in fresh if not held_out(r)]
        test = [text_of(r) for r in fresh if held_out(r)]
        self.test += test
        for text in train + test:
            self.vocab.update(self._words(text))
        self.learner.vocab_size = len(self.vocab)
        return train, test

    def add(self, train: list) -> None:
        """Intention: the page's training rows counted in."""
        for text in train:
            self.counts.add(text)
        self.trained += len(train)

    def score(self) -> float:
        """Intention: how well the counts so far predict the held-out rows."""
        return self.learner.score(self.counts, self.test)
