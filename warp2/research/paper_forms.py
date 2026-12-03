# WARP3/warp2/research/paper_forms.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/paper_forms.py
#  Used by   : warp2/work/side/whole_papers.py (a kept paper's parts); warp2/app/parts/library_reads.py (the form the
#              user picks); tests.
#  Uses      : (stdlib) re.
#  Description:
#    A KEPT PAPER GIVEN IN THE FORM THAT IS WANTED. A paper is kept once, as
#    its source text. From that one text any of these is made again when it is
#    asked for, by rule, with nothing more kept: `source` (as the authors wrote
#    it), `plain` (the words to read - the typesetting marks and notes to the
#    typesetter taken off), `outline` (its headings in order), `parts` (each
#    section with its heading). `sections` is the one cut the others share.
#  User intention (Andrew, 2026-11-19 17:43): "we need to make sure that they are linked tagged and
#    usable parts of the kg and are kept dehydrated and then compressed ...
#    Then we need them to be able to be redone when the warp or the user
#    wants them and in the form they want them in." BUILD_LOG 1830f.
# ============================================================================
"""A kept paper's source text given back as source, plain words, an outline, or its parts."""
from __future__ import annotations

import re

SOURCE, PLAIN, OUTLINE, PARTS = "source", "plain", "outline", "parts"
FORMS = (SOURCE, PLAIN, OUTLINE, PARTS)
FRONT = "front matter"
_HEADING = re.compile(r"\\(section|subsection|subsubsection)\*?\s*(?:\[[^\]]*\])?\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")
_NOTE = re.compile(r"(?<!\\)%.*")
_MARK = re.compile(r"\\[A-Za-z@]+\*?(?:\[[^\]]*\])?")
_FILE = re.compile(r"^%%%% file: .*$", re.M)


def plain(text: str) -> str:
    """Intention: the words to read - file marks, notes to the typesetter and typesetting marks off, spaces evened."""
    text = _NOTE.sub("", _FILE.sub("", text))
    text = _MARK.sub(" ", text).replace("{", "").replace("}", "").replace("~", " ")
    return "\n".join(line for line in (" ".join(row.split()) for row in text.split("\n")) if line)


def sections(text: str) -> list:
    """Intention: [(heading, the source under it)] in order - what stands before the first section is the front
    matter; a paper with no section headings is one part."""
    marks = [m for m in _HEADING.finditer(text) if m.group(1) == "section"]
    if not marks:
        return [(FRONT, text)]
    parts = [(FRONT, text[:marks[0].start()])] if text[:marks[0].start()].strip() else []
    for at, mark in enumerate(marks):
        end = marks[at + 1].start() if at + 1 < len(marks) else len(text)
        parts.append((plain(mark.group(2)) or FRONT, text[mark.end():end]))
    return parts


def outline(text: str) -> str:
    """Intention: every heading in order, the smaller ones set in under the bigger."""
    depth = {"section": "", "subsection": "  ", "subsubsection": "    "}
    return "\n".join(depth[m.group(1)] + plain(m.group(2)) for m in _HEADING.finditer(text))


def as_form(text: str, form: str) -> str:
    """Intention: the paper in the form asked for (FORMS); a form nobody knows is refused, not guessed."""
    if form == SOURCE:
        return text
    if form == PLAIN:
        return plain(text)
    if form == OUTLINE:
        return outline(text)
    if form == PARTS:
        return "\n\n".join(f"== {title} ==\n{plain(body)}" for title, body in sections(text))
    raise ValueError(f"no form called {form!r}; the forms are {', '.join(FORMS)}")
