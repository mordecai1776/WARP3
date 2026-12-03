# WARP3/warp2/models/tag_door.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tag_door.py
#  Used by   : warp2/models/roster.py (every model the warp holds is enlisted
#              through this door - its ask and its chance), warp2/house/
#              door_lessons.py (as_answer_tags, tags_in: what the LoRAs teach).
#  Uses      : warp2/tags/dehydrate.py (the dehydrated tag form models read and
#              write: trees, block, tag_text, KEY).
#  Description:
#    THE MODELS USE NOTHING BUT DEHYDRATED TAGS AND GIVE OUT NOTHING BUT
#    DEHYDRATED TAGS. Whatever part of the warp asks a model, what reaches the
#    model is tags: facts of the KG as they are already written for models
#    ([[relation object] subject], [[attr value] subject]), a file or a long
#    text as one signature in a tag ([[code ```...```] python]), a path as
#    [path x], every other line as [[say "..."] prompt] - with the key to the
#    form and the form the answer must take. What the model gives back is read
#    as tags only: a file as [[file ```...```] path], words as [[say "..."]
#    answer], a JSON answer as [[json ```...```] answer], facts as facts. Anything in the answer that is not a tag is not
#    taken. The tags are then unfolded into what the part that asked reads (a
#    file with its path, words, the facts as tags) - unfolded as they are about
#    to be used. Every exchange is kept as the tags that went in and came out
#    (state/training/outputs.jsonl, kind "door"), which is what the LoRAs teach
#    the models from.
#  User intention (Andrew, 2026-11-15 13:59): "All of that needs to go into the
#    models in dehydrated forms when it's used. No model in the warp should use
#    anything but dehydrated tags. It should give out nothing but dehydrated
#    tags. That is the reason why the [LoRAs] were put back in. It was not to
#    make the models better. It was to make the models work with the dehydrated
#    tag system."
# ============================================================================
"""Prompts into dehydrated tags, answers out of them - the one door between the warp and its models."""
from __future__ import annotations

import re

from warp2.tags.dehydrate import KEY, block, tag_text, trees

# Intention: the form an answer must take, said to every model after its tags.
ANSWER = ('[[answer "in tags only - a whole file as [[file ```<the file>```] <its path>]; words as '
          '[[say \\"<words>\\"] answer]; JSON asked for as [[json ```<the JSON>```] answer]; facts as '
          '[[relation object] subject] or [[attr value] subject]; nothing outside tags is read"] prompt]')
_PATH = re.compile(r"^\s*(?:#|//)\s*(?:file|path)\s*:\s*(\S+)\s*$")
_QUOTE = re.compile(r'(["\\])')


def _said(text: str) -> str:
    """Intention: one line of words as a quoted signature."""
    return '"' + _QUOTE.sub(r"\\\1", text) + '"'


def tags_in(prompt: str) -> str:
    """The prompt as dehydrated tags: the key to the form, the prompt's lines as tags, and the answer's form.

    Intention: lines already written as tags stay as they are; a fenced block is one signature in a [code] tag;
    a path line is a [path] tag; a heading and any other line are [heading] and [say] tags of the prompt.
    """
    lines, out, at = str(prompt or "").split("\n"), [KEY], 0
    while at < len(lines):
        line = lines[at]
        stripped = line.strip()
        if stripped.startswith("```"):
            kind = stripped[3:].strip() or "text"
            body, at = [], at + 1
            while at < len(lines) and not lines[at].strip().startswith("```"):
                body.append(lines[at])
                at += 1
            out.append(f"[[code {block(chr(10).join(body))}] {_said(kind) if ' ' in kind else kind}]")
        elif stripped.startswith(("- [", "[")) and trees(stripped):
            out.append(line)
        elif _PATH.match(line):
            out.append(f"[path {_said(_PATH.match(line).group(1))}]")
        elif stripped.startswith("#"):
            out.append(f"[[heading {_said(stripped.lstrip('#').strip())}] prompt]")
        elif stripped:
            out.append(f"[[say {_said(stripped)}] prompt]")
        at += 1
    out.append(ANSWER)
    return "\n".join(out)


def chance_in(prompt: str) -> str:
    """Intention: a yes/no question as tags, ending inside the verdict tag, so the very next word is the answer."""
    return tags_in(prompt) + "\n[[verdict "


def tags_out(answer: str) -> tuple:
    """(what the asking part reads, whether the model gave any tags).

    Intention: only tags are taken; a file is unfolded as its path line and a fenced block (as every reader of
    a model's file reads it), words as the words, anything else as the tag it is.
    """
    found = trees(str(answer or ""))
    out = []
    for tree in found:
        if len(tree) == 2 and isinstance(tree[0], list) and len(tree[0]) == 2 and isinstance(tree[0][1], str) \
                and isinstance(tree[1], str):
            kind, what, about = tree[0][0], tree[0][1], tree[1]
            if kind == "file":
                out.append(f"# path: {about}\n```{_language(about)}\n{what}\n```")
                continue
            if about == "answer":
                # Intention: the answer itself, held as one signature (words, JSON, a verdict) - unfolded to it.
                out.append(what)
                continue
        out.append(tag_text(tree))
    return "\n".join(out), bool(found)


def _language(path: str) -> str:
    """Intention: the fence's language for a file unfolded from its path (python for .py, else its ending)."""
    ending = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    return {"py": "python", "": "text"}.get(ending, ending)


def as_answer_tags(answer: str) -> str:
    """The answer a model gave, in the dehydrated tag form it should have taken.

    Intention: what the LoRAs teach from (warp2/house/door_lessons.py) - an answer already in tags is itself; a
    fenced file with its path becomes [[file ```...```] path]; JSON becomes [[json ```...```] answer]; words
    become [[say ...] answer]. So every exchange the warp has had teaches the form, whatever form it came in.
    """
    text = str(answer or "").strip()
    if trees(text):
        return text
    fence = re.search(r"```[A-Za-z0-9_+-]*\n(.*?)```", text, re.DOTALL)
    named = re.search(r"(?m)^\s*(?:#|//)\s*(?:file|path)\s*:\s*(\S+)\s*$", text)
    if fence and named:
        body = re.sub(r"(?m)^\s*(?:#|//)\s*(?:file|path)\s*:\s*\S+\s*$\n?", "", fence.group(1), count=1)
        return f"[[file {block(body.rstrip())}] {named.group(1)}]"
    if text[:1] in "{[":
        return f"[[json {block(text)}] answer]"
    return f"[[say {block(text) if chr(10) in text else _said(text)}] answer]"


def through_the_door(ask, name: str, state=None):
    """Intention: a model's ask reached through the door - given tags, read for tags, the exchange kept as tags."""
    def asked(prompt: str) -> str:
        """Intention: the prompt given as tags; only the tags given back are taken, unfolded for the asking part."""
        told = tags_in(prompt)
        given = str(ask(told) or "")
        said, taken = tags_out(given)
        if state is not None:
            _kept(state, name, told, given, taken)
        return said
    return asked


def chance_through_the_door(reader):
    """Intention: a model's yes/no chance asked through the door - the question as tags, ending in the verdict tag."""
    def chance(prompt: str):
        """Intention: the chance of yes, the question given as tags."""
        return reader(chance_in(prompt))
    return chance


def _kept(state, name: str, told: str, given: str, taken: bool) -> None:
    """Intention: one exchange kept as the tags that went in and what came out (kind "door"; taken or not)."""
    from warp2.record.swallowed import noted
    from warp2.train.outputs import Outputs
    try:
        Outputs.for_state(state).keep(name, told, given, kind="door", about="taken" if taken else "not tags")
    except Exception as exc:  # noqa: BLE001 - keeping must never be what stops an answer reaching its caller
        noted("warp2/models/tag_door.py:_kept", exc)

