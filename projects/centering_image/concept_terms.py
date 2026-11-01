# WARP2/projects/centering_image/concept_terms.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/concept_terms.py
#  Used by   : projects/centering_image/concept_index.py,
#              projects/centering_image/research_source.py,
#              projects/centering_image/tests/test_concept_terms.py.
#  Uses      : (stdlib) html, re, dataclasses, typing.
#  Description:
#    Turns raw research text — a Commons title, object name, description or
#    category string, or a reader's caption of a real image — into candidate
#    concept terms. It carries no topic knowledge and no list of unwanted
#    subjects: every term the text contains is proposed, and nothing here
#    decides which of them is a concept.
#  User intention (Andrew, 2026-09-08):
#    "training on being able to produce new kinds of images from research."
#    Research is where new concepts come from, so this is the door research
#    text comes through. A hand-written list of junk words would be a hard
#    limit standing in for a judgement; the judgement belongs to the readers,
#    which is why this part only proposes and concept_index.py decides.
# ============================================================================
from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

# Intention: function words are the structure of English, not knowledge about
# any subject. Removing them is grammar, not a topic filter, so it does not
# make this part opinionated about what may be learned.
FUNCTION_WORDS = frozenset("""
a an the of on in at by for with from to and or but as is are was were be been
being it its this that these those there here into onto over under above below
near beside between during after before while when where which who whom whose
what how why not no nor so than then too very can could may might must shall
should will would do does did has have had i you he she they we them him her us
my your his their our me against onto upon toward towards along across behind
beneath underneath within without around through throughout beyond off out up
down about above below inside outside past since until per via amid among
""".split())

# Intention: a category head is the part before a relating preposition —
# "Landscapes of Laos" is a landscape, not a Laos. Splitting there keeps the
# visual head and drops the relation without needing to know any place names.
_RELATORS = re.compile(r"\s+(?:of|in|by|with|from|at|on|for|to|near)\s+", re.I)
_TAG = re.compile(r"<[^>]*>")
# Intention: stored text can arrive cut off mid-tag — a truncated description,
# a field clipped by whatever stored it. An unterminated tag is still transport,
# and letting its attributes through would turn a URL into concepts.
_OPEN_TAG = re.compile(r"<[^<>]*$")
_WORD = re.compile(r"[a-z]+")
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class Term:
    """One candidate concept term and where in the research it was read.

    Intention: a term must remember its own source, because a term a vision
    reader used while looking at an image is different evidence from a term
    that came out of a filing category, and the index weighs them differently.
    """

    text: str
    source: str


def strip_markup(text: object) -> str:
    """Intention: Commons descriptions arrive as stored HTML. The words are the
    research; the markup is transport, and it must not become a concept."""
    if text is None:
        return ""
    plain = _TAG.sub(" ", str(text))
    plain = _OPEN_TAG.sub(" ", plain)
    plain = html.unescape(plain)
    return _SPACE.sub(" ", plain).strip()


def word_terms(text: str) -> list[str]:
    """Intention: single words are the smallest unit a concept can be, so every
    content word in the text is proposed on its own."""
    return [word for word in _WORD.findall(strip_markup(text).lower())
            if word not in FUNCTION_WORDS and len(word) > 1]


def adjacent_pairs(text: str) -> list[str]:
    """Intention: 'red apple' and 'wooden chair' are the compositions the model
    is meant to build, so adjacent content words are proposed as terms too —
    only where the words really were adjacent in the source text."""
    plain = strip_markup(text).lower()
    pairs: list[str] = []
    tokens = [word if word not in FUNCTION_WORDS and len(word) > 1 else None
              for word in _WORD.findall(plain)]
    for first, second in zip(tokens, tokens[1:]):
        if first and second:
            pairs.append(f"{first} {second}")
    return pairs


def head_phrase(category: str) -> str:
    """Intention: reduce one filing category to the thing it is about, keeping
    the whole head phrase so 'carved wooden seats' survives intact."""
    plain = strip_markup(category).lower()
    head = _RELATORS.split(plain)[0].strip()
    words = [word for word in _WORD.findall(head) if word not in FUNCTION_WORDS]
    return " ".join(words)


class TermExtractor:
    """Proposes every candidate concept term a piece of research contains.

    Intention: the smallest part that turns text into terms. It proposes and
    never rejects, so that what a concept is stays a measured judgement made
    later against real images rather than a rule written here.
    """

    def from_text(self, text: object, source: str) -> list[Term]:
        """Intention: free text — a description or a reader's caption — gives
        both its content words and the adjacent compositions they form."""
        plain = strip_markup(text)
        if not plain:
            return []
        seen: dict[str, Term] = {}
        for value in word_terms(plain) + adjacent_pairs(plain):
            if value and value not in seen:
                seen[value] = Term(value, source)
        return list(seen.values())

    def from_categories(self, categories: object, source: str = "category") -> list[Term]:
        """Intention: a Commons category string is many categories joined by a
        pipe; each contributes its head phrase and that phrase's own words."""
        seen: dict[str, Term] = {}
        for raw in strip_markup(categories).split("|"):
            head = head_phrase(raw)
            if not head:
                continue
            for value in [head] + word_terms(head):
                if value and value not in seen:
                    seen[value] = Term(value, source)
        return list(seen.values())

    def from_reference(self, reference: Mapping[str, object]) -> list[Term]:
        """Intention: one researched reference image, read through every text
        field it carries, in one call — so a caller cannot forget a field."""
        found: dict[str, Term] = {}
        fields = (("title", "title"), ("object_name", "object_name"),
                  ("description", "description"), ("caption", "caption"),
                  ("observation", "reader_observation"), ("reader_observation", "reader_observation"),
                  ("query", "search_query"))
        for key, source in fields:
            val = reference.get(key)
            if val:
                for term in self.from_text(val, source):
                    found.setdefault(term.text, term)
        for term in self.from_categories(reference.get("categories")):
            found.setdefault(term.text, term)
        return list(found.values())

    def from_references(self, references: Iterable[Mapping[str, object]]) -> list[Term]:
        """Intention: the whole research pass for one subject, deduplicated but
        keeping the first source each term was actually read from."""
        found: dict[str, Term] = {}
        for reference in references:
            for term in self.from_reference(reference):
                found.setdefault(term.text, term)
        return list(found.values())


def extract_all_tags(data: Any, subject: str | None = None) -> list[str]:
    """Extract maximum candidate concept and descriptive tags for later training.

    User intention (Andrew, 2026-09-08):
    "It should add as many tags as it can for later training this should happen in the projects as well"
    """
    extractor = TermExtractor()
    extracted_terms: list[str] = []

    # Subject content words and adjacent pairs
    if subject:
        for t in extractor.from_text(subject, "subject"):
            extracted_terms.append(t.text)

    if isinstance(data, (str, bytes)):
        for t in extractor.from_text(str(data), "text"):
            extracted_terms.append(t.text)
    elif isinstance(data, Mapping):
        # Extract from reference dict
        for t in extractor.from_reference(data):
            extracted_terms.append(t.text)
        # Any nested attribution
        attr = data.get("attribution")
        if isinstance(attr, Mapping):
            for k, v in attr.items():
                val_text = v.get("value") if isinstance(v, Mapping) else str(v)
                for t in extractor.from_text(val_text, f"attr_{k}"):
                    extracted_terms.append(t.text)
        # Explicit tags or keywords if already present
        for list_key in ("tags", "keywords", "categories_list"):
            items = data.get(list_key)
            if isinstance(items, (list, tuple, set)):
                for item in items:
                    for t in extractor.from_text(str(item), list_key):
                        extracted_terms.append(t.text)
    elif isinstance(data, Iterable):
        for item in data:
            extracted_terms.extend(extract_all_tags(item, subject=None))

    # Normalize, deduplicate preserving order, and filter
    seen = set()
    cleaned_tags = []
    for raw in extracted_terms:
        clean = " ".join(raw.lower().strip().split())
        if clean and len(clean) > 1 and clean not in seen and clean not in FUNCTION_WORDS:
            seen.add(clean)
            cleaned_tags.append(clean)

    return cleaned_tags


def extract_concept_scores(
    observation: Any,
    subject: str | None = None,
    base_score: float = 0.8,
    difference: str | None = None,
    detected_concepts: list[dict[str, Any]] | None = None,
) -> dict[str, float]:
    """Extract all observed concepts with their model-derived or lexical confidence scores.

    User intention (Andrew):
    "So if getting images for a cat and the reader or readers see anything else in that
    image it should be tagged with it with its confidence score."
    """
    scores: dict[str, float] = {}

    # 1. Direct model detected_concepts (if supplied by reader)
    if detected_concepts:
        for item in detected_concepts:
            if isinstance(item, Mapping) and item.get("concept"):
                c = " ".join(str(item["concept"]).lower().strip().split())
                if c and c not in FUNCTION_WORDS and len(c) > 1:
                    conf = float(item.get("confidence", base_score))
                    scores[c] = round(max(0.0, min(1.0, conf)), 3)

    # 2. Primary subject score
    if subject:
        subj_clean = " ".join(str(subject).lower().strip().split())
        if subj_clean:
            scores[subj_clean] = max(scores.get(subj_clean, 0.0), round(max(0.0, min(1.0, base_score)), 3))

    # 3. Concepts extracted from observation text
    obs_text = str(observation or "")
    if obs_text:
        diff_text = str(difference or "").lower()
        obs_tags = extract_all_tags(obs_text, subject=None)
        for tag in obs_tags:
            if tag in scores:
                continue
            # If the difference explicitly states this term is missing or absent, set to low confidence
            if re.search(r'\b(?:no|not|without|missing|absence of)\b(?:\W+\w+){0,3}\W+' + re.escape(tag) + r'\b', diff_text):
                scores[tag] = 0.05
            else:
                # Inferred from observation with calibrated confidence
                scores[tag] = round(max(0.5, min(0.95, base_score * 0.9)), 3)

    return scores


def discover_known_datasets(
    state_dir: Path | str | None = None,
    root_dir: Path | str | None = None,
) -> dict[str, dict[str, Any]]:
    """Discover all existing datasets across the system.

    Finds datasets in state/datasets/, visual learning ledger subjects, and registered training sets.
    """
    import json

    known: dict[str, dict[str, Any]] = {}

    state_path = Path(state_dir).resolve() if state_dir else None
    root_path = Path(root_dir).resolve() if root_dir else None

    if not state_path and root_path:
        state_path = root_path / "state"
    elif not state_path:
        state_path = Path("./state").resolve()

    # 1. State datasets directory (e.g. curated_cat, curated_sofa, cifar10)
    datasets_dir = state_path / "datasets"
    if datasets_dir.is_dir():
        for d in datasets_dir.iterdir():
            if d.is_dir():
                clean_name = d.name.lower()
                topic = clean_name.replace("curated_", "").replace("_", " ")
                aliases = {clean_name, topic, topic.rstrip("s"), topic + "s"}
                known[clean_name] = {
                    "name": d.name,
                    "topic": topic,
                    "path": str(d.resolve()),
                    "aliases": aliases,
                    "type": "curated_dataset",
                }

    # 2. Visual Learning Ledger subjects
    ledger_files = [
        state_path / "centering_image" / "ledger.json",
        state_path / "visual_ledger.json",
    ]
    for lf in ledger_files:
        if lf.is_file():
            try:
                data = json.loads(lf.read_text(encoding="utf-8"))
                for subj in data.get("subjects", {}):
                    s_clean = " ".join(subj.lower().split())
                    aliases = {s_clean, s_clean.replace(" ", "_"), f"curated_{s_clean.replace(' ', '_')}"}
                    known[f"visual_{s_clean}"] = {
                        "name": subj,
                        "topic": s_clean,
                        "path": str(lf),
                        "aliases": aliases,
                        "type": "visual_subject",
                    }
            except Exception as exc:
                logging.getLogger(__name__).warning("discover_known_datasets: %s: %s", type(exc).__name__, exc)

    return known


def tag_and_attach_concepts(
    concept_scores: dict[str, float] | list[dict[str, Any]],
    state_dir: Path | str | None = None,
    root_dir: Path | str | None = None,
    known_datasets: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Tag data with concept confidence scores, attach to known datasets, and flag preemptive tags.

    User intention:
    "when ever data is got for a dataset or training it should have the models try to see if
    can be attached to any known dataset. This should be done with tags on the data. This
    should include things is does not have datasets for to act as a preimptive measure. So
    if getting images for a cat and the reader or readers see anything else in that image it
    should be tagged with it with its cofidence score."
    """
    scores: dict[str, float] = {}
    if isinstance(concept_scores, Mapping):
        for k, v in concept_scores.items():
            c = " ".join(str(k).lower().strip().split())
            if c:
                scores[c] = round(float(v), 3)
    elif isinstance(concept_scores, Iterable):
        for item in concept_scores:
            if isinstance(item, Mapping) and "concept" in item:
                c = " ".join(str(item["concept"]).lower().strip().split())
                if c:
                    scores[c] = round(float(item.get("confidence", 0.8)), 3)

    if known_datasets is None:
        known_datasets = discover_known_datasets(state_dir, root_dir)

    concept_tags = []
    attached_datasets = set()
    preemptive_concepts = []

    for concept, conf in scores.items():
        matched_dataset = None
        concept_forms = {concept, concept.rstrip("s"), concept + "s", concept.replace(" ", "_")}
        for ds_key, ds_info in known_datasets.items():
            if ds_info.get("aliases") and (concept_forms & ds_info["aliases"]):
                matched_dataset = ds_info["name"]
                break
            ds_topic = ds_info.get("topic", "")
            if ds_topic and (ds_topic in concept_forms or concept in ds_topic.split()):
                matched_dataset = ds_info["name"]
                break

        if matched_dataset:
            attached_datasets.add(matched_dataset)
            concept_tags.append({
                "concept": concept,
                "confidence": conf,
                "attached": True,
                "dataset": matched_dataset,
                "preemptive": False,
            })
        else:
            # Preemptive measure: tag with confidence score even if no dataset exists currently!
            preemptive_concepts.append(concept)
            concept_tags.append({
                "concept": concept,
                "confidence": conf,
                "attached": False,
                "dataset": None,
                "preemptive": True,
            })

    all_tags = sorted(list(scores.keys()))

    return {
        "tags": all_tags,
        "concept_scores": scores,
        "concept_tags": concept_tags,
        "attached_datasets": sorted(list(attached_datasets)),
        "preemptive_concepts": sorted(preemptive_concepts),
    }


__all__ = ["Term", "TermExtractor", "FUNCTION_WORDS",
           "strip_markup", "word_terms", "adjacent_pairs", "head_phrase",
           "extract_all_tags", "extract_concept_scores",
           "discover_known_datasets", "tag_and_attach_concepts"]
