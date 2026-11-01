# WARP2/projects/behemoth_eye/eye/tests/test_compact_tags.py
# Pathway   : WARP2 / Eye / compact observation storage.
# Used by   : pytest.
# Uses      : eye/tags.py, heads/shapes.py, ladder/looks.py.
# Description: compact tag storage preserves individual observations and their exports.
# User intention: fit the image worker to available memory without discarding evidence.
from __future__ import annotations

from dataclasses import asdict

import torch

from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look
from behemoth_eye.eye.tags import TagLayer


def test_compact_tags_keep_every_observation_and_export():
    layer = TagLayer()
    shape = Shape(2, False)
    look = Look("data", 0, (0.5, 0.5), (1.0, 1.0), 0)
    for cycle in range(3):
        layer.add("cat#L0N1", look, shape, (8, 8), 0.2 + cycle,
                  "node:cat", cycle, node=True)
    assert len(layer.tags) == 3
    assert [tag.strength for tag in layer.tags] == [0.2, 1.2, 2.2]
    assert [tag.cycle for tag in layer.tags] == [0, 1, 2]
    assert [tag.as_dict() for tag in layer.tags] == [asdict(tag) for tag in layer.tags]
    assert layer._seen == {}
    exported = layer.tags[0].as_dict()
    exported["strength"] = 99
    assert layer.tags[0].strength == 0.2


def test_repeated_labels_do_not_merge_distinct_tags_or_places():
    layer = TagLayer()
    shape = Shape(2, False)
    for center, strength in [((0.0, 0.0), -0.5), ((1.0, 1.0), 0.7)]:
        layer.add("cat", Look("data", 0, center, (1.0, 1.0), 0),
                  shape, (8, 8), strength, "person", 0)
    assert len(layer._seen["data"]) == 2
    assert layer.tags[0].center != layer.tags[1].center
    assert layer.tags[0].strength == -0.5
    assert layer.tags[1].strength == 0.7


def test_batch_reads_match_each_look_with_mixed_sides_and_node_tags():
    layer = TagLayer()
    shapes = {"data": Shape(2, False), "meta": Shape(1, False), "empty": Shape(2, False)}
    for name, center, strength, node in [("cat", (0.0, 0.0), 0.5, False),
            ("cat", (1.0, 1.0), -0.2, False), ("dog", (3.0, 2.0), 0.7, False),
            ("node", (0.0, 0.0), 100.0, True)]:
        layer.add(name, Look("data", 0, center, (1.0, 1.0), 0), shapes["data"],
                  (8, 8), strength, "test", 0, node=node)
    layer.add("meta", Look("meta", 0, (0.5,), (1.0,), 0), shapes["meta"], (8,), 0.3, "test", 0)
    looks = [Look("data", 0, (0.5, 0.5), (1.0, 1.0), 0),
             Look("meta", 0, (2.0,), (1.0,), 0),
             Look("empty", 0, (0.0, 0.0), (1.0, 1.0), 0),
             Look("data", 0, (1e6, 1e6), (1.0, 1.0), 0)]
    expected = [layer.seen_by(look, shapes[look.side]) for look in looks]
    found = layer.seen_by_many(looks, shapes)
    for (vector, present), (old_vector, old_present) in zip(found, expected):
        torch.testing.assert_close(vector, old_vector, rtol=0, atol=0)
        assert present == old_present and "node" not in present
    assert found[-1][1] == {"cat": 0.0, "dog": 0.0}


def test_next_batch_sees_added_and_changed_observations():
    layer = TagLayer()
    shape = Shape(2, False)
    look = Look("data", 0, (0.5, 0.5), (1.0, 1.0), 0)
    tag = layer.add("cat", look, shape, (8, 8), 0.2, "test", 0)
    before = layer.seen_by_many([look], {"data": shape})[0][1]
    tag.center, tag.strength = (2.0, 2.0), 0.8
    layer.add("dog", look, shape, (8, 8), -0.3, "test", 1)
    vector, present = layer.seen_by_many([look], {"data": shape})[0]
    expected, expected_present = layer.seen_by(look, shape)
    assert present != before and present == expected_present
    torch.testing.assert_close(vector, expected, rtol=0, atol=0)
    assert layer.seen_by_many([], {}) == []


def test_batch_aggregation_preserves_interleaved_cancellation_and_name_order():
    """Intention: repeated positive/negative tags retain scalar addition order exactly."""
    layer, shape = TagLayer(), Shape(2, False)
    look = Look('data', 0, (.5, .5), (1., 1.), 0)
    for name, amount in [('b', 1e16), ('a', -1e16), ('b', 1.), ('a', -1.),
                         ('b', -1e16), ('a', 1e16), ('zero', -0.), ('b', .25)]:
        layer.add(name, look, shape, (8, 8), amount, 'isolated', 0)
    expected_vector, expected = layer.seen_by(look, shape)
    actual_vector, actual = layer.seen_by_many([look], {'data': shape})[0]
    assert list(actual) == list(expected) == ['b', 'a', 'zero']
    assert actual == expected == {'b': .25, 'a': 0., 'zero': 0.}
    torch.testing.assert_close(actual_vector, expected_vector, rtol=0, atol=0)


def test_large_repeated_multitag_batch_is_exact_and_retains_all_observations():
    """Intention: all names, signs and places match independent scalar reads."""
    layer, shape = TagLayer(), Shape(2, False)
    for i in range(4096):
        layer.add('name-' + str(i % 19), Look('data', 0, (i % 13, i % 17), (1., 1.), 0),
                  shape, (32, 32), (i % 23 - 11) / 11., 'isolated', i % 3)
    looks = [Look('data', 0, (i / 3., i / 5.), (1., 1.), 0) for i in range(9)]
    expected = [layer.seen_by(look, shape) for look in looks]
    actual = layer.seen_by_many(looks, {'data': shape})
    assert len(layer.tags) == len(layer._seen['data']) == 4096
    for (vector, present), (old_vector, old_present) in zip(actual, expected):
        assert present == old_present and list(present) == list(old_present)
        torch.testing.assert_close(vector, old_vector, rtol=0, atol=0)
