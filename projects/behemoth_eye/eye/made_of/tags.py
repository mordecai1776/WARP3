# WARP3/projects/behemoth_eye/eye/made_of/tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tags.py
#  Used by   : eye/made_of/tests/test_any_input_is_a_tag_tree_the_network_can_read_and_reads_back_exactly.py; the
#              lessons of docs/MADE_OF_PLAN.md (each tag is one lesson through the warp's door, as a tag).
#  Uses      : eye/made_of/cut.py (levels - the input cut into its smaller things), eye/heads/shapes.py (Shape);
#              numpy; (stdlib) hashlib.
#  Description:
#    ANY INPUT AS A TREE OF FORMED TAGS - THE DEHYDRATED FORM THE NETWORK CAN READ. Looked at on 2026-12-03, a
#    kept picture's dehydrated tag held a hash, its shape, where its bytes lie in the tensor book and a flower
#    signature of fifteen numbers; a kept sound's held a hash, where its bytes lie, and three numbers (samples,
#    rate, length). What the thing IS was only in compressed bytes no network reads, so every lesson went round
#    the Eye's door as an array. Here the thing itself is the tags:
#      * the smallest pieces (cut.py: one glimpse of the head) are tags that HOLD THEIR VALUES - one token for
#        each value, named by its place in the piece, weighing what the value is;
#      * every larger piece is a tag that HOLDS ITS HALVES BY NAME, each with where in it that half sits;
#      * a piece's name is made from what it is (its kind of number, its shape, its bytes - or the names and
#        places of its halves), so THE SAME PIECE IS THE SAME TAG wherever it comes back, in this input or any
#        other, and is kept once.
#    That is the dehydrated form: each distinct piece once, the whole said by the pieces it is made of, and the
#    input comes back from the tags EXACTLY (`back`). And it is a form the web head reads as it reads every
#    formed tag ({name, weight, holds}), so it goes through the warp's door to the Eye as a tag.
#    What it does not do yet, said so it is not mistaken for done: two pieces that are nearly alike but not the
#    same get different names. Finding the kinds that are alike is the hidden finder's work (MADE_OF_PLAN stage 2).
#  User intention (Andrew, 2026-12-03 17:13): "ARE ALL OF THE MODALITIES BEING DEHYDRATED IN A CORRECT WHY WHERE
#    THEY CAN BE UNDERSTOOD BY THE NETWORK". (16:45): "TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS".
#    (2026-12-01 21:46): "the eye should only be able to learn on dehydrated tags".
# ============================================================================
"""An input as a tree of formed tags: pieces that hold their values, wholes that hold their halves by name."""
from __future__ import annotations

import hashlib

import numpy as np

from ..heads.shapes import Shape
from . import cut

MARK = "pc"


def _named(said: bytes) -> str:
    """Intention: a tag's name from what the piece is - the same bytes, the same name."""
    return f"<{MARK}:{hashlib.sha256(said).hexdigest()}>"


def leaf_tag(piece: cut.Piece) -> dict:
    """Intention: a smallest piece as a formed tag that holds its values - one token a value, named by its place
    in the piece (channel first), weighing the value itself; the piece's kind of number and shape beside it."""
    values = np.ascontiguousarray(piece.data)
    said = f"{values.dtype.str}|{','.join(str(n) for n in values.shape)}|".encode("ascii") + values.tobytes()
    holds = [{"name": ".".join(str(n) for n in place), "weight": float(values[place]), "holds": []}
             for place in np.ndindex(values.shape)]
    return {"name": _named(said), "weight": 1.0, "holds": holds, "made_of": "values",
            "dtype": values.dtype.str, "shape": [int(n) for n in values.shape]}


def whole_tag(piece: cut.Piece, halves: list) -> dict:
    """Intention: a larger piece as a formed tag that holds its halves by name, each with where in THIS piece it
    sits (so the piece can be put back together), and nothing of their values - those are the halves' own."""
    holds = []
    for half_piece, half_name in halves:
        where = [[start - own[0], stop - own[0]] for (start, stop), own in zip(half_piece.where, piece.where)]
        holds.append({"name": half_name, "weight": 1.0, "holds": [], "where": where})
    said = ("|".join(f"{held['name']}@{held['where']}" for held in holds)).encode("ascii")
    shape = [int(piece.data.shape[0])] + [int(stop - start) for start, stop in piece.where]
    return {"name": _named(said), "weight": 1.0, "holds": holds, "made_of": "halves",
            "dtype": np.asarray(piece.data).dtype.str, "shape": shape}


def tag_tree(data: np.ndarray, shape: Shape) -> dict:
    """Intention: the whole input as tags - {"top": the whole's name, "tags": {name: tag}, "order": names smallest
    first}. Each distinct piece is in `tags` once however often it comes back; `order` is the order to teach in,
    bottom up, the whole last."""
    made = cut.levels(data, shape)
    name_at: dict = {}
    tags: dict = {}
    order: list = []
    for at in range(len(made) - 1, -1, -1):
        for piece in made[at]:
            if piece.where in name_at:
                continue
            under = [] if at + 1 >= len(made) else [
                (half, name_at[half.where]) for half in cut.halves(piece, shape)]
            tag = whole_tag(piece, under) if under else leaf_tag(piece)
            name_at[piece.where] = tag["name"]
            if tag["name"] not in tags:
                tags[tag["name"]] = tag
                order.append(tag["name"])
    return {"top": name_at[made[0][0].where], "tags": tags, "order": order}


def lessons(tree: dict) -> list:
    """Intention: the tags in the order to teach them - the smallest things first, each once, the whole last."""
    return [tree["tags"][name] for name in tree["order"]]


def back(tree: dict, name: str = "") -> np.ndarray:
    """Intention: the input made again from its tags alone, exactly - the check that this form loses nothing."""
    tag = tree["tags"][name or tree["top"]]
    out = np.empty(tuple(tag["shape"]), dtype=np.dtype(tag["dtype"]))
    if tag["made_of"] == "values":
        for held in tag["holds"]:
            out[tuple(int(n) for n in held["name"].split("."))] = held["weight"]
        return out
    for held in tag["holds"]:
        take = (slice(None),) + tuple(slice(start, stop) for start, stop in held["where"])
        out[take] = back(tree, held["name"])
    return out


def kept_once(tree: dict) -> dict:
    """Intention: what keeping each piece once saved - the pieces the input has, and how many distinct ones."""
    def count(name: str) -> int:
        """Intention: how many pieces one tag stands for in the input - itself and every piece under it, repeats counted."""
        tag = tree["tags"][name]
        return 1 + (0 if tag["made_of"] == "values" else sum(count(held["name"]) for held in tag["holds"]))
    pieces = count(tree["top"])
    return {"pieces": pieces, "distinct": len(tree["tags"]), "kept_once_saved": pieces - len(tree["tags"])}
