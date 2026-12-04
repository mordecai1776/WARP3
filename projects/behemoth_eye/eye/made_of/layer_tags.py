# WARP3/projects/behemoth_eye/eye/made_of/layer_tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/layer_tags.py
#  Used by   : eye/made_of/tests/test_an_arrays_layers_are_formed_tags_that_hold_two_parts_and_read_back.py; the
#              layered lessons of docs/MADE_OF_PLAN.md (each tag one lesson through the warp's door, as a tag).
#  Uses      : eye/made_of/layers.py (layered, Whole - the layers found from the data); numpy; (stdlib) hashlib.
#  Description:
#    AN ARRAY'S LAYERS AS FORMED TAGS - the form text already has, for sound, pictures, video and any array.
#      * a layer's value is a tag named by what it is (the layer's place and width, and the value);
#      * a piece that comes back (a pair the warp's lifting made) is a tag that HOLDS ITS TWO PARTS BY NAME;
#      * what is left of a layer after lifting is paired up neighbour with neighbour, again and again, until one
#        tag holds the whole layer - so EVERY tag holds two parts and no tag is long;
#      * the whole array is a tag that holds its layers, coarsest first, each with its place and width.
#    A tag's name is made from the names of its parts, so THE SAME PIECE IS THE SAME TAG wherever it comes back -
#    in this array or any other read the same way - and is kept once. The array comes back from the tags alone,
#    exactly (`back`). Each tag is a formed tag ({name, weight, holds}) the web head reads as it reads any tag.
#    What it does not do yet, said so it is not mistaken for done: a picture is read row by row; nothing is
#    taught from these tags yet.
#  User intention (Andrew, 2026-12-03 17:29): "for text it is easy it does have that structure. We need to make
#    structures like that for the other modalities." (16:45): "TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB
#    TAGS".
# ============================================================================
"""An array's layers as formed tags: values, pairs that hold two parts by name, a layer, the whole; back exactly."""
from __future__ import annotations

import hashlib

import numpy as np

from . import layers

MARK = "ly"


def _named(said: str) -> str:
    """Intention: a tag's name from what it is made of - the same parts, the same name."""
    return f"<{MARK}:{hashlib.sha256(said.encode('ascii')).hexdigest()}>"


def _held(name: str, **beside) -> dict:
    """Intention: a part held by name alone - its own tag says what it is."""
    return {"name": name, "weight": 1.0, "holds": [], **beside}


def value_tag(shift: int, width: int, value: int) -> dict:
    """Intention: one value of one layer as a tag - named by the layer's place and width and the value, so the same
    value in the same layer is the same tag in every array; the value kept whole beside its weight."""
    return {"name": f"<{MARK}:{shift}:{width}:{int(value)}>", "weight": float(value), "holds": [],
            "made_of": "value", "value": int(value)}


def pair_tag(first: str, second: str, length: int) -> dict:
    """Intention: two parts side by side as one tag that holds them by name, and how many values it stands for."""
    return {"name": _named(f"{first}|{second}"), "weight": 1.0, "holds": [_held(first), _held(second)],
            "made_of": "pair", "length": int(length)}


class LayerTags:
    """Intention: one layer as tags - its values, the pairs its repeats made, and the pairs that gather what is
    left into one top tag."""

    def __init__(self, layer: layers.Layer, tags: dict, order: list) -> None:
        """Intention: the layer, and the book of tags and their order that every layer of the array shares."""
        self.layer = layer
        self.tags = tags
        self.order = order

    def _keep(self, tag: dict) -> str:
        """Intention: each distinct tag once, in the order it was first made (its parts are always before it)."""
        if tag["name"] not in self.tags:
            self.tags[tag["name"]] = tag
            self.order.append(tag["name"])
        return tag["name"]

    def _length(self, name: str) -> int:
        """Intention: how many values a tag stands for."""
        return self.tags[name].get("length", 1)

    def top(self) -> str:
        """Intention: the name of the one tag that holds the whole layer."""
        said = self.layer.said
        names = [self._keep(value_tag(self.layer.shift, self.layer.width, value)) for value in said.kinds.tolist()]
        for first, second in said.parts.tolist():
            pair = pair_tag(names[first], names[second], self._length(names[first]) + self._length(names[second]))
            names.append(self._keep(pair))
        row = [names[at] for at in said.left.tolist()]
        while len(row) > 1:   # Intention: neighbour with neighbour until one tag is left; an odd one out waits a turn.
            paired = [self._keep(pair_tag(row[at], row[at + 1], self._length(row[at]) + self._length(row[at + 1])))
                      for at in range(0, len(row) - 1, 2)]
            row = paired + row[len(row) - len(row) % 2:]
        return row[0]


def tag_tree(data) -> dict:
    """Intention: the whole array as tags - {"top", "tags": {name: tag}, "order": names with every part before
    what holds it}. The top tag holds the layers coarsest first and says the array's kind, shape and floor."""
    made = layers.layered(data)
    tags: dict = {}
    order: list = []
    holds = [_held(LayerTags(layer, tags, order).top(), shift=layer.shift, width=layer.width) for layer in made.layers]
    said = "|".join(f"{held['name']}@{held['shift']}:{held['width']}" for held in holds)
    whole = made.whole
    top = {"name": _named(f"{whole.dtype}|{whole.shape}|{int(whole.floor)}|{said}"), "weight": 1.0, "holds": holds,
           "made_of": "layers", "dtype": whole.dtype, "shape": list(whole.shape), "floor": int(whole.floor),
           "values": int(whole.values.size)}
    tags[top["name"]] = top
    order.append(top["name"])
    return {"top": top["name"], "tags": tags, "order": order}


def lessons(tree: dict) -> list:
    """Intention: the tags in the order to teach them - every part before what holds it, the whole last."""
    return [tree["tags"][name] for name in tree["order"]]


def _values(tree: dict, name: str) -> np.ndarray:
    """Intention: the run of values one layer's top tag stands for, read from the tags alone (no deep stack: the
    parts still to read wait in a list)."""
    out = []
    waiting = [name]
    while waiting:
        tag = tree["tags"][waiting.pop()]
        if tag["made_of"] == "value":
            out.append(tag["value"])
        else:
            waiting.extend(held["name"] for held in reversed(tag["holds"]))
    return np.asarray(out, dtype=np.uint64)


def back(tree: dict) -> np.ndarray:
    """Intention: the array made again from its tags alone, exactly - the check that this form loses nothing."""
    top = tree["tags"][tree["top"]]
    total = np.zeros((int(top["values"]),), dtype=np.uint64)
    for held in top["holds"]:
        total += _values(tree, held["name"]) << np.uint64(held["shift"])
    return layers.Whole.said(top["dtype"], top["shape"], top["floor"]).back(total)


def told(tree: dict) -> dict:
    """Intention: the tree in plain numbers - how many distinct tags of each make, and the values they stand for."""
    counts: dict = {}
    for tag in tree["tags"].values():
        counts[tag["made_of"]] = counts.get(tag["made_of"], 0) + 1
    return {"tags": len(tree["tags"]), "by_make": counts, "values": tree["tags"][tree["top"]]["values"]}
