# WARP2/warp2/store/carry.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/carry.py
#  Used by   : the one-time carry from WARP into WARP2; run again safely at any
#              time, because asserting the same fact twice is one fact.
#  Uses      : warp2/store/store.py (the door); stdlib json, re, time.
#  Description:
#    Brings across the two things worth carrying from WARP: what it actually
#    built or failed at, and the user-intention paragraphs Andrew wrote in the
#    file headers. Streams the 680 MB graph in bites with a time budget and a
#    resumable offset, so it never has to be one action that gets cancelled.
#  User intention (Andrew, 2026-08-27):
#    "Your intentions and what's proven, nothing else." The 50,000-item backlog
#    stays in WARP, where it remains readable.
#    ONE FINDING CHANGED HOW THIS IS DONE: WARP's 3,737 `intention` nodes were
#    NOT written by Andrew — they are "Auto-captured by Wave 1 intention
#    scanner", source_agent Local-Qwen14B, and its own build log says the graph
#    "contains zero nodes Andrew wrote". Carrying them would import a model's
#    wishes as the user's. Andrew's actual words live in the source headers, so
#    that is where they are read from.
# ============================================================================
from __future__ import annotations

import json
import re
import time
from pathlib import Path

# What is worth carrying: the outcomes. What was built, what was proven, what
# was tried and failed. Everything else in WARP's graph is a backlog item that
# nothing ever acted on, and importing it would reproduce the 0.9%.
CARRIED_STATUSES = ("BUILT", "PROVEN_WORKED", "TEST_NEXT", "TRIED_FAILED", "REMEDIATED")

# Where Andrew's own words sit in every WARP source file: a header line naming
# the user intention, then the comment lines under it.
_HEADER_START = re.compile(r"^#\s*User intention[^:]*:\s*(.*)$")


# Intention: read one node's carried facts as plain data, so what gets carried
# can be tested without a 680 MB file. The node id is kept as an attribute, so
# anything carried can always be traced back to the graph it came from.
def facts_of(node: dict) -> list:
    subject = str(node.get("target_file") or node.get("path") or node.get("id") or "").strip()
    if not subject:
        return []
    facts = [("has", "status", node.get("status")),
             ("has", "carried_from", node.get("id"))]
    for field, attr in (("label", "label"), ("intention", "intention"),
                        ("current_state", "state"), ("type", "kind")):
        value = node.get(field)
        if value:
            facts.append(("has", attr, str(value)))
    return [(relation, attr, value) for relation, attr, value in facts if value]


def carry_outcomes(store, graph_path: Path, offset: int = 0, seconds: float = 25.0,
                   statuses: tuple = CARRIED_STATUSES, chunk_bytes: int = 1 << 20) -> dict:
    """Stream a WARP graph and carry the nodes that record an outcome.

    Intention: a time budget, a byte offset and a bite size — not a loop that
    runs to completion. A 680 MB file cannot be read inside one bounded action, and a
    carry that has to be restarted from the beginning after every interruption
    is a carry that never finishes. Returns where it got to; call it again with
    that offset.
    """
    decoder = json.JSONDecoder()
    wanted = set(statuses)
    report = {"scanned": 0, "carried": 0, "stated": 0, "offset": offset, "done": False}
    started = time.monotonic()
    buffer = ""
    # Intention: every call reads at least one chunk. Without this, a call made
    # with a spent budget and an empty buffer returns the offset it was given
    # and the carry never advances — a resumable job that cannot resume.
    reads = 0
    with open(graph_path, encoding="utf-8", errors="replace") as handle:
        if offset:
            handle.seek(offset)
        else:
            # Intention: step over the opening of the document exactly once and
            # DO NOT seek afterwards. The first version rewound to zero after
            # reading the head, so the head was read twice and the parser met
            # `{"nodes": [` as if it were a node — it then tried to decode the
            # whole 680 MB document as one object and spent 25 seconds scanning
            # nothing. The stream is read forward, once, from here on.
            head = handle.read(4096)
            start = head.find("[")
            buffer = head[start + 1:] if start >= 0 else ""
        # Intention: parse what is already in hand BEFORE reading more. The
        # first version read a chunk at the top of the loop, so a file small
        # enough to arrive in the first read was declared finished with its
        # nodes still sitting unparsed in the buffer — found by the test that
        # carried five nodes and scanned zero. It also means a zero-second
        # budget still makes progress instead of doing nothing forever.
        while True:
            while True:
                stripped = buffer.lstrip().lstrip(",").lstrip()
                if not stripped:
                    buffer = stripped
                    break
                if stripped[0] != "{":
                    # The nodes array has ended; what follows is edges, which
                    # are not carried — an edge whose ends were not carried is
                    # not a fact about anything.
                    report["done"] = True
                    buffer = ""
                    break
                try:
                    node, end = decoder.raw_decode(stripped)
                except ValueError:
                    # A node split across the chunk boundary: keep it and read
                    # more before deciding anything about it.
                    buffer = stripped
                    break
                buffer = stripped[end:]
                report["scanned"] += 1
                if node.get("status") in wanted:
                    stated = _state(store, node)
                    report["carried"] += 1 if stated else 0
                    report["stated"] += stated
            if report["done"] or (reads and time.monotonic() - started >= seconds):
                break
            reads += 1
            chunk = handle.read(max(1024, int(chunk_bytes)))
            if not chunk:
                report["done"] = True
                break
            buffer += chunk
        # Intention: where to resume — the read position minus whatever is still
        # sitting unparsed in the buffer, so the next call re-reads the partial
        # node rather than losing it.
        report["offset"] = max(0, handle.tell() - len(buffer.encode("utf-8", "replace")))
    return report


def _state(store, node: dict) -> int:
    """Intention: write one old node as a few facts about its file (or its own id), and count them."""
    # Intention: one node becomes a handful of attribute facts about one
    # subject — the file it concerns, or its own id when it concerns no file.
    stated = 0
    for relation, attr, value in facts_of(node):
        store.assert_fact(str(node.get("target_file") or node.get("path") or node.get("id")),
                          relation, attr=attr, value=value)
        stated += 1
    return stated


# Intention: take the user-intention line and the COMMENT LINES DIRECTLY UNDER
# IT, and stop at the end of the header block or at the first line that is not a
# comment. The first version matched to the end of the header with a lazy
# regex and, in files whose header closes differently, ran on into the body —
# carrying "Intention: Intention: Intention: ..." scraped out of the code's own
# per-part notes. A carry that quietly imports the wrong text is worse than one
# that imports nothing, because nobody re-reads what they think they already have.
def _intention_in(text: str) -> str:
    lines = text.splitlines()
    for position, line in enumerate(lines):
        match = _HEADER_START.match(line)
        if not match:
            continue
        collected = [match.group(1).strip()]
        for following in lines[position + 1:]:
            stripped = following.strip()
            if not stripped.startswith("#") or set(stripped) <= set("#= "):
                break
            collected.append(stripped.lstrip("#").strip())
        return " ".join(part for part in collected if part).strip()
    return ""


def carry_header_intentions(store, root: Path, pattern: str = "**/*.py") -> dict:
    """Read Andrew's user-intention paragraphs out of the source headers.

    Intention: this is where the user's own words actually are. WARP's build log
    recorded that the specification "was in 134 headers and nothing had ever read
    it"; here it is read first, and stated as a fact about the file it belongs
    to, so the loop can be asked what a file is FOR before it changes it.
    """
    report = {"files": 0, "with_intention": 0, "stated": 0, "already_stated": 0}
    for path in sorted(Path(root).glob(pattern)):
        if "__pycache__" in path.parts or not path.is_file():
            continue
        report["files"] += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        intention = _intention_in(text)
        if not intention:
            continue
        report["with_intention"] += 1
        where = path.relative_to(root).as_posix()
        # Intention: A HEADER MUST NOT SPEAK FOR AN AREA. DEFECT 37:
        # `Projects.add_area` states `user_intention` about the ARTIFACT —
        # deliberately, because that is the subject the gate's
        # `realizes_the_intention` clause looks at — and this states it about
        # the same file from its header. Two writers, one subject, one
        # attribute, and every area artifact in this tree has a header, so
        # running the carry after opening a project replaced what the gate
        # checks the work against with what the file already says about itself.
        # That comparison must not be circular.
        #
        # The test is `for_area`, which `add_area` states about the artifact and
        # nothing else states about anything — NOT "does an intention already
        # exist". A blanket skip would also have stopped this carry correcting
        # ITS OWN earlier reading, which is a thing it is required to do and
        # which the suite already asks of it.
        if store.current(subject=where, attr="for_area"):
            report["already_stated"] += 1
            continue
        store.assert_fact(where, "has", attr="user_intention", value=intention)
        report["stated"] += 1
    return report


# Intention: the last thing WARP holds that WARP2 cannot derive — WHAT IT WAS
# BUILDING. Seven project cards, written by hand, each one a name and a
# sentence saying what it is. Everything else about those projects is in a
# 25 GB vault or a 680 MB graph and can stay there; this is the part that has
# to be in front of the loop for it to have anything to point at.
def carry_projects(projects, warp_root: Path) -> dict:
    """Read WARP's project cards and open each one here.

    Intention: the card is the readable face in both trees, so the carry is a
    read of the face rather than an excavation of the ledger. A card that
    cannot be parsed is SKIPPED WITH ITS REASON — one unreadable file must not
    stop the other six from arriving.
    """
    folder = Path(warp_root) / "projects"
    report = {"opened": [], "skipped": [], "already": []}
    if not folder.is_dir():
        report["skipped"].append({"what": str(folder), "why": "there is no projects folder"})
        return report
    for card in sorted(folder.glob("*/_project.md")):
        name = card.parent.name
        try:
            text = card.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            report["skipped"].append({"what": name, "why": type(exc).__name__})
            continue
        if name in projects.names():
            report["already"].append(name)
            continue
        made = projects.open(name, intention=_card_intention(text),
                             source=_card_field(text, "Source"))
        report["opened"].append({"project": name, "home": made["home"]})
    return report


# Intention: a card's bolded fields, read by name. Written for the shape WARP
# actually used rather than for a general parser, because there are seven of
# these files and they were all written by the same hand on the same day.
def _card_field(text: str, field: str) -> str:
    pattern = re.compile(r"(?m)^\s*-\s*\*\*" + re.escape(field) + r":\*\*\s*(.+?)\s*$")
    found = pattern.search(text)
    return found.group(1).strip().strip("`") if found else ""


# Intention: the sentence a person wrote about what the project IS — the FIRST
# such paragraph, not the last. Taking the last one gave BEHEMOTH_EYE an
# intention about its input format and SINGLE_POINT_OF_TRUTH one about how many
# figures are trained, because both cards go on to say a great deal after
# introducing themselves. A project whose card says nothing gets its kind or
# its research question instead, because either is more than nothing.
def _card_intention(text: str) -> str:
    for block in text.split("\n\n"):
        block = block.strip()
        if not block or block.startswith(("#", "-", "|", ">", "**Path", "**Protocol")):
            continue
        if block.startswith("**") and ":**" in block.split("\n")[0]:
            # A bolded field on its own, like "**Research question:** ..." —
            # keep what it says, without the label.
            return " ".join(block.split(":**", 1)[1].split())
        return " ".join(block.split())
    return _card_field(text, "Kind")


# The phrases a person uses when they write down what is still missing. These
# are the ones Andrew actually wrote in his own architecture document, and the
# list only grows by finding another one in a real document.
UNBUILT_PHRASES = (
    "still to be built and independently proven",
    "still to be built",
    "still to do",
    "not yet built",
    "remaining to build",
)


# Intention: THIS PROPOSES, IT DOES NOT WRITE. What a project's areas are is
# Andrew's to say, and a carry that quietly invented seven of them would be the
# 198,047 model-written tags all over again. It reads what he already wrote and
# hands it back for him to accept, change, or throw away.
def read_unbuilt(path: Path) -> list:
    """Candidate areas, read out of a sentence a person already wrote.

    Intention: the shape it handles is the shape found in the real document —
    a sentence naming several things, and a bullet list under a heading. It is
    deliberately narrow: a general parser for "what is missing" would be a
    machine for inventing work, which is the failure this whole tree is a
    reaction to.
    """
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found: list = []
    lowered = text.lower()
    for phrase in UNBUILT_PHRASES:
        at = lowered.find(phrase)
        if at < 0:
            continue
        after = text[at + len(phrase):]
        head, _, rest = after.partition("\n")
        # Intention: TWO SHAPES, AND WHICH ONE IS DECIDED BY THE LINE ITSELF.
        # "Still to do:" with nothing after it introduces a list; anything else
        # on the same line is a sentence. The first version read the sentence
        # first and swallowed a whole bullet list into one candidate, because
        # the first full stop was three lines further down.
        if head.strip(" :\t"):
            # A sentence: to the first full stop, or to the blank line that
            # ends the paragraph, whichever comes first.
            stop = after.find(".")
            gap = after.find("\n\n")
            end = min(x for x in (stop, gap, len(after)) if x >= 0)
            for part in _split_list(after[:end].lstrip(" :\n")):
                if part and part not in found:
                    found.append(part)
        else:
            for line in rest.splitlines():
                stripped = line.strip()
                if not stripped:
                    if found:
                        break
                    continue
                if not stripped.startswith(("-", "*")):
                    break
                item = " ".join(stripped.lstrip("-* ").split())
                if item and item not in found:
                    found.append(item)
        break
    return [{"name": _title(item), "intention": item} for item in found]


# Intention: "a, b, c, and d" is how a person writes a list inside a sentence.
# The Oxford comma and the trailing "and" are both handled because both appear
# in the document this was written against.
def _split_list(sentence: str) -> list:
    parts = []
    for chunk in sentence.replace("\n", " ").split(","):
        chunk = chunk.strip()
        if chunk.lower().startswith("and "):
            chunk = chunk[4:].strip()
        if chunk:
            parts.append(" ".join(chunk.split()))
    return parts


# Intention: a short name a person can type, from a sentence a person wrote.
# The whole sentence stays as the intention; this is only the handle.
def _title(intention: str) -> str:
    words = [word for word in str(intention).split() if word]
    skip = {"a", "an", "the", "and", "of", "for", "with", "that", "it"}
    kept = [word for word in words if word.lower() not in skip][:4]
    return " ".join(kept).strip(" ,.;:") or "unnamed area"
