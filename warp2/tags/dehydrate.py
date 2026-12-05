# WARP3/warp2/tags/dehydrate.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrate.py
#  Used by   : warp2/store/context.py (render — what every model reads),
#              warp2/store/formed.py (of_slice), warp2/make/agents/kg_plan.py
#              (models answer in tags), warp2/make/eye_makers.py (the Eye),
#              warp2/train/dataset.py and warp2/make/training_rows.py (every
#              training row in the same form).
#  Uses      : warp2/store/schema.py (the relations).
#  Description:
#    Dehydrated tags: the KG as models see it and answer in — the tags
#    themselves, short, nested with brackets, one per line:
#      [[status built] a.py]      a.py has status built
#      [[supports b.py] a.py]     a.py supports b.py
#      [flag a.py]                a.py has the flag
#    A type can itself be a tag, so a tag can hold tags as deep as needed;
#    plain words are signatures. `parse` reads the same form back out of a
#    model's answer, so what a model says is checked and applied by code.
#    `convert_text` turns the older line form in past prompts into this one,
#    so the training rows are all in one form.
#    HYDRATED FOR THE LANGUAGE MODELS (BUILD_LOG 2648): `in_words` and
#    `hydrated` say the same facts as plain words. What a language model
#    reads of the KG is words; the tag form is how it is stored and what the
#    Eye reads.
#  User intention (Andrew, 2026-09-24): "All of the models should be trained
#    to work through dehydrated tags". Changed by him, 2026-11-20: "the
#    dehydrated tag system is for storage and the Eye"; and 2026-12-04 18:51:
#    "the dehydrated tags should just need to be hydrated they should not
#    need a adapter and trying to use then in the dehydrated form with
#    anything other than the eye will just make them do worse."
# ============================================================================
from __future__ import annotations

import re

# Intention: the short key every model is handed with its tags.
KEY = ("Tags: each [type data] is one tag. A type can itself be a tag: "
       "[[supports b] a] means a supports b; [[status built] a] means a has status built; "
       "[flag a] means a has the flag. Plain words are signatures. After each tag is how it is known: "
       "stated and proven are ground truth; checked, judged, one model and not known are less sure, in that order. "
       "Answer with tags in the same form.")

_PLAIN = re.compile(r'^[^\s\[\]"]+$')


def _word(text) -> str:
    """Intention: a signature as written (private: only this module writes one) — bare when it can be, quoted when it has spaces or brackets."""
    text = str(text)
    if _PLAIN.match(text):
        return text
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def block(text) -> str:
    """Intention (BUILD_LOG 1657c): a signature that is a long text or a whole file, written as a fenced block - one
    signature, nothing in it escaped - or quoted when it holds a fence itself."""
    text = str(text)
    return f"```\n{text}\n```" if "```" not in text else _word(text)


def tag_text(tree) -> str:
    """Intention (BUILD_LOG 1657c): a read tag written back in the same form (a long signature as a block)."""
    if isinstance(tree, str):
        return block(tree) if "\n" in tree else _word(tree)
    return "[" + " ".join(tag_text(node) for node in tree) + "]"


def fact(subject, relation, obj=None, attr=None, value=None) -> str:
    """Intention: one fact as its dehydrated tag."""
    if relation == "has":
        if value in (None, ""):
            return f"[{_word(attr)} {_word(subject)}]"
        return f"[[{_word(attr)} {_word(value)}] {_word(subject)}]"
    return f"[[{_word(relation)} {_word(obj)}] {_word(subject)}]"


def of_item(item: dict) -> str:
    """Intention: a context item (a fact row) as its tag."""
    return fact(item.get("subject"), item.get("relation"), item.get("object"),
                item.get("attr"), item.get("value"))


def _tokens(text: str):
    """Intention: brackets and signatures, in order, with quoted signatures unescaped."""
    at = 0
    while at < len(text):
        ch = text[at]
        if ch in "[]":
            yield ch
            at += 1
        elif ch.isspace():
            at += 1
        elif text.startswith("```", at):
            # Intention (BUILD_LOG 1657c): a signature written as a fenced block - a whole file or a long text, as a
            # model writes one - is one signature, read to its closing fence, nothing in it escaped.
            end = text.find("```", at + 3)
            end = len(text) if end < 0 else end
            body = text[at + 3:end]
            first, _newline, rest = body.partition("\n")
            body = rest if _newline and re.fullmatch(r"[A-Za-z0-9_+-]*", first.strip()) else body
            yield ("sig", body[:-1] if body.endswith("\n") else body)
            at = end + 3
        elif ch == '"':
            out, at = [], at + 1
            while at < len(text) and text[at] != '"':
                if text[at] == "\\" and at + 1 < len(text):
                    at += 1
                out.append(text[at])
                at += 1
            yield ("sig", "".join(out))
            at += 1
        else:
            start = at
            while at < len(text) and not text[at].isspace() and text[at] not in '[]"':
                at += 1
            yield ("sig", text[start:at])


def trees(text: str) -> list:
    """Intention: every whole top-level [ ... ] in the text, as nested lists; a broken one is skipped."""
    out, stack = [], []
    for token in _tokens(str(text or "")):
        if token == "[":
            stack.append([])
        elif token == "]":
            if not stack:
                continue
            done = stack.pop()
            if stack:
                stack[-1].append(done)
            else:
                out.append(done)
        elif stack:
            stack[-1].append(token[1])
    return out


def _sig(node):
    """Intention: a signature's text, or None when the node is a tag."""
    return node if isinstance(node, str) else None


def parse(text: str) -> list:
    """The facts a model's dehydrated tags say.

    Intention: only tags of the fact shapes above are facts; anything else in
    the answer is left out, never guessed.
    """
    from warp2.store.schema import RELATIONS
    facts = []
    for tree in trees(text):
        if len(tree) != 2:
            continue
        kind, subject = tree
        subject = _sig(subject)
        if subject is None:
            continue
        if isinstance(kind, list) and len(kind) == 2 and _sig(kind[0]) and _sig(kind[1]):
            name, other = kind
            if name in RELATIONS and name != "has":
                facts.append({"subject": subject, "relation": name, "object": other})
            else:
                facts.append({"subject": subject, "relation": "has", "attr": name, "value": other})
        elif _sig(kind):
            facts.append({"subject": subject, "relation": "has", "attr": kind, "value": None})
    return facts


def render(items, why: bool = True) -> list:
    """Intention: context items as dehydrated lines, each with why it is there and how it is known."""
    from warp2.tags.grounding import NAMES
    lines = []
    for item in items:
        said = [str(item["why"])] if why and item.get("why") else []
        if item.get("proof") is not None:
            said.append(NAMES.get(int(item["proof"]), "not known"))
        reason = f"   ({'; '.join(said)})" if said else ""
        lines.append(f"- {of_item(item)}{reason}")
    return lines


# Intention (BUILD_LOG 2648): the one line a model is handed with the facts in words - how to read what follows
# each fact. No tag form is asked of it.
IN_WORDS = ("What is known, one fact a line. After each fact, in brackets, is why it is here and how it is known: "
            "stated and proven are ground truth; checked, judged, one model and not known are less sure, in that order.")


def in_words(item: dict) -> str:
    """One fact HYDRATED - the tag said as plain words.

    Intention (Andrew, 2026-12-04 18:51: "the dehydrated tags should just need to be hydrated they should not need
    a adapter and trying to use then in the dehydrated form with anything other than the eye will just make them
    do worse"; 2026-11-20: "the dehydrated tag system is for storage and the Eye"): the same fact `of_item` writes
    as a tag, written the way this file's own header reads each tag out - [[status built] a.py] is "a.py has
    status built", [[supports b.py] a.py] is "a.py supports b.py", [flag a.py] is "a.py has the mark flag".
    """
    subject, relation = str(item.get("subject") or ""), str(item.get("relation") or "")
    if relation in ("", "has"):
        attr, value = str(item.get("attr") or "").replace("_", " "), item.get("value")
        if value in (None, ""):
            return f"{subject} has the mark {attr}"
        return f"{subject} has {attr}: {value}"
    return f"{subject} {relation.replace('_', ' ')} {item.get('object')}"


def hydrated(items, why: bool = True) -> list:
    """Intention (BUILD_LOG 2648): context items as lines of plain words, each with why it is there and how it is
    known - what a language model reads. The Eye reads the tags themselves (`as_formed`)."""
    from warp2.tags.grounding import NAMES
    lines = []
    for item in items:
        said = [str(item["why"])] if why and item.get("why") else []
        if item.get("proof") is not None:
            said.append(NAMES.get(int(item["proof"]), "not known"))
        reason = f"   ({'; '.join(said)})" if said else ""
        lines.append(f"- {in_words(item)}{reason}")
    return lines


_TAG_LINE = re.compile(r"^- (\[.*\])(\s{3}\(.*\))?$")


def hydrate_text(text: str) -> str:
    """A prompt that carried the KG as dehydrated tags, with each tag line said in plain words.

    Intention (BUILD_LOG 2649; Andrew, 2026-12-04 18:51: the dehydrated form is for the Eye; anything else gets it
    hydrated): prompts kept since 2026-09-24 hold their context as tag lines under the key to the tag form. A
    language model's training row is put in the form it is now asked in: the key becomes the one line that says
    how to read the facts, and each line that is exactly one fact as a tag becomes that fact in words, with its
    reason kept. A line that is not one such tag is left as it is.
    """
    out = []
    for line in str(text or "").splitlines():
        if line == KEY:
            out.append(IN_WORDS)
            continue
        hit = _TAG_LINE.match(line)
        facts = parse(hit.group(1)) if hit else []
        out.append(f"- {in_words(facts[0])}{hit.group(2) or ''}" if hit and len(facts) == 1 and len(trees(hit.group(1))) == 1
                   else line)
    return "\n".join(out)


def as_formed(items) -> list:
    """Intention: context items as the tags the Eye reads — the tag as its name, its thing as what it says,
    preserving dehydrated web-tag (`<wt:N>`) and alteration sub-tags when present."""
    out = []
    for item in items:
        holds = list(item["holds"]) if "holds" in item and isinstance(item["holds"], list) else []
        if "alterations" in item and isinstance(item["alterations"], dict):
            for k, v in sorted(item["alterations"].items()):
                holds.append({"name": f"alt:{k}={v}", "says": str(v), "weight": 1.0, "holds": []})
        elif "alterations" in item and isinstance(item["alterations"], (list, tuple)):
            for pair in item["alterations"]:
                if isinstance(pair, (list, tuple)) and len(pair) == 2:
                    holds.append({"name": str(pair[1]), "says": f"slot:{pair[0]}", "weight": 1.0, "holds": []})
        name = str(item["web_tag"]) if "web_tag" in item and item["web_tag"] else of_item(item)
        row = {
            "name": name,
            "says": str(item.get("subject") or ""),
            "weight": float(item.get("weight") or 0.0),
            "holds": holds,
        }
        if "web_tag" in item and item["web_tag"]:
            row["web_tag"] = str(item["web_tag"])
        out.append(row)
    return out


_OLD_ATTR = re.compile(r"^- (\S+) (\S+) = (.*?)   \[(.*)\]$")
_OLD_REL = re.compile(r"^- (\S+) (\S+) (\S+)   \[(.*)\]$")


def convert_text(text: str) -> str:
    """Older prompts' fact lines in the dehydrated form, and the key after each context header.

    Intention: training rows written before the change read the same as the
    ones written after it, so every model learns one form.
    """
    from warp2.store.schema import RELATIONS
    out = []
    for line in str(text or "").splitlines():
        attr, rel = _OLD_ATTR.match(line), _OLD_REL.match(line)
        if attr:
            out.append(f"- {fact(attr.group(1), 'has', attr=attr.group(2), value=attr.group(3))}   ({attr.group(4)})")
        elif rel and rel.group(2) in RELATIONS:
            out.append(f"- {fact(rel.group(1), rel.group(2), rel.group(3))}   ({rel.group(4)})")
        else:
            out.append(line)
            if line.startswith("# context for ") and KEY not in text:
                out.append(KEY)
    return "\n".join(out)
