# WARP3/warp2/house/worded_check.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/worded_check.py
#  Used by   : warp2/house/tag_lora.py (TagLora.teach: whether the adapter is
#              kept), warp2/house/adapter_reading.py (a reading outside a
#              teaching turn).
#  Uses      : warp2/house/door_lessons.py (says_nothing), warp2/models/
#              tag_door.py (tags_out: what the door takes from an answer),
#              warp2/house/text_runner.py (chat_text, without_thinking),
#              warp2/record/kept_file.py; torch (only when a model answers).
#  Description:
#    DOES THE MODEL STILL ANSWER THE WARP'S OWN ASKS WITH SOMETHING THAT SAYS
#    SOMETHING. The tag adapter was kept on one measure only: its loss on
#    held-back lessons. A model can lower that loss and still answer every
#    real ask with one short code. So the held-back asks the warp really made
#    (door lessons whose answer had words in it) are asked for real: the
#    model writes its answer, the door reads it, and it counts as worded when
#    the door takes it and it says something. The same asks are read three
#    ways: with the adapter as it was, with the adapter after teaching, and
#    with no adapter at all (bare). A bare reading is kept by the ask's key
#    beside the adapter, because the bare model never changes. A tally of
#    (bare minus adapter) over every ask read is kept too; when the adapter
#    reads worse than no adapter by more than one standard error, it is
#    worse than nothing and is set aside (warp2/house/adapter_aside.py).
#    WordedReading is one turn's use of all of this.
#  User intention (Andrew, 2026-11-15 13:59): the LoRAs are "to make the
#    models work with the dehydrated tag system". (2026-12-04): "All the
#    wrong should be added to eye and lora training" - found on the way: the
#    house models answered asks with one code (BUILD_LOG 2616).
# ============================================================================
"""Whether a model's answers to the warp's own held-back asks are still worded: with its adapter, and bare."""
from __future__ import annotations

from pathlib import Path

# Intention: the kind door lessons carry (warp2/house/door_lessons.py) - the asks the warp really made.
DOOR = "tags to tags (door)"


def worded(prompt: str, answer: str) -> bool:
    """Intention: an answer the door takes, that has a letter or a digit in it, and is not a code or the prompt said
    back."""
    from warp2.house.door_lessons import says_nothing
    from warp2.models.tag_door import tags_out
    said, taken = tags_out(answer)
    return bool(taken) and any(c.isalnum() for c in said) and not says_nothing(prompt, said)


def asks_of(held: list, count: int) -> list:
    """Intention: the held-back asks to read - door lessons whose own answer was worded - as many as the turn checks
    lessons, and one when it checks none."""
    picked = [lesson for lesson in held if lesson.get("kind") == DOOR and worded(lesson["prompt"], lesson["answer"])]
    return picked[:max(1, int(count))]  # fault: ok one ask is the least that can be read


class Sayer:
    """The model's own written answer to one ask, with its adapter on or bare."""

    def __init__(self, model, tokenizer, tokens: int) -> None:
        """Intention: the model being taught, its tokenizer, and the room an answer gets in real use."""
        self.model, self.tokenizer, self.tokens = model, tokenizer, int(tokens)

    def can_be_bare(self) -> bool:
        """Intention: whether this model can answer with its adapter switched off."""
        return callable(getattr(self.model, "disable_adapter", None))

    def __call__(self, lesson: dict, bare: bool = False) -> str:
        """Intention: the answer as the house would give it (same chat form, greedy, thinking set aside)."""
        import torch
        from warp2.house.text_runner import chat_text, without_thinking
        inputs = self.tokenizer(chat_text(self.tokenizer, lesson["prompt"]), return_tensors="pt")
        device = next(self.model.parameters()).device
        given = {k: inputs[k].to(device) for k in ("input_ids", "attention_mask") if k in inputs}
        pad = self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else self.tokenizer.eos_token_id
        self.model.eval()
        with torch.no_grad():
            if bare:
                with self.model.disable_adapter():
                    out = self.model.generate(**given, max_new_tokens=self.tokens, do_sample=False, pad_token_id=pad)
            else:
                out = self.model.generate(**given, max_new_tokens=self.tokens, do_sample=False, pad_token_id=pad)
        return without_thinking(self.tokenizer.decode(out[0][given["input_ids"].shape[1]:], skip_special_tokens=True))


class BareKept:
    """What the bare model said to each ask, kept by the ask's key - the bare model never changes."""

    def __init__(self, adapter) -> None:
        """Intention: the adapter's folder; the bare readings beside it."""
        self.file = Path(adapter) / "worded_bare.json"

    def read(self) -> dict:
        """Intention: {key: worded or not}; {} when none was read yet."""
        from warp2.record.kept_file import read_kept
        return dict(read_kept(self.file, {}) or {})

    def write(self, readings: dict) -> None:
        """Intention: the readings written whole."""
        from warp2.record.kept_file import write_kept
        self.file.parent.mkdir(parents=True, exist_ok=True)
        write_kept(self.file, readings)


class Tally:
    """Bare minus adapter, over every ask read: is the adapter worse than no adapter."""

    def __init__(self, adapter) -> None:
        """Intention: the adapter's folder; the tally beside it."""
        self.file = Path(adapter) / "worded_tally.json"

    def read(self) -> dict:
        """Intention: {asks, sum, squares} of the differences so far."""
        from warp2.record.kept_file import read_kept
        kept = read_kept(self.file, {}) or {}
        return {"asks": int(kept.get("asks", 0)), "sum": float(kept.get("sum", 0.0)),
                "squares": float(kept.get("squares", 0.0))}

    def add(self, bare: dict, own: dict) -> dict:
        """Intention: each ask read both ways adds its difference (1 bare worded and adapter not, -1 the other
        way, 0 the same); the tally after."""
        from warp2.record.kept_file import write_kept
        kept = self.read()
        for key in sorted(set(bare) & set(own)):
            gap = float(bool(bare[key])) - float(bool(own[key]))
            kept = {"asks": kept["asks"] + 1, "sum": kept["sum"] + gap, "squares": kept["squares"] + gap * gap}
        self.file.parent.mkdir(parents=True, exist_ok=True)
        write_kept(self.file, kept)
        return kept

    @staticmethod
    def worse_than_bare(kept: dict) -> bool:
        """Intention: the mean difference is above nought by more than one standard error - the same bar the Eye's
        actions must clear before they act. With one ask there is no spread to measure, so no verdict."""
        asks = int(kept.get("asks", 0))
        if asks <= 1:
            return False
        mean = float(kept["sum"]) / asks
        spread = max(0.0, float(kept["squares"]) / asks - mean * mean) * asks / (asks - 1)
        return mean > (spread / asks) ** 0.5


class WordedCheck:
    """One turn's readings of the held-back asks."""

    def __init__(self, asks: list, say, over=None) -> None:
        """Intention: the asks, what answers them (say(lesson, bare) -> the answer), and whether the turn is over."""
        self.asks, self.say = list(asks), say
        self.over = over or (lambda: False)

    def read(self, bare: bool = False, only=None) -> dict:
        """Intention: {key: worded or not} for the asks reached; the first is always read, and reading stops when
        the turn is over. `only` reads just those keys (the asks an earlier reading reached)."""
        out = {}
        for lesson in self.asks:
            if only is not None and lesson["key"] not in only:
                continue
            if out and self.over():
                break
            out[lesson["key"]] = worded(lesson["prompt"], self.say(lesson, bare))
        return out

    def read_bare(self, kept: "BareKept", only=None) -> dict:
        """Intention: the bare readings of these asks - from what is kept, and asked only where none is kept."""
        known = kept.read()
        wanted = [lesson["key"] for lesson in self.asks if only is None or lesson["key"] in only]
        missing = {key for key in wanted if key not in known}
        if missing:
            known.update(self.read(bare=True, only=missing))
            kept.write(known)
        return {key: bool(known[key]) for key in wanted if key in known}


def share(readings: dict) -> float | None:
    """Intention: the part of the asks read that were worded; None when none was read."""
    return sum(bool(v) for v in readings.values()) / len(readings) if readings else None


def keeps(loss_before: float, loss_after: float, before: dict, after: dict) -> bool:
    """Intention: THE RULE. The adapter is kept when its held-back loss did not get worse AND, where held-back
    asks were read before, every one of them was read again after and no fewer were worded. No asks to read:
    the loss alone, as it was."""
    if loss_after > loss_before:
        return False
    if not before:
        return True
    if set(after) != set(before):
        return False
    return share(after) >= share(before)


class WordedReading:
    """One teaching turn's worded readings: before, after, and what stands against the bare model."""

    def __init__(self, state, adapter, model, tokenizer, tokens: int, held: list, count: int, over=None) -> None:
        """Intention: the adapter's folder, the model being taught, the room an answer gets, and the held-back
        lessons the asks are drawn from (as many as the turn checks)."""
        self.state, self.adapter = state, Path(adapter)
        self.sayer = Sayer(model, tokenizer, tokens)
        self.check = WordedCheck(asks_of(held, count), self.sayer, over)
        self.was: dict = {}
        self.now: dict = {}
        self.bare: dict = {}

    def before(self) -> dict:
        """Intention: the asks read with the adapter as it was carried in."""
        self.was = self.check.read()
        return self.was

    def after(self) -> dict:
        """Intention: the same asks read again after teaching."""
        self.now = self.check.read(only=set(self.was)) if self.was else {}
        return self.now

    def settle(self, kept: bool) -> dict:
        """Intention: the adapter that stands (the taught one when kept, else the one carried in) is tallied
        against the bare model on the asks read; worse than bare by more than one standard error, it is set aside.
        What was read and what was done."""
        stands = self.now if kept else self.was
        said = {"asks_read": len(self.was), "worded_before": share(self.was), "worded_after": share(self.now),
                "worded_bare": None, "set_aside": {}}
        if not stands or not self.sayer.can_be_bare():
            return said
        self.bare = self.check.read_bare(BareKept(self.adapter), only=set(stands))
        said["worded_bare"] = share(self.bare)
        tally = Tally(self.adapter).add(self.bare, stands)
        said["tally"] = tally
        if Tally.worse_than_bare(tally):
            from warp2.house.adapter_aside import set_aside
            said["set_aside"] = set_aside(
                self.state, self.adapter,
                f"worded on {tally['asks']} held-back asks: no adapter beat this adapter by a mean of "
                f"{tally['sum'] / tally['asks']:.3f}, more than one standard error")
        return said
