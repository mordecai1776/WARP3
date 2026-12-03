# WARP3/warp2/work/side/tests/test_a_name_ask_keeps_its_receipt.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_name_ask_keeps_its_receipt.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye_names.py (EyeNames, AskReceipt);
#              (stdlib) json, types.
#  Description:
#    BUILD_LOG 2561. Each ask EyeNames makes of a model keeps a receipt: a
#    request id written to names_asking.json BEFORE the ask goes out (so a
#    long wait on the main lane is visible while it is still going), and
#    the same id with its seconds and outcome in names_asks.jsonl when it
#    ends. A failed ask is kept too, with its error. No torch is needed.
#    BUILD_LOG 2563 also checks a cut during the open-file write and an error
#    whose final cause would be lost under an arbitrary text limit.
#  User intention (Codex 757 via Muse 2997, on its merit): "bind the Eye
#    after_child naming request to a request ID and completion".
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.work.side.eye_names import EyeNames


class _Eye:
    """Intention: one synthetic found pair, and a vote box that never graduates."""

    def __init__(self) -> None:
        pair = SimpleNamespace(name="pair:x", kind="synthetic", holds={"red": 3, "round": 2}, found_in=[],
                               signature={}, pattern=None, near={})
        self.concepts = SimpleNamespace(pairs={pair.name: pair})
        self.votes = []

    def propose_name(self, pair, name, source):
        self.votes.append((pair, name, source))
        return None


class _Fleet:
    """Intention: models that look, while they are asked, for the open receipt."""

    def __init__(self, folder, fail=()) -> None:
        self.folder, self.fail, self.seen_open = folder, set(fail), []

    def names(self, kind: str = "") -> list:
        return ["a", "b"]

    def ask(self, name: str, prompt: str) -> str:
        opened = self.folder / "names_asking.json"
        self.seen_open.append(json.loads(opened.read_text(encoding="utf-8")) if opened.is_file() else None)
        if name in self.fail:
            raise TimeoutError("house did not answer")
        return "apple"


def _run(tmp_path, fail=()):
    folder = tmp_path / "state" / "models" / "eye"
    fleet = _Fleet(folder, fail)
    said = EyeNames(tmp_path / "state", SimpleNamespace(fleet=fleet)).run(_Eye())
    done = folder / "names_asks.jsonl"
    rows = [json.loads(l) for l in done.read_text(encoding="utf-8").splitlines()] if done.is_file() else []
    return said, fleet, folder, rows


def test_the_receipt_is_open_while_the_ask_waits_and_kept_when_it_ends(tmp_path):
    said, fleet, folder, rows = _run(tmp_path)
    opened = fleet.seen_open[0]
    assert opened is not None and opened["source"] == "a" and opened["pair"] == "pair:x"
    assert [r["request"] for r in rows] == [opened["request"]]
    assert rows[0]["outcome"] == "answered" and rows[0]["seconds"] >= 0
    assert said["votes"][0]["request"] == opened["request"]
    assert not (folder / "names_asking.json").exists()


def test_a_failed_ask_is_kept_with_its_error_and_the_next_one_has_its_own_id(tmp_path):
    said, fleet, folder, rows = _run(tmp_path, fail={"a"})
    assert [r["source"] for r in rows] == ["a", "b"]
    assert rows[0]["outcome"] == "error" and "house" in rows[0]["error"]
    assert rows[1]["outcome"] == "answered" and rows[0]["request"] != rows[1]["request"]
    assert said["votes"][0]["request"] == rows[0]["request"]


def test_a_cut_while_writing_a_new_open_receipt_keeps_the_previous_receipt(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 2563): a failed write cannot tear the open receipt a watcher is reading."""
    from pathlib import Path
    import pytest
    from warp2.work.side.eye_names import AskReceipt
    receipts = AskReceipt(tmp_path)
    previous = receipts.start("pair:previous", "old-model")
    write = Path.write_text

    def cut(path, text, *args, **kwargs):
        """Intention: simulate an interrupted write to either the old direct target or the new temporary file."""
        if path.name.startswith("names_asking.json"):
            write(path, "{cut", encoding="utf-8")
            raise OSError("interrupted write")
        return write(path, text, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", cut)
    with pytest.raises(OSError, match="interrupted write"):
        receipts.start("pair:new", "new-model")
    assert json.loads(receipts.open_path.read_text(encoding="utf-8")) == previous


def test_a_failed_ask_keeps_the_complete_error_in_its_receipt(tmp_path):
    """Intention (BUILD_LOG 2563): diagnostic evidence must retain the error's cause, including its final words."""
    from warp2.work.side.eye_names import AskReceipt
    receipts = AskReceipt(tmp_path)
    ask = receipts.start("pair:x", "model:x")
    error = "a long error " * 100 + "the cause at the end"
    done = receipts.end(ask, error)
    assert done["error"] == error
    assert json.loads(receipts.done_path.read_text(encoding="utf-8"))["error"] == error
