# WARP3/warp2/projects/card.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/projects/card.py
#  Used by   : warp2/projects/adopt.py, which reads a folder's card before the
#              store overwrites it.
#  Uses      : stdlib re.
#  Description:
#    The reader of `_project.md`. It reads exactly the shape that
#    warp2/store/projects.py::write_card writes — the title, the bolded fields,
#    and the area table — so a card a person wrote by hand can be turned into
#    the facts the card claims to be written from.
#  User intention (Andrew):
#    The card is the readable face and the store is the truth. That rule only
#    holds in one direction today: the store can write a card, and nothing can
#    read one back. So a hand-written card is a claim the machine cannot check
#    — which is exactly what CENTERING_IMAGE's card was on 2026-09-07, ending
#    with "this card is written from the store every time it changes" under a
#    store that had never heard of it.
#  Principles: Clean — the reader of a format lives beside nothing else, and
#    says in its header which writer's format it reads, so the two cannot drift
#    silently. Adaptive — a card that says less is read for less rather than
#    refused; a project with no card is still a project.
# ============================================================================
from __future__ import annotations

import re

# The card's own words for the two things worth reading off it. Named here
# rather than spelled at each call site, because they are `write_card`'s words
# and a change there is a change here.
INTENTION_FIELD = "What it is for"
AREA_HEADING = "Area"


# Intention: a bolded field, read by name. The card writes them as
# `- **Name:** value`, and the value may be wrapped in backticks when it is a
# path, so both are taken off here rather than at four call sites.
def field(text: str, name: str) -> str:
    """One `- **Name:** value` line from a card, or ""."""
    pattern = re.compile(r"(?m)^\s*-\s*\*\*" + re.escape(name) + r":\*\*\s*(.+?)\s*$")
    found = pattern.search(str(text))
    return found.group(1).strip().strip("`") if found else ""


# Intention: the name the person gave the project, which is not always the
# folder name — BEHEMOTH_EYE lives in `behemoth_eye`. The title is what a
# reader sees and what the store should carry; the folder is only where it is.
def title(text: str) -> str:
    """The name off the card's `# Project: NAME` heading, or ""."""
    found = re.search(r"(?m)^#\s*Project:\s*(.+?)\s*$", str(text))
    return found.group(1).strip() if found else ""


# Intention: what the project is FOR, in the person's own words. Read as a
# field first because that is the shape this tree's own cards use; nothing is
# invented when the field is absent, because a project whose intention nobody
# wrote down is a real state and inventing one would be the model-written
# intentions WARP already had to throw away.
def intention(text: str) -> str:
    """The card's stated purpose, or ""."""
    return field(text, INTENTION_FIELD)


# Intention: THE TABLE IS THE AREAS, and the areas are the only part of a card
# that says what is still to be built. Read as rows of cells rather than by a
# pattern per column, so a card with an extra column is read for the columns it
# does have instead of refused. A row missing a name is not an area and is
# dropped in silence — the header and the `|---|` rule are exactly that.
def areas(text: str) -> list:
    """Every area row of a card's table: name, intention, artifact."""
    found = []
    for line in str(text).splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip().strip("`") for cell in line.strip("|").split("|")]
        if not cells or not cells[0]:
            continue
        # Intention: the header row and the rule under it are not areas. Named
        # by what they contain rather than by their position, because a card
        # with a note above its table would move the position and not the
        # content.
        if cells[0] == AREA_HEADING or set(cells[0]) <= set("-: "):
            continue
        found.append({
            "name": cells[0],
            "intention": cells[1] if len(cells) > 1 else "",
            "artifact": cells[2] if len(cells) > 2 else "",
        })
    return found
