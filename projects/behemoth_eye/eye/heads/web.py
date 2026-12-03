# WARP3/projects/behemoth_eye/eye/heads/web.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/web.py
#  Used by   : heads/registry.py (the "web" head), heads/__init__.py,
#              eye/eye.py (placing tokens, a token's own piece),
#              eye/warp_eye.py (the WARP's parts); eye/tests.
#  Uses      : heads/tag_tokens.py (reading tags), heads/shapes.py,
#              heads/metadata.py, eye/step_room.py (the memory free, the
#              step's share), eye/ladder/values.py (what a cell costs);
#              numpy; (stdlib) re, math, dataclasses.
#  Description:
#    The web head: every input is a web of tag-tokens, seen as one picture.
#      * Formed tags: each tag is a token. What it holds, what it says and
#        why (each word a token), and the tags it links to by name are all
#        joined to it in the web.
#      * Plain text and code, the same way: each word or symbol is a token,
#        joined to the one after it; the first token of a line holds the
#        rest of its line, and a line holds the lines indented under it —
#        so code's blocks and a text's indented parts are its structure.
#      * Named numbers ({name: value}, the WARP's records): each a token
#        with that weight, nothing joined.
#    The picture is a link grid. The tokens run along both sides in reading
#    order; channel 0 holds each token's own weight on the diagonal, and one
#    more channel for each kind of joining that is there (holds, next,
#    says, why, link) holds how strongly the row's token is joined to the
#    column's. A token's place is its block — itself and everything it
#    holds — so a coarse look sees a tag and a closer look sees inside it.
#    Each token's name is put on its place in the tag layer (placed), and
#    along its row and its column (lines), so its identity goes in with the
#    data and every joining is seen with both of the tokens it joins. A
#    tag's links by name are only the most dominant for the piece
#    (`dominant`). Everything else (what each token is,
#    the exact text, every key a tag carried) is on the metadata side, and
#    the input comes back exactly as it was given.
#    The grid holds every link exactly, so it grows with the square of the
#    number of tokens (a thousand tokens: a million numbers a channel).
#    BUILD_LOG 936: THE DESIGN IS ITS OWN LIMIT. A token's place is its
#    block, so a coarse look sees a tag and a closer look sees inside it —
#    and when a web has more tokens than the room there is for the grid
#    (step_room: half of the memory free, over what the value ladder costs a
#    cell), the deepest blocks are folded into what holds them (a tag's words
#    into the tag, a line's words into its first token, then held tags into
#    their holders) until the grid fits. Measured 2026-10-29: a graded answer
#    block of 16,833 tokens asked for a (3, 16833, 16833) grid, 3.17 GiB for
#    one of the ladder's temporaries alone, and train_pairs ended in a
#    MemoryError. Nothing is cut: a folded token keeps the words' weight and
#    places (`folded` says how many), a text comes back whole from the
#    metadata side, and tags come back whole as long as only words folded
#    (a held tag folded into its holder is in the holder's weight).
#  User intention (Andrew, 2026-09-19): "tags are tokens". "We should make
#    all of that a web and have that web as the imput as a image like what
#    was described for text and code same as plain text." "Just make that
#    part what you think would be best".
# ============================================================================
"""Tags, text and code as one web of tag-tokens, seen as a link grid."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from .metadata import Metadata, Origin
from .shapes import Shape
from .tag_tokens import tokens_of

WEB = "web"

# Intention: the kinds of joining, in the order their channels come.
KINDS = ("holds", "next", "says", "why", "link")

# Intention: a word (letters, digits, underscore — any language) or any one
# other symbol; spaces only separate. The exact text is kept whole in the
# record, so nothing is lost by splitting it.
TOKEN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


@dataclass
class Node:
    """One token of the web.

    Intention: `kind` is "tag" or "word"; `end` is the last token of its
    block (itself and all it holds); `rest` is everything else a tag
    carried; `where` is a word's place in its text.
    """

    name: str
    weight: float
    kind: str
    depth: int
    end: int
    rest: dict = field(default_factory=dict)
    where: list = field(default_factory=list)
    # Intention (BUILD_LOG 936): how many tokens of its block were folded into this one.
    folded: int = 0

    def record(self) -> dict:
        """Intention: the token as plain data, for the metadata side."""
        out = {"name": self.name, "kind": self.kind, "depth": self.depth, "end": self.end,
               "rest": dict(self.rest), "where": list(self.where)}
        if self.folded:
            out["folded"] = int(self.folded)
        return out


class Web:
    """Tokens in reading order and the joinings between them."""

    def __init__(self) -> None:
        """Intention: an empty web."""
        self.nodes: list = []
        self.edges: dict = {}

    def add(self, name: str, weight: float, kind: str, depth: int, rest: dict = None,
            where: list = ()) -> int:
        """Intention: one more token; its block is itself until it holds something."""
        self.nodes.append(Node(str(name), float(weight), str(kind), int(depth), len(self.nodes),
                               dict(rest or {}), list(where)))
        return len(self.nodes) - 1

    def join(self, a: int, b: int, kind: str, weight: float = 1.0) -> None:
        """Intention: token a joined to token b by one kind of joining; joining twice adds up."""
        key = (int(a), int(b), str(kind))
        self.edges[key] = self.edges.get(key, 0.0) + float(weight)

    def kinds(self) -> list:
        """Intention: the kinds of joining this web has, in channel order."""
        present = {k for _, _, k in self.edges}
        return [k for k in KINDS if k in present]

    # Intention (BUILD_LOG 936): the joinings that make a block — what a token holds, says and why.
    BLOCK = ("holds", "says", "why")

    def holders(self) -> list:
        """Intention: for each token, the token whose block it is in (the one that holds it, or says it, or why),
        or None at the top; the first such joining in reading order counts."""
        out = [None] * len(self.nodes)
        for (a, b, kind) in sorted(self.edges, key=lambda e: (e[1], e[0])):
            if kind in self.BLOCK and a != b and out[b] is None:
                out[b] = a
        return out

    def heights(self) -> list:
        """Intention: how deep in the blocks each token sits — a top token 0, what it holds 1, and so on; a loop
        of holders (never made by the readers) counts as the top."""
        holders, out = self.holders(), [None] * len(self.nodes)
        for start in range(len(self.nodes)):
            chain, i = [], start
            while out[i] is None and holders[i] is not None and i not in chain:
                chain.append(i)
                i = holders[i]
            base = out[i] if out[i] is not None else 0
            for k, j in enumerate(reversed(chain)):
                out[j] = base + k + 1
            if out[start] is None:
                out[start] = 0
        return out

    def folded(self, limit: int) -> "Web":
        """Intention (BUILD_LOG 936): this web with at most `limit` tokens — the deepest blocks folded into what holds
        them, the words of a depth before its tags, one depth at a time, until it fits; itself when it already does;
        the top tokens at the least (what is at the top is never folded, so a long flat text keeps every word)."""
        web = self
        while len(web.nodes) > int(limit):
            heights = web.heights()
            deepest = max(heights) if heights else 0
            if deepest <= 0:
                break
            words = [i for i, h in enumerate(heights) if h == deepest and web.nodes[i].kind == "word"]
            web = web._fold(set(words) if words else {i for i, h in enumerate(heights) if h == deepest})
        return web

    def _fold(self, gone: set) -> "Web":
        """Intention: every token in `gone` folded into its holder: the holder takes its weight, its places and its
        joinings; a joining that would join a token to itself is gone (it was inside the block)."""
        holders, new, place = self.holders(), Web(), []
        for i, node in enumerate(self.nodes):
            if i in gone and holders[i] is not None:
                place.append(None)
            else:
                place.append(len(new.nodes))
                new.nodes.append(Node(node.name, node.weight, node.kind, node.depth, node.end,
                                      dict(node.rest), list(node.where), node.folded))
        for i in sorted(gone):
            holder = holders[i]
            while holder is not None and place[holder] is None:
                holder = holders[holder]
            if holder is None:
                continue
            place[i] = place[holder]
            kept = new.nodes[place[holder]]
            kept.weight += self.nodes[i].weight
            kept.where.extend(self.nodes[i].where)
            kept.folded += 1 + self.nodes[i].folded
        for (a, b, kind), w in self.edges.items():
            if place[a] is None or place[b] is None or place[a] == place[b]:
                continue
            new.join(place[a], place[b], kind, w)
        for node in new.nodes:
            if 0 <= node.end < len(place) and place[node.end] is not None:
                node.end = place[node.end]
        return new

    def image(self) -> np.ndarray:
        """Intention: the link grid — (1 + kinds present, tokens, tokens); one empty point when there are no tokens."""
        n = len(self.nodes)
        kinds = self.kinds()
        if n == 0:
            return np.zeros((1, 1, 1), dtype=np.float32)
        out = np.zeros((1 + len(kinds), n, n), dtype=np.float32)
        for i, node in enumerate(self.nodes):
            out[0, i, i] = node.weight
        for (a, b, kind), w in self.edges.items():
            out[1 + kinds.index(kind), a, b] = w
        return out


def cell_bytes() -> int:
    """Intention (BUILD_LOG 936): what one cell of the grid costs at the value ladder's peak — the grid's float32 and
    every array `ladder/values._split_fast` and `_trimmed` hold at once for it, summed from their own dtypes, so the
    figure follows the code, not a number set here."""
    peak = (np.dtype(np.float32),                      # the grid itself
            np.dtype(np.float64), np.dtype(bool),      # wide, finite
            np.dtype(np.float64), np.dtype(np.int32),  # frexp: mant, expo
            np.dtype(np.float64), np.dtype(np.int64),  # ldexp, its int64
            np.dtype(np.int64),                        # expo - 53 as int64
            np.dtype(np.int64), np.dtype(np.float64),  # low, abs(low) as float
            np.dtype(np.int32), np.dtype(np.int64),    # bits, zeros
            np.dtype(np.int64), np.dtype(np.int64))    # mant >> zeros, expo + zeros
    return sum(d.itemsize for d in peak)


def tokens_room(channels: int) -> int:
    """Intention (BUILD_LOG 936): how many tokens the grid may have — the step's share of the memory free now
    (step_room: half), over what each cell costs across the channels, square-rooted; never below one."""
    from ..step_room import SHARE, machine_free
    cells = float(SHARE) * float(machine_free()) / (max(1, int(channels)) * cell_bytes())
    return max(1, int(math.sqrt(max(0.0, cells))))


def _words(web: Web, text: str, depth: int, kind: str, offset: int = 0) -> list:
    """Intention: every word and symbol of a text as tokens, each joined to the next."""
    made = []
    for m in TOKEN.finditer(str(text)):
        made.append(web.add(m.group(), 1.0, "word", depth, {"from": kind},
                            [offset + m.start(), offset + m.end()]))
        if len(made) > 1:
            web.join(made[-2], made[-1], "next")
    return made


def from_tags(tags) -> tuple:
    """Formed tags (or named numbers) as a web, and the form they came in.

    Intention: a tag is a token; what it says and why are its words, joined
    to it; what it holds is joined to it and sits inside its block; a
    tag's `links` (names of other tags) join it to every tag of that name.
    Top-level tags given as a list follow each other; named numbers do not.
    """
    tokens, form = tokens_of(tags)
    web = Web()

    # Intention: one tag into the web, with its words (says, why) and every tag it holds, so the block of a tag ends after its last held tag.
    def walk(token, depth: int) -> int:
        i = web.add(token.name, token.weight, "tag", depth, token.rest)
        for kind in ("says", "why"):
            for w in _words(web, token.rest.get(kind, "") or "", depth + 1, kind):
                web.join(i, w, kind)
        for held in token.holds:
            web.join(i, walk(held, depth + 1), "holds")
        web.nodes[i].end = len(web.nodes) - 1
        return i

    roots = [walk(t, 0) for t in tokens]
    if form in ("tags", "dehydrated web tags", "dehydrated entries", "dehydrated tags"):
        for a, b in zip(roots, roots[1:]):
            web.join(a, b, "next")
    by_name: dict = {}
    for i, node in enumerate(web.nodes):
        if node.kind == "tag":
            by_name.setdefault(node.name, []).append(i)
    for i, node in enumerate(web.nodes):
        if node.kind != "tag":
            continue
        offered: dict = {}
        for target in node.rest.get("links") or []:
            for j in by_name.get(str(target), []):
                offered[j] = offered.get(j, 0.0) + abs(web.nodes[j].weight)
        for j, strength in dominant(offered).items():
            web.join(i, j, "link", strength)
    return web, form


def dominant(offered: dict) -> dict:
    """The most dominant of one token's links, for this situation.

    Intention: a tag in the KG can link to a great many others; the web
    keeps only the ones that dominate here. How strong a link is comes from
    the piece itself — how heavy the tag it reaches is here, and how often
    it is named. How many dominate is the effective number of links (the
    square of the total over the sum of squares): one link far stronger
    than the rest counts as about one, equal links count as all of them.
    That many of the strongest are kept — no number is set. Every name a
    tag linked to is still kept whole on the metadata side.
    """
    live = {j: w for j, w in offered.items() if w > 0.0}
    if not live:
        return {}
    total, squares = sum(live.values()), sum(w * w for w in live.values())
    keep = max(1, int(round(total * total / squares)))
    return dict(sorted(live.items(), key=lambda kv: (-kv[1], kv[0]))[:keep])


def from_text(text: str) -> Web:
    """Plain text or code as a web.

    Intention: each word or symbol is a token joined to the next; the first
    token of a line holds the rest of the line, and holds the first token
    of every line indented under it, so a block (a function's body, an
    indented list) sits inside the line that opens it.
    """
    web = Web()
    open_lines: list = []
    offset, previous = 0, None
    for line in str(text).split("\n"):
        found = list(TOKEN.finditer(line))
        if found:
            indent = len(line) - len(line.lstrip())
            while open_lines and open_lines[-1][0] >= indent:
                _, first = open_lines.pop()
                web.nodes[first].end = len(web.nodes) - 1
            depth = len(open_lines)
            first = None
            for m in found:
                i = web.add(m.group(), 1.0, "word", depth, {}, [offset + m.start(), offset + m.end()])
                if previous is not None:
                    web.join(previous, i, "next")
                previous = i
                if first is None:
                    first = i
                    if open_lines:
                        web.join(open_lines[-1][1], first, "holds")
                else:
                    web.join(first, i, "holds")
            open_lines.append((indent, first))
        offset += len(line) + 1
    while open_lines:
        _, first = open_lines.pop()
        web.nodes[first].end = len(web.nodes) - 1
    return web


def rebuilt(records: list, weights) -> list:
    """Intention: the nested tags back from the web's tag tokens, with the weights the data now holds (their words were only a way of seeing what they say)."""
    top: list = []
    stack: list = []
    for record, weight in zip(records, weights):
        if record["kind"] != "tag":
            continue
        formed = {**record["rest"], "name": record["name"], "weight": float(weight), "holds": []}
        while stack and stack[-1][0] >= record["depth"]:
            stack.pop()
        (stack[-1][1]["holds"] if stack else top).append(formed)
        stack.append((record["depth"], formed))
    return top


class WebReader:
    """Tags, text or code to the link grid, and back."""

    modality, shape = WEB, Shape(2, False)

    def read(self, source, origin: Origin | None = None) -> tuple:
        """Intention: a string is text (or code); anything else is tags or named numbers."""
        if isinstance(source, str):
            return self.of_web(from_text(source), "text", origin, text=source)
        web, form = from_tags(source)
        return self.of_web(web, form, origin)

    def of_web(self, web: Web, form: str, origin: Origin | None = None, text: str = None) -> tuple:
        """Intention: a web already made, as (data, record) — folded to the room there is for its grid (BUILD_LOG 936)."""
        whole = len(web.nodes)
        web = web.folded(tokens_room(1 + len(web.kinds())))
        data = web.image()
        extra = {"nodes": [n.record() for n in web.nodes], "kinds": web.kinds(), "form": str(form)}
        if len(web.nodes) < whole:
            extra["tokens_whole"] = int(whole)
        if text is not None:
            extra["text"] = text
        meta = Metadata(self.modality, self.shape.name(), list(data.shape), "float32",
                        units="token weight on the diagonal; joining strength by kind",
                        origin=origin or Origin(), extra=extra)
        return data, meta

    def write(self, data, meta: Metadata):
        """Intention: the input back in the form it came in, with the weights the data now holds."""
        records = meta.extra.get("nodes", [])
        weights = [float(np.asarray(data)[0, i, i]) for i in range(len(records))]
        form = meta.extra.get("form")
        if form == "text":
            return meta.extra["text"]
        if form == "named numbers":
            return {r["name"]: w for r, w in zip(records, weights)}
        if form == "piece":
            return [(r["name"], w) for r, w in zip(records, weights)]
        if form == "dehydrated web tag":
            return next((r["rest"]["dehydrated_web_tag"] for r in records if "dehydrated_web_tag" in r.get("rest", {})), {})
        if form == "dehydrated web tags":
            return [r["rest"]["dehydrated_web_tag"] for r in records if "dehydrated_web_tag" in r.get("rest", {})]
        if form == "dehydrated entry":
            return next((r["rest"]["dehydrated_entry"] for r in records if "dehydrated_entry" in r.get("rest", {})), {})
        if form == "dehydrated entries":
            return [r["rest"]["dehydrated_entry"] for r in records if "dehydrated_entry" in r.get("rest", {})]
        if form == "dehydrated media tag":
            return next((r["rest"]["dehydrated_media_tag"] for r in records if "dehydrated_media_tag" in r.get("rest", {})), {})
        if form == "dehydrated media tags":
            return [r["rest"]["dehydrated_media_tag"] for r in records if "dehydrated_media_tag" in r.get("rest", {})]
        if form == "dehydrated tags":
            return next((r["rest"]["dehydrated_tags"] for r in records if "dehydrated_tags" in r.get("rest", {})), [])
        tags = rebuilt(records, weights)
        return tags[0] if form == "one tag" and tags else tags


def lines(taken) -> list:
    """Every token's row and column, named for it: (name, center, span, strength).

    Intention: a joining at (row i, column j) is seen with the token it
    comes from along the row and the token it reaches along the column —
    the same concept under the same token on one side and a different
    token on the other. Each token's name lies along its row and its
    column, across the whole grid.
    """
    if taken.modality != WEB:
        return []
    data = np.asarray(taken.data)
    records = taken.metadata.extra.get("nodes", [])
    n = float(len(records))
    out = []
    for i, r in enumerate(records):
        middle, size = (i + r["end"]) / 2.0, float(r["end"] - i + 1)
        whole, strength = (n - 1) / 2.0, float(data[0, i, i])
        out.append((r["name"], (middle, whole), (size, n), strength))
        out.append((r["name"], (whole, middle), (n, size), strength))
    return out


def placed(taken) -> list:
    """Intention: every token of a web piece as (name, center, span, strength) — its name on its block, before the Eye looks."""
    if taken.modality != WEB:
        return []
    data = np.asarray(taken.data)
    out = []
    for i, r in enumerate(taken.metadata.extra.get("nodes", [])):
        middle, size = (i + r["end"]) / 2.0, float(r["end"] - i + 1)
        out.append((r["name"], (middle, middle), (size, size), float(data[0, i, i])))
    return out


def neighbourhood(taken, i: int, reader: WebReader) -> tuple:
    """A token's own piece: the token and every token joined to it, with the joinings between them.

    Intention: what a synthetic pair is trained from — the token as it was
    given, among what it was given with.
    """
    data = np.asarray(taken.data)
    records = taken.metadata.extra["nodes"]
    kinds = taken.metadata.extra["kinds"]
    near = sorted({int(i)} | {int(j) for j in np.nonzero(np.abs(data[1:, i, :]).sum(axis=0)
                                                         + np.abs(data[1:, :, i]).sum(axis=0))[0]})
    web = Web()
    where = {}
    for j in near:
        r = records[j]
        where[j] = web.add(r["name"], float(data[0, j, j]), r["kind"], 0, r["rest"], r["where"])
    for c, kind in enumerate(kinds):
        for a in near:
            for b in near:
                if data[1 + c, a, b]:
                    web.join(where[a], where[b], kind, float(data[1 + c, a, b]))
    return reader.of_web(web, "piece", taken.metadata.origin)
