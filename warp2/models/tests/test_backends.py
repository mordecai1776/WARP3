# WARP2/warp2/models/tests/test_backends.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_backends.py
#  Used by   : pytest.
#  Uses      : warp2/models/backends.py.
#  Description:
#    The adapters held to one rule: a model that could not be asked is a
#    different fact from a model that answered badly, and the fleet's
#    scoreboard depends on the two being told apart here.
#  User intention (Andrew):
#    The models run locally, and nothing here may be required for the rest of
#    the tree to be testable.
# ============================================================================
from __future__ import annotations

import sys

import pytest

from warp2.models.backends import Unreachable, _first_text, command_model, http_model


def test_the_answer_is_found_whatever_the_runner_wrapped_it_in():
    """Intention: every local runner uses a slightly different envelope and
    they all change. One reader that looks in the known places and gives up
    honestly beats a parser per runner that has to be maintained per runner."""
    assert _first_text({"choices": [{"message": {"content": "one"}}]}) == "one"
    assert _first_text({"choices": [{"text": "two"}]}) == "two"
    assert _first_text({"message": {"content": "three"}}) == "three"
    assert _first_text({"response": "four"}) == "four"
    assert _first_text({"nothing": "useful"}) == ""


def test_a_command_model_answers_on_its_standard_output():
    # Intention: the fall-back that always works. A script that reads a prompt
    # and writes an answer is enough to be a model.
    ask = command_model([sys.executable, "-c",
                         "import sys; sys.stdout.write(sys.stdin.read().upper())"],
                        name="shouty")
    assert ask("hello") == "HELLO"


def test_a_model_that_cannot_be_asked_says_so_rather_than_answering_nothing():
    """THE DISTINCTION THE SCOREBOARD DEPENDS ON.

    Intention: the fleet scores "did not answer" differently from "answered
    badly", and it can only do that if the two are distinguishable here. A
    backend returning "" on a connection failure has told the scoreboard the
    model produced an empty file, which is a different fact about a different
    thing.
    """
    ask = command_model([sys.executable, "-c", "import sys; sys.exit(3)"], name="cross")
    with pytest.raises(Unreachable):
        ask("hello")

    missing = command_model(["a-command-that-is-not-here"], name="ghost")
    with pytest.raises(Unreachable):
        missing("hello")

    offline = http_model("http://127.0.0.1:1/v1/chat/completions", "nobody", timeout=1.0)
    with pytest.raises(Unreachable):
        offline("hello")


def test_a_model_that_will_not_stop_is_abandoned():
    # Intention: WARP recorded a 1,176-second deadline overrun. A number that
    # large is not a timeout; it is a decision to wait forever with extra steps.
    ask = command_model([sys.executable, "-c", "import time; time.sleep(30)"],
                        name="dawdler", timeout=1.0)
    with pytest.raises(Unreachable) as raised:
        ask("hello")
    assert "did not answer" in str(raised.value)


def test_an_answer_that_does_not_stop_is_cut():
    # Intention: a file is a file. An answer ten times that size is a model
    # that has not stopped, and taking it whole spends memory to no purpose.
    from warp2.models import backends
    ask = command_model([sys.executable, "-c",
                         "import sys; sys.stdout.write('x' * 100000)"], name="long")
    assert len(ask("hello")) == int(backends.MAX_CHARS)


def test_every_backend_bounds_how_long_one_answer_may_take():
    """THE BOUND THAT WAS DECLARED AND NEVER APPLIED.

    Intention: `http_model` and `command_model` both open with
    `seconds = float(timeout or ASK_SECONDS)`; `direct_model` took `timeout`
    and dropped it, and every model in Andrew's roster is `direct` — so the
    180-second bound this module declares had never applied to a single call he
    made. MEASURED 2026-09-05: a `do_work` begun at 01:30:18 was still running
    67 minutes later, holding the machine, with nothing able to interrupt it.
    """
    import inspect
    from warp2.models import backends

    for maker in (backends.http_model, backends.command_model, backends.direct_model):
        body = inspect.getsource(maker)
        assert "timeout or ASK_SECONDS" in body, (
            f"{maker.__name__} does not bound how long an answer may take")


def test_the_time_bound_is_asked_for_in_a_way_this_install_understands():
    """Intention: a backend that raises on an unknown keyword would take every
    model on the machine down with it, so the way of asking is checked for
    rather than assumed — and when it cannot be expressed at all, nothing is
    passed rather than something pretended."""
    from warp2.models.backends import _bounded_by_time

    assert _bounded_by_time(0) == {}
    assert _bounded_by_time(-5) == {}
    asked = _bounded_by_time(30.0)
    assert isinstance(asked, dict)
    if asked:
        assert "max_time" in asked or "stopping_criteria" in asked
        if "max_time" in asked:
            assert asked["max_time"] == 30.0


def test_a_trained_adapter_is_found_from_the_tree_not_the_working_directory(tmp_path, monkeypatch):
    """Intention: `Path("state") / "checkpoints"` was read here for months. A
    relative path resolves against the WORKING DIRECTORY, so a run started
    from anywhere but the tree found no checkpoint, attached no adapter, and
    said nothing — the model answered as its untrained self and every record
    of the run looked normal. The tree knows where it is.
    """
    import os
    from warp2.models.backends import newest_adapter

    tree = tmp_path / "tree"
    home = tree / "state" / "checkpoints" / "coder"
    # Intention: A FOLDER IS NOT AN ADAPTER. This made two empty directories,
    # and `newest_adapter` has since been taught to skip anything without
    # `adapter_config.json` and real weight bytes — which is the behaviour this
    # file's own sibling test asserts, two tests down ("a folder of checkpoint
    # metadata is not an adapter"). So the setup was stale, not the code, and
    # the test has been asking for the exact bug the code was fixed to stop.
    for leaf in ("checkpoint-2", "checkpoint-10"):
        (home / leaf).mkdir(parents=True, exist_ok=True)
        (home / leaf / "adapter_config.json").write_text("{}", encoding="utf-8")
        (home / leaf / "adapter_model.safetensors").write_text("{}", encoding="utf-8")

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    found = newest_adapter("coder", base=tree)
    assert found.endswith("checkpoint-2") or found.endswith("checkpoint-10")
    assert os.path.isabs(found), "an adapter is named absolutely or it is named twice"
    assert newest_adapter("never-trained", base=tree) == ""

    # And the real resolver does not read the working directory at all.
    import inspect
    from warp2.models import backends
    body = inspect.getsource(backends.newest_adapter)
    assert 'Path("state")' not in body


def test_an_adapter_that_cannot_be_read_is_named_not_swallowed():
    """Intention: WARP once shipped a LoRA equip path that never worked, because
    it looked for `adapter_weights.pt` while the trainer wrote `adapter.pt`.
    A silent `except Exception: pass` is what let that stand for weeks.
    """
    import inspect
    from warp2.models import backends

    body = inspect.getsource(backends.direct_model)
    attach = body[body.index("target_adapter"):]
    assert "except Exception:" not in attach, (
        "a failure to attach a trained adapter is swallowed")
    assert "Unreachable" in attach, "nothing says the adapter could not be attached"


def test_adapter_is_loadable_wants_the_configuration_and_the_weights(tmp_path):
    """CHANGED 2026-09-11, and the old rule is the reason.

    It used to accept ANY ONE of the three names, so a folder holding a
    configuration and no weights was "loadable". `PeftModel.from_pretrained`
    needs both, so that answer was never true — and once a failed attach
    started raising `Unreachable` rather than passing in silence, it stopped
    being a harmless overstatement: a half-written checkpoint folder turns
    into a model that cannot be asked at all. A configuration says what the
    adapter WOULD be; the weights are the adapter.
    """
    from warp2.models.backends import adapter_is_loadable

    empty = tmp_path / "empty"
    empty.mkdir()
    assert adapter_is_loadable(str(empty)) is False
    assert adapter_is_loadable(str(tmp_path / "not-there")) is False

    # Either weights file, but the configuration has to be there as well.
    for leaf in ("adapter_model.safetensors", "adapter_model.bin"):
        both = tmp_path / leaf.replace(".", "_")
        both.mkdir()
        (both / leaf).write_text("{}", encoding="utf-8")
        assert adapter_is_loadable(str(both)) is False, f"{leaf} with no config"
        (both / "adapter_config.json").write_text("{}", encoding="utf-8")
        assert adapter_is_loadable(str(both)) is True, leaf

    # A configuration on its own is not an adapter. MEASURED on Andrew's disk:
    # state/checkpoints/qwen3-1.7b/checkpoint-0003 holds checkpoint.json and
    # nothing else, and the folder that holds the trained 6.4 MB adapter is
    # adapter-1788983013074830200 beside it.
    alone = tmp_path / "config_only"
    alone.mkdir()
    (alone / "adapter_config.json").write_text("{}", encoding="utf-8")
    assert adapter_is_loadable(str(alone)) is False


def test_the_newest_adapter_is_found_by_what_it_holds_not_what_it_is_called(tmp_path):
    """THE DEFECT THIS REPLACED, TAKEN FROM THE REAL TREE.

    `newest_adapter` globbed `checkpoint-*`. On Andrew's disk the trainer
    writes the adapter to `adapter-<time_ns>/` while `CheckpointManager` writes
    `checkpoint-<epoch>/checkpoint.json` and nothing else — so the glob
    returned a folder with no weights in it, the caller raised, and the model
    stopped loading while the trained adapter sat one folder away. No name is
    matched now and no name is sorted: every folder is asked what it holds.
    """
    from warp2.models.backends import newest_adapter

    home = tmp_path / "state" / "checkpoints" / "qwen3-1.7b"
    (home / "checkpoint-0001").mkdir(parents=True)
    (home / "checkpoint-0001" / "checkpoint.json").write_text("{}", encoding="utf-8")
    (home / "checkpoint-0003").mkdir()
    (home / "checkpoint-0003" / "checkpoint.json").write_text("{}", encoding="utf-8")
    assert newest_adapter("qwen3-1.7b", base=tmp_path) == "", (
        "a folder of checkpoint metadata is not an adapter")

    real = home / "adapter-1788983013074830200"
    real.mkdir()
    (real / "adapter_config.json").write_text("{}", encoding="utf-8")
    (real / "adapter_model.safetensors").write_text("{}", encoding="utf-8")
    assert newest_adapter("qwen3-1.7b", base=tmp_path) == str(real)

    # And the newest of the ones that DO hold an adapter wins, by its own
    # modification time — never by where its name falls in a sort, which is how
    # checkpoint-10 used to come before checkpoint-9.
    import os
    newer = home / "adapter-1788983099999999999"
    newer.mkdir()
    (newer / "adapter_config.json").write_text("{}", encoding="utf-8")
    (newer / "adapter_model.safetensors").write_text("{}", encoding="utf-8")
    os.utime(real / "adapter_model.safetensors", (1, 1))
    assert newest_adapter("qwen3-1.7b", base=tmp_path) == str(newer)

    # And by when its WEIGHTS were made, not when its folder last changed.
    # Measured 2026-09-23: a checkpoint.json rewritten beside a 09-13 adapter
    # made that folder the newest, and the live model loaded the old weights.
    (real / "checkpoint.json").write_text("{}", encoding="utf-8")
    os.utime(newer / "adapter_model.safetensors", (2, 2))
    os.utime(real / "adapter_model.safetensors", (1, 1))
    os.utime(newer, (2, 2))
    assert newest_adapter("qwen3-1.7b", base=tmp_path) == str(newer)

    assert newest_adapter("no-such-model", base=tmp_path) == ""


def test_an_answer_that_never_ends_is_ended():
    """MEASURED ON ANDREW'S RECORD, 2026-09-12: 6,774 SECONDS FOR ONE ANSWER.

    Intention: `urlopen(..., timeout=seconds)` bounds ONE socket operation, not
    the exchange. A server that keeps sending something resets that clock on
    every read, so `read()` had no total bound at all — and `do_work`, whose
    median is 0.44 s and whose own limit is 180 s, was measured at an hour and
    fifty-three minutes. That is an afternoon of a run spent on one answer.
    """
    import time as _time
    from warp2.models.backends import _read_by

    class Trickle:
        def read(self, size):
            _time.sleep(0.1)
            return b"x" * 8

    started = _time.monotonic()
    try:
        _read_by(Trickle(), 1.0)
    except TimeoutError as exc:
        assert "within 1s" in str(exc)
    else:
        raise AssertionError("a trickle that never ends must be ended")
    assert _time.monotonic() - started < 5.0


def test_an_ordinary_answer_comes_back_whole():
    """Intention: the bound must not cost a normal answer a single byte."""
    from warp2.models.backends import _read_by

    class Answer:
        def __init__(self):
            self.left = [b'{"choices":[{"message":', b'{"content":"hello"}}]}']

        def read(self, size):
            return self.left.pop(0) if self.left else b""

    assert _read_by(Answer(), 30.0) == b'{"choices":[{"message":{"content":"hello"}}]}'


def test_a_model_that_never_stops_talking_is_cut_off():
    """Intention: the size cap used to be applied after the whole thing had
    been decoded, which is no help against a model that never stops — by then
    the memory is already spent."""
    from warp2.models.backends import MAX_CHARS, _read_by

    class Endless:
        def read(self, size):
            return b"y" * size

    got = _read_by(Endless(), 60.0)
    assert 0 < len(got) <= int(MAX_CHARS) * 4 + 65536


def test_a_local_model_is_never_banned_from_repeating_itself():
    """MEASURED 2026-09-23: a ban on repeating any three tokens made qwen3-1.7b
    write `conficiency` for `confidence` — code must repeat its names. The
    generation call carries no such ban, and the repeat penalty is a named
    setting that is neutral unless someone sets it."""
    import inspect
    from warp2.models import backends
    source = "\n".join(line for line in inspect.getsource(backends.direct_model).splitlines()
                       if not line.strip().startswith("#"))
    assert "no_repeat_ngram_size=" not in source
    assert "repetition_penalty=float(REPEAT_PENALTY)" in source
    assert backends.REPEAT_PENALTY == 1.0
