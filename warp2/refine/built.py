# WARP3/warp2/refine/built.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/built.py
#  Used by   : warp2/refine/refinery.py (Refinery.from_hub — when the hub has
#              nothing for a topic, the dataset is built here; Refinery.
#              rebuild — a built dataset gathered again when new examples have
#              come in), warp2/work/side/refine.py (RefineStep — which built
#              dataset has grown).
#  Uses      : warp2/refine/sources.py (Sources — the warp's own work, local
#              files, pictures made for a topic), warp2/refine/rows.py
#              (row_of, text_of), warp2/research/on_topic.py (how much an
#              example is about the topic — no word list), warp2/research/
#              need.py (Needs — research asked for more examples),
#              warp2/train/training_blocks.py (TrainingBlockIngestor — the
#              training web in the KG), the store; stdlib json, pathlib.
#  Description:
#    A dataset made from examples when none can be pulled. Examples are
#    gathered from everything the warp has: its research in the KG (each
#    finding's question and summary, each concept's definition, each
#    source's title), its own work, local files, and pictures made for the
#    topic. Each is kept by how much it is about the topic. Research is asked
#    for more examples. Every example goes into the training web in the KG,
#    one training block each, written once, weighted by what the refinery
#    made of it. A built
#    dataset remembers how many examples it was made from, so general work
#    that brings new ones makes it be gathered and refined again.
#  User intention (Andrew, 2026-09-25): "in situations where it runs into a
#    place where there is no data on the thing that it wants it should try to
#    pull a dataset and if it cant find one then it should go and try to
#    build one form as many examples as it can find. Those should all try to
#    be updated through general work and they should be stored through the
#    training web in the kg". He chose every source: the KG, its own work,
#    local files, pictures, and a research need for more.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.refine.rows import row_of, text_of
from warp2.record.swallowed import noted

# Intention: the facts in the KG that are an example in themselves — what was
# asked and found, what a concept is, what a source is called.
READABLE = ("summary", "definition", "title")

# Intention: a built dataset's name, beside the hub's "hub:" ones.
BUILT = "built"


def name_of(topic: str, modality: str = "") -> str:
    """Intention: one name per (topic, modality), the same shape as a hub dataset's."""
    return f"{BUILT}:{topic}|{modality or 'any'}"


def about(rows: list, topic: str) -> list:
    """The rows that are about the topic, each with how much, most first.

    Intention: HOW MUCH, NOT WHETHER, AND NO WORD LIST. Each word is weighed
    by how rare it is among the rows themselves and the topic
    (warp2/research/on_topic.py); a row is kept when it carries any of the
    topic's own words, and its share goes with it as its weight to begin with.
    """
    from warp2.research import on_topic
    weight = on_topic.rarity([text_of(r) for r in rows] + [topic])
    kept = []
    for row in rows:
        share = on_topic.share(text_of(row), topic, weight)
        if share > 0.0:
            kept.append(dict(row, on_topic=round(share, 4)))
    return sorted(kept, key=lambda r: -r["on_topic"])


class Built:
    """Datasets made from examples, and what each was made from."""

    def __init__(self, state_dir, store=None, sources=None) -> None:
        """Intention: one record of built datasets per state folder."""
        from warp2.refine.sources import Sources
        self.state_dir = Path(state_dir)
        self.store = store
        self.sources = sources or Sources(self.state_dir)
        self.path = self.state_dir / "refine" / "built.json"

    # -- the record -----------------------------------------------------------

    def record(self) -> dict:
        """Intention: {name: {topic, modality, examples, in_web}} — a torn file is an empty record."""
        try:
            return dict(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return {}

    def _save(self, record: dict) -> None:
        """Intention: the record written whole."""
        from warp2.util import atomic_write_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.path, json.dumps(record, sort_keys=True, indent=1).encode("utf-8"))

    # -- where examples come from ---------------------------------------------

    def from_kg(self, topic: str) -> list:
        """The KG's own examples for a topic, as rows.

        Intention: AS MANY AS THERE ARE. The search is asked for more each time
        the last answer still brought in something about the topic, and stops
        when it brings nothing new, or only examples about something else —
        the KG's own answer sets how far.
        """
        if self.store is None:
            return []
        from warp2.research import on_topic
        query = " OR ".join(sorted(set(on_topic.words(topic))))
        if not query:
            return []
        subjects, limit, rows = set(), 50, {}
        while True:
            try:
                found = self.store.search(query, limit=limit)
            except Exception:
                break
            new = {str(f["subject"]) for f in found} - subjects
            subjects |= new
            added = [row for subject in sorted(new) for row in self._rows_of(subject)]
            for row in about(added, topic):
                rows[row["id"]] = row
            # Intention: A PAGE OF EXAMPLES NONE OF WHICH ARE ABOUT THE TOPIC
            # ends it; a page with no examples in it at all (the training
            # blocks this very dataset wrote, needs, datasets) does not.
            if not new or len(found) < limit or (added and not about(added, topic)):
                break
            limit *= 2
        return list(rows.values())

    def _rows_of(self, subject: str) -> list:
        """Intention: one subject's facts as example rows — a finding as its question and summary, anything else by what it says."""
        facts = {str(f.get("attr") or ""): f.get("value") for f in self.store.current(subject=subject)
                 if f.get("attr")}
        out = []
        if facts.get("summary"):
            out.append(row_of({"question": facts.get("question") or subject, "answer": facts["summary"]},
                              f"kg:{subject}"))
        if facts.get("definition"):
            out.append(row_of({"text": facts.get("name") or subject, "answer": facts["definition"]},
                              f"kg:{subject}"))
        if facts.get("title"):
            out.append(row_of({"text": facts["title"]}, f"kg:{subject}"))
        return [r for r in out if r]

    def gather(self, topic: str, modality: str = "", make: bool = True) -> list:
        """Every example the warp has for a topic, about it most first.

        Intention: THE KG, THE WORK, LOCAL FILES AND PICTURES — every source
        Andrew chose. Pictures are made only for pictures, and only when
        building (`make`): asking whether a dataset has grown must not go and
        make more of them.
        """
        rows = list(self.from_kg(topic))
        rows += about(self.sources.work() + self.sources.local(), topic)
        if make and modality == "image":
            rows += self.sources.curated(topic)
        return rows

    @staticmethod
    def found(rows: list) -> int:
        """Intention: how many examples were FOUND — pictures made for the topic are not counted, so growth means new examples arrived."""
        return sum(1 for r in rows if not any(str(s).startswith("made:") for s in r.get("sources") or []))

    def ask_for_more(self, topic: str, modality: str = "") -> None:
        """Intention: RESEARCH IS ASKED FOR MORE — a need in the KG, so the web lane looks for examples of it."""
        if self.store is None:
            return
        from warp2.research.need import Needs
        kind = f" as {modality}" if modality else ""
        try:
            Needs(self.store).raise_need(f"dataset:{name_of(topic, modality)}",
                                         f"Where can examples of {topic}{kind} be found?",
                                         seed="no dataset could be pulled for it, so one is being built")
        except Exception as exc:
            noted("warp2/refine/built.py:Built.ask_for_more", exc)

    # -- what a built dataset leaves --------------------------------------------

    def made(self, topic: str, modality: str, examples: int) -> None:
        """Intention: how many examples it was made from, so new ones can be seen."""
        record = self.record()
        entry = record.get(name_of(topic, modality)) or {"in_web": []}
        entry.update({"topic": topic, "modality": modality, "examples": int(examples)})
        record[name_of(topic, modality)] = entry
        self._save(record)

    def into_web(self, topic: str, modality: str, kept: list) -> int:
        """Each example as a training block in the KG's training web; how many were new.

        Intention: EACH ONCE. The record keeps which examples are already in
        the web, so a dataset gathered again adds only its new ones — the KG
        is written as little as the change needs.
        """
        name = name_of(topic, modality)
        record = self.record()
        entry = record.get(name) or {"topic": topic, "modality": modality, "examples": 0, "in_web": []}
        done = set(entry.get("in_web") or [])
        fresh = [r for r in kept if r.get("id") and r["id"] not in done]
        if fresh:
            from warp2.train.training_blocks import TrainingBlock, TrainingBlockIngestor, infer_modality_from_domain
            ingestor = TrainingBlockIngestor(self.state_dir, self.store)
            kind = infer_modality_from_domain({"image": "visual"}.get(modality, modality or "multimodal"))
            for row in fresh:
                ingestor.record_block(TrainingBlock(
                    block_id=f"{BUILT}-{row['id']}", domain=kind, subject=topic,
                    intent=f"an example of {topic}, built because no dataset could be pulled",
                    positive={"input": row.get("input", ""), "targets": list(row.get("targets") or []),
                              "media": list(row.get("media") or [])},
                    negative="", weight=float(row["weight"] if row.get("weight") is not None else row.get("on_topic") or 0.0),
                    provenance={"dataset": name, "sources": list(row.get("sources") or []),
                                "on_topic": row.get("on_topic"), "kept": bool(row.get("kept"))},
                    modality=kind))
                done.add(row["id"])
        entry["in_web"] = sorted(done)
        record[name] = entry
        self._save(record)
        return len(fresh)

    def grown(self) -> list:
        """The built datasets with more examples now than they were made from, most grown first.

        Intention: GENERAL WORK UPDATES THEM. Research answered, work proven,
        files added — whatever brought new examples about a topic makes its
        dataset due again; nothing is on a clock.
        """
        out = []
        for name, entry in self.record().items():
            now = self.found(self.gather(entry.get("topic", ""), entry.get("modality", ""), make=False))
            if now > int(entry.get("examples") or 0):
                out.append({"name": name, "topic": entry["topic"], "modality": entry.get("modality", ""),
                            "was": int(entry.get("examples") or 0), "now": now})
        return sorted(out, key=lambda one: one["was"] - one["now"])
