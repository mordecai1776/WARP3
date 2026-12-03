# Pathway: warp2/house/tests/test_an_adapter_keeps_the_bases_offload_folder.py
# Used by: pytest and CHECK_FIXES.bat.
# Uses: TextRunner and isolated loader stand-ins; no real model or live book.
# Intention: the adapter keeps the offload destination selected for its base,
# whether its weights come from the tensor book or its original file.
import types

import pytest

from warp2.house.text_runner import TextRunner


@pytest.mark.parametrize("from_book", [False, True])
def test_the_adapter_receives_the_bases_offload_folder(tmp_path, monkeypatch, from_book):
    """A disk-dispatched adapter must receive the base's actual folder and memory limits."""
    from warp2.room import split_load
    from warp2.house.held_small import text_base, adapter_on
    import sys

    folder = str(tmp_path / "offload" / "base")
    memory = {"cpu": 123456}
    calls = []
    model = types.SimpleNamespace(eval=lambda: None)

    def put_on(base, adapter, **limits):
        calls.append(limits)
        assert limits.get("offload_folder") == folder
        assert limits.get("max_memory") == memory
        return model

    def book_adapter(base, adapter, home, **limits):
        return put_on(base, adapter, **limits) if from_book else None

    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(float32="float32"))
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(
        AutoTokenizer=types.SimpleNamespace(from_pretrained=lambda *a, **k: object()),
        AutoModelForCausalLM=types.SimpleNamespace()))
    monkeypatch.setitem(sys.modules, "peft", types.SimpleNamespace(
        PeftModel=types.SimpleNamespace(from_pretrained=put_on)))
    monkeypatch.setattr(TextRunner, "_type", staticmethod(lambda: "float32"))
    monkeypatch.setattr(split_load, "placement", lambda *a: {
        "where": "card", "kwargs": {"max_memory": memory, "offload_folder": folder}})
    monkeypatch.setattr(text_base, "base_from_book", lambda *a: model)
    monkeypatch.setattr(adapter_on, "adapter_from_book", book_adapter)
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    (adapter / "adapter_config.json").write_text("{}", encoding="utf-8")
    runner = TextRunner(tmp_path / "base", adapter, small_home=tmp_path / "book")
    assert runner.load() is runner
    assert len(calls) == 1
