# WARP3/projects/behemoth_eye/eye/tests/test_nested_saves_release_each_relation.py
#  Pathway   : projects/behemoth_eye/eye/tests/test_nested_saves_release_each_relation.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : eye/piece_json.py, eye/hierarchy/summary.py; json, torch.
#  Description: Nested hierarchy relations are serialized individually without changing their bytes.
#  User intention: Andrew, 2026-11-11: memory saved in the moment, in smaller parts.
import json
import importlib
from types import SimpleNamespace

import torch
import pytest

from projects.behemoth_eye.eye.piece_json import PieceJson, Sections
hierarchy_summary = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")


def test_nested_relations_are_never_serialized_as_one_list():
    rows = [["a", str(i), i / 100, 2.0] for i in range(100)]
    data = {"concepts": {"relations": rows}, "actions": {"relations": []}}
    pieces = list(PieceJson(data).pieces())
    assert b"".join(pieces) == json.dumps(data, ensure_ascii=False).encode()
    assert max(map(len, pieces)) < len(json.dumps(rows[0]).encode()) * 2


def test_nested_sections_consume_relations_only_as_they_are_written():
    seen = []

    def rows():
        for name in ("first", "second"):
            seen.append(name)
            yield [name, "other", 0.5, 1.0]

    value = Sections([("concepts", lambda: {"relations": rows()})])
    stream = PieceJson(value).pieces()
    written = []
    while not seen:
        written.append(next(stream))
    assert seen == ["first"]
    written.extend(stream)
    assert json.loads(b"".join(written)) == {
        "concepts": {"relations": [["first", "other", 0.5, 1.0], ["second", "other", 0.5, 1.0]]}}


def test_standing_rows_stream_in_the_original_order():
    table = {"stands": torch.tensor([[False, True, False], [True, False, True], [False, True, False]]),
             "value": torch.tensor([[0., .123456, 0.], [.123456, 0., -.654321], [0., -.654321, 0.]]),
             "shared": torch.ones((3, 3)) * 2.34}
    book = SimpleNamespace(train=SimpleNamespace(names=["a", "b", "c"]), table=lambda: table)
    expected = [["a", "b", .1235, 2.3], ["b", "c", -.6543, 2.3]]
    assert list(hierarchy_summary.each_standing(book)) == expected
    assert hierarchy_summary.standing(book) == expected


def test_carry_reads_no_old_relations_and_detects_other_writers(tmp_path):
    from projects.behemoth_eye.eye.hierarchy.carry import Carry
    from projects.behemoth_eye.eye.save_pace import ChangedFiles
    from warp2.record.kept_file import write_kept
    carry = Carry(tmp_path)
    data = {"concepts": {"relations": [["a", "b", 1., 2.]], "mixes": {"a": {"parts": {"b": 1.}}},
                          "mixes_left": ["b"], "mixes_sets": 3, "mixes_ended": 42., "sets": 3,
                          "space": {"current": False, "closest_real": .25}}, "actions": {"mixes": {}}}
    write_kept(carry.source, data)
    carry.write(data, ChangedFiles._digest_of_file(carry.source))

    def not_read():
        pytest.fail("the full hierarchy must not be read when its carry matches")

    before = carry.read(not_read)
    assert "relations" not in before["concepts"]
    assert before["concepts"]["mixes"] == data["concepts"]["mixes"]
    assert before["concepts"]["space"] == data["concepts"]["space"]
    assert before["concepts"]["mixes_left"] == ["b"]
    write_kept(carry.source, {"concepts": {"mixes": {"new": {}}}})
    assert carry.read(lambda: "new source read") == "new source read"


def test_carry_missing_migrates_and_corrupt_stops(tmp_path):
    from projects.behemoth_eye.eye.hierarchy.carry import Carry
    from warp2.record.kept_file import UnreadableKept
    carry = Carry(tmp_path)
    assert carry.read(lambda: "old source") == "old source"
    carry.path.write_text("{broken", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        carry.read(lambda: "must not replace unreadable state")
