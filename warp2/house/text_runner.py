# WARP3/warp2/house/text_runner.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/text_runner.py
#  Used by   : warp2/house/house.py (a language model the house holds).
#  Uses      : torch, transformers, peft (only when the model is loaded);
#              warp2/room/split_load.py (where its layers go);
#              warp2/house/held_small/{text_base,adapter_on}.py (the base
#              and the adapter from their small forms, BUILD_LOG 1562 and BUILD_LOG 1563);
#              warp2/models/yes_no.py (the words of yes and no, BUILD_LOG 1706).
#    BUILD_LOG 1707: the chance of "yes" is read over every word the model
#    knows, not only its likeliest twenty, so it is always a number.
#    BUILD_LOG 1951h: during an answer, weights read from the book are held
#    while the device has room (held_small/book_linear.py held_for_an_answer).
#    BUILD_LOG 2349: that room keeps what the prompt's own attention needs
#    (attention_room) - granite-4.1-3b ran out of card memory in its
#    attention after 617 s on 2026-11-28 00:21Z.
#    BUILD_LOG 2352: a chance keeps its token counts (`counted`) as an answer does.
#    BUILD_LOG 2355: a chance's made tokens are labelled added marks
#    (`made_are`), so they are not read as an answer's words.
#    BUILD_LOG 2694: a failed answer keeps what it held and its least free
#    RAM (`weights`) on its line too.
#  Description:
#    ONE LANGUAGE MODEL, LOADED TO FIT. Its layers go where the room is
#    (the card, the card and memory, or read from disk a layer at a time -
#    warp2/room/split_load.py). Its tag adapter (a LoRA taught to read and
#    write the Eye's tags, warp2/house/tag_lora.py) is put on when there is
#    one, and the runner says when that adapter has been written again since
#    it was loaded, so the house loads the newer one. An answer is the
#    model's own words for one prompt, greedy, as long as asked - asked to
#    answer without thinking first, and with any <think> block set aside
#    (BUILD_LOG 1486). A yes/no question is also answered as the chance of
#    "yes" read from the model's own next-token chances (BUILD_LOG 1706), so
#    a judge's verdict is read from fixed options, not from its words.
#  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama ...
#    inside the warp ... add back in loras and training those new models".
#    (BUILD_LOG 1484.) Andrew, 2026-10-16, item f: "score the fixed options
#    directly; keep the text path only where logprobs are not available".
# ============================================================================
"""One language model, loaded to fit the room, with its tag adapter when there is one."""
from __future__ import annotations

import re
import time
from pathlib import Path


# Intention (BUILD_LOG 1486): thinking a model writes before its answer is not its answer.
_THINKING = re.compile(r"(?s)<think>.*?(?:</think>|\Z)")


def chat_text(tokenizer, prompt: str) -> str:
    """The prompt as the model's own chat form, asked to answer without thinking first.

    Intention (BUILD_LOG 1486, measured 2026-11-09 21:23: qwen3-1.7b's answer began "<think>\nOkay, the user is
    asking" and its 8 tokens ran out before any answer): Ollama was asked with think off; the house asks the same
    way - the chat form's own switch (enable_thinking), which forms without one ignore. A tokenizer with no chat
    form gets the prompt as it is.
    """
    if not getattr(tokenizer, "chat_template", None):
        return str(prompt)
    return tokenizer.apply_chat_template([{"role": "user", "content": str(prompt)}], tokenize=False,
                                         add_generation_prompt=True, enable_thinking=False)


def without_thinking(said: str) -> str:
    """Intention: an answer with any <think> block set aside (closed, or cut off by the end of its room)."""
    return _THINKING.sub("", str(said)).strip()


# Intention (BUILD_LOG 1706): how many of the likeliest next tokens a yes/no chance is read from.
CHANCE_OPTIONS = 20
# Intention (BUILD_LOG 1706): how many tokens that are no word (a quote, a space, a bracket) may come before the verdict.
CHANCE_STEPS = 4


def open_tag(prompt: str) -> str:
    """The tag the prompt leaves open at its very end, or "" when none is open.

    Intention (BUILD_LOG 1706): a yes/no question comes through the tag door ending inside "[[verdict "
    (warp2/models/tag_door.py:chance_in), so the very next word is the answer. Wrapped in the chat form the model's
    answer would start afresh after it; begun with the same open tag, the answer's first word is the verdict, and
    the answer stays in tag form.
    """
    last = str(prompt or "").rsplit("\n", 1)[-1]
    return last if last.startswith("[") and last.count("[") > last.count("]") else ""


def attention_room(config, tokens: int, element_size: int) -> int:
    """Intention (BUILD_LOG 2349): the bytes one layer's attention over `tokens` may need at once - its scores and
    their softmax, one tokens-by-tokens table each for every head - so the card is left that much while weights are
    held. A config that does not say its heads leaves nothing extra."""
    heads = int(getattr(config, "num_attention_heads", 0) or 0)
    return 2 * heads * int(tokens) * int(tokens) * int(element_size)


def _attention_keep(model, tokens: int) -> int:
    """Intention (BUILD_LOG 2349): attention_room for this model's own config and kind of numbers."""
    kind = next((p.dtype for p in model.parameters() if p.device.type != "meta"), None)
    size = kind.itemsize if kind is not None else 4
    return attention_room(getattr(model, "config", None), tokens, size)


def answer_counts(prompt_tokens: int, made_tokens: int, asked_tokens: int) -> dict:
    """Intention (BUILD_LOG 2327): how long one answer was - the prompt's tokens, the tokens made, the most asked -
    so a slow answer can be told apart: many tokens, or few tokens each slow. On 2026-11-27 one granite-4.1-3b
    answer worked 3,179 s (its usual is 100-150 s) and its line could not say which."""
    return {"prompt_tokens": int(prompt_tokens), "made_tokens": max(0, int(made_tokens)),
            "asked_tokens": int(asked_tokens)}


def chance_counts(prompt_tokens: int, marks: int, most: int) -> dict:
    """Intention (BUILD_LOG 2355): a chance's counts as answer_counts, with `made_are` saying its made tokens are
    mark tokens the scoring loop added, not words of an answer - so its line is not read as chat or decode speed
    (Codex 659, 2026-11-28: row 7d887c74 made 1 mark in 130.1 s of scoring)."""
    return dict(answer_counts(prompt_tokens, marks, most), made_are="added marks")


def brought_said(said: dict, brought: int) -> dict:
    """Intention (BUILD_LOG 2635): an answer's weights line with `brought_mb` - what it was handed already held from
    the answer before - only when there was any, so a line with none reads as it always did."""
    return dict(said, brought_mb=round(int(brought) / 2 ** 20, 1)) if brought else said


def _ended(row, tokenizer) -> bool:
    """Intention (BUILD_LOG 2178): whether an answer ended on the model's own end-of-turn token."""
    end = getattr(tokenizer, "eos_token_id", None)
    ends = set(end if isinstance(end, (list, tuple)) else [end]) - {None}
    return bool(ends) and int(row[-1]) in ends


def only_marks(token) -> bool:
    """Intention (BUILD_LOG 1707): a token that is only marks - a quote, a space, a bracket - and so no answer yet.
    Digits, letters and a model's end-of-turn are not marks: the verdict is read where they come."""
    text = str(token or "")
    return not any(c.isalnum() for c in text)


def adapter_mark(folder) -> float:
    """Intention: when the adapter was last written; nought when there is none."""
    config = Path(folder) / "adapter_config.json"
    return config.stat().st_mtime if config.is_file() else 0.0


class Stages:
    """Intention (BUILD_LOG 2269): the seconds since the last mark, written under each stage's name as it ends."""

    def __init__(self, into: dict, clock=time.monotonic) -> None:
        """Intention: where the seconds are written, and the clock read."""
        self.into, self.clock = into, clock
        self.since = clock()

    def mark(self, stage: str) -> None:
        """Intention: the stage just ended, with its seconds."""
        now = self.clock()
        self.into[f"{stage}_seconds"] = round(now - self.since, 1)
        self.since = now


class TextRunner:
    """A language model and its tokenizer, loaded once, answering prompts."""

    def __init__(self, path, adapter="", offload_home=None, small_home=None) -> None:
        """Intention: the model folder, its adapter folder, where layers that fit nowhere wait on disk, and where the
        house's models are held small (BUILD_LOG 1562) - with none, the weight files are read."""
        self.path = Path(path)
        self.small_home = Path(small_home) if small_home else None
        self.adapter = Path(adapter) if adapter else None
        self.offload_home = Path(offload_home) if offload_home else self.path.parent / "warp2_offload"
        self.model = self.tokenizer = None
        self.where = ""
        # Intention (BUILD_LOG 2327): the last answer's token counts (prompt, made, asked), for the house's line.
        self.counted = {}
        self.adapter_at = 0.0
        self.small_use: dict = {}
        # Intention (BUILD_LOG 2269): the seconds each stage of the last load took (placement, tokenizer, base,
        # adapter), so a slow load says which stage was slow.
        self.parts: dict = {}
        # Intention (BUILD_LOG 1706): the next-token options the last chance was read from.
        self.looked: list = []
        # Intention (BUILD_LOG 2635): the weights this model keeps held from one answer to the next (made at the
        # first answer, so nothing of torch is loaded before the model is).
        self.carried = None

    def _carried(self):
        """Intention (BUILD_LOG 2635): this model's own Carried, made once."""
        if getattr(self, "carried", None) is None:
            from warp2.house.held_small.book_linear import Carried
            # Intention (BUILD_LOG 2653): what this model's answers were seen to take is kept beside the house's
            # small models, by the model's name - the house starts again whenever its code is written, and each
            # time it began from nothing and kept half the card free until it had seen every length again.
            # A runner made without its folders (a test's own) keeps what it sees in memory only.
            home, path = getattr(self, "small_home", None), getattr(self, "path", None)
            # BUILD_LOG 2667: "seen_live" - what was seen is now measured by live bytes; the files of the older
            # measure (seen_work) are left where they are and not read.
            kept = home.parent / "seen_live" / f"{path.name}.json" if home and path else None
            self.carried = Carried(kept=kept)
        return self.carried

    def rest(self) -> int:
        """Intention (BUILD_LOG 2635): between asks - weights that have sat unused longer than reading them again
        would take are let go, and their card room given back; the bytes let go."""
        carried = getattr(self, "carried", None)
        if carried is None or not carried.layers or carried.worth_keeping():
            return 0
        return self.let_go_held()

    def let_go_held(self) -> int:
        """Intention (BUILD_LOG 2635): every weight carried between answers let go now (another model is asked, or
        the room is needed); the bytes let go."""
        if getattr(self, "carried", None) is None:
            return 0
        from warp2.house.held_small.book_linear import give_back_card
        layers = list(self.carried.layers)
        was = self.carried.let_go()
        give_back_card(layers)
        return was

    def need(self) -> int:
        """Intention: the bytes this model takes as it will be loaded. A model held whole asks for all of itself;
        a model whose layers are read one at a time asks for its biggest single stored operand, which is all it
        ever holds at once (warp2/room/by_the_layer.py, Andrew 2026-12-17: "judge by the layer")."""
        if self.small_home is not None:
            from warp2.house.held_small.door import door_of
            door_of(self.small_home)
        from warp2.room.split_load import taken_bytes
        return taken_bytes(self.path, self._type())

    @staticmethod
    def _type() -> str:
        """Intention: half precision on a card, full off it."""
        import torch
        return "bfloat16" if torch.cuda.is_available() else "float32"

    def load(self) -> "TextRunner":
        """Intention: tokenizer, model placed to fit, adapter on when there is one."""
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from warp2.room.split_load import placement
        load_as = self._type()
        self.parts = {}
        clock = Stages(self.parts)
        placed = placement(self.path, load_as, self.offload_home)
        clock.mark("placement")
        # Intention: the HTTP caller must know which load failed, not guess from a device error.
        stage = "tokenizer"
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(str(self.path))
            clock.mark("tokenizer")
            stage = "base"
            # Intention (Andrew 2026-11-12 09:09, BUILD_LOG 1562): "stored and working from the dehydrated tag form" -
            # the base is filled from its small form; its weight files are read only when it has none that matches.
            from warp2.house.held_small.text_base import base_from_book
            # Intention (Andrew 2026-11-13 10:06, BUILD_LOG 1600c): "allowed the models to be used in a dehydrated
            # form" - every supported layer runs from its kept rows, including a base carrying an adapter.
            # SmallLinear now honors the Linear contract PEFT needs without retaining a whole base weight.
            model = base_from_book(self.path, load_as, placed, self.small_home)
            said = getattr(model, "small_use", None)
            self.small_use = dict(said) if isinstance(said, dict) else {}
            if model is None:
                model = AutoModelForCausalLM.from_pretrained(str(self.path), torch_dtype=getattr(torch, load_as),
                                                             low_cpu_mem_usage=True, **placed["kwargs"])
            self.where = placed["where"]
            clock.mark("base")
            if self.adapter is not None and adapter_mark(self.adapter):
                stage = "adapter"
                from warp2.house.held_small.adapter_on import adapter_from_book, put_adapter_on
                # Intention (BUILD_LOG 1563): the adapter's weights from its small form; its file only when it has none.
                # Intention (BUILD_LOG 1572, measured in state/control/commands/out/chain_1825.txt): a model split
                # between the card and memory keeps its limits when its adapter is put on. Left to itself peft places
                # the whole model again by its own reckoning - it moved a split model wholly onto the card, and with
                # less room it asks for a disk folder nobody gave it ("device disk is invalid", the fault that
                # stopped the warp twice on 2026-11-12). Handed the same limits, the model stays where it was put.
                # The adapter can dispatch layers to disk even when the base fit on the card; PEFT needs the
                # same offload destination as the base, not only its memory limits (live failure 21370).
                limits = {key: placed["kwargs"][key] for key in ("max_memory", "offload_folder")
                          if key in placed["kwargs"]}
                with_adapter = adapter_from_book(model, self.adapter, self.small_home, **limits)
                model = with_adapter if with_adapter is not None else put_adapter_on(
                    model, str(self.adapter), **limits)
                self.adapter_at = adapter_mark(self.adapter)
                clock.mark("adapter")
            stage = "evaluation"
            model.eval()
        except Exception as exc:  # fault: ok - add load context, then re-raise the original error and stack
            exc.add_note(f"house load: model={self.path.name}; stage={stage}; placement={placed['where']}")
            raise
        self.model = model
        return self

    def stale(self) -> bool:
        """Intention: the adapter on disk is not the one loaded - written again since, or (BUILD_LOG 2616) moved
        aside, so the house loads the model again as it now is: with the newer adapter, or bare."""
        return self.adapter is not None and adapter_mark(self.adapter) != self.adapter_at

    def answer(self, prompt: str, tokens: int, wait: float = 0.0) -> str:
        """Intention: the model's words for one prompt, at most `tokens` new tokens.

        Intention (BUILD_LOG 2178): with `wait` (seconds, from the asker), generation stops at that time - the asker
        has gone by then - and `self.cut` says whether it was stopped there. 0 keeps no clock, as before.
        """
        import time
        import torch
        self.cut = False
        # Intention: a failed request cannot borrow counts from the preceding answer.
        self.counted = {}
        inputs = self.tokenizer(chat_text(self.tokenizer, prompt), return_tensors="pt")
        # Intention: input length is measured now; a failed generation has no measured output count.
        self.counted = {"prompt_tokens": int(inputs["input_ids"].shape[1]),
                        "made_tokens": None, "asked_tokens": int(tokens)}
        device = next((p.device for p in self.model.parameters() if p.device.type != "meta"), torch.device("cpu"))
        # Intention: only what every language model takes - a tokenizer's other outputs (token_type_ids) are refused
        # by generate on some versions of transformers.
        inputs = {k: inputs[k].to(device) for k in ("input_ids", "attention_mask") if k in inputs}
        pad = self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else self.tokenizer.eos_token_id
        from warp2.house.held_small.book_linear import held_for_an_answer
        # Intention (BUILD_LOG 1951h): a weight read from the book is held for the rest of this answer while the
        # device has room, not read again for every token.
        timed = {"max_time": float(wait)} if float(wait or 0.0) > 0 else {}
        began = time.monotonic()
        keep = _attention_keep(self.model, int(inputs["input_ids"].shape[1]))   # BUILD_LOG 2349
        # Intention (BUILD_LOG 2653): the length this answer may reach - its prompt and the tokens asked for -
        # is what its work is expected by; a written answer grows as it is made.
        hold = None
        try:
            with torch.no_grad(), held_for_an_answer(self.model, keep=keep, carried=self._carried(),
                                                     tokens=int(inputs["input_ids"].shape[1]) + max(1, int(tokens))) as hold:
                out = self.model.generate(**inputs, max_new_tokens=max(1, int(tokens)), do_sample=False,
                                          pad_token_id=pad, **timed)
        except BaseException:
            # Intention (BUILD_LOG 2694; Grok 1003 via Muse 3188): an answer that fails part-way still says what it
            # held and the least free RAM it saw (`ram.lowest_mb`) on the house's line - before, only an answer that
            # finished wrote `weights`, so the floor a failed answer reached was lost with it. The error still goes on.
            if hold is not None:
                self.counted = dict(self.counted, weights=brought_said(hold.tally.said(), getattr(hold, "brought", 0)))
            raise
        made = int(out.shape[-1]) - int(inputs["input_ids"].shape[1])
        # Intention (BUILD_LOG 2424): the answer's line also says what it read off the book and what it held.
        self.counted = dict(answer_counts(int(inputs["input_ids"].shape[1]), made, int(tokens)),
                            weights=brought_said(hold.tally.said(), getattr(hold, "brought", 0)))
        # Intention: stopped by the clock, not by its own end or its length.
        self.cut = bool(timed) and time.monotonic() - began >= float(wait) and made < max(1, int(tokens)) \
            and not _ended(out[0], self.tokenizer)
        return without_thinking(self.tokenizer.decode(out[0][inputs["input_ids"].shape[1]:],
                                                      skip_special_tokens=True))

    def chance(self, prompt: str) -> float | None:
        """The model's chance of "yes" to a yes/no question, from its own next-token chances over every token it
        knows; None only for a model with no tokens that are "yes" or "no".

        Intention (BUILD_LOG 1706; Andrew item f: "score the fixed options directly"): the house holds the model
        itself, so its token chances are there to read - a verdict read this way cannot be unreadable, whatever words
        the model would have written. Measured 17:12 UTC (out/hc_1709.txt): after "[[verdict " qwen2.5-coder's likeliest
        first token is a quote or a space, so the likeliest token is taken while it is only marks (a quote, a space, a
        bracket), up to CHANCE_STEPS times. Measured 17:40 UTC (done/hc_1710.json, BUILD_LOG 1707): the coder then
        wanted digits and its end-of-turn, and "yes" and "no" were not among its likeliest twenty, so 1706 gave None
        and every judge stayed unreadable. The fixed options are scored directly: where the marks end, the chance of
        every token that is a word of "yes" against every token that is a word of "no" (yes_no_ids), all of them,
        however unlikely. The options last looked at are kept in `looked`, so the house can say what it saw.
        """
        import torch
        text = chat_text(self.tokenizer, prompt) + open_tag(prompt)
        inputs = self.tokenizer(text, return_tensors="pt")
        device = next((p.device for p in self.model.parameters() if p.device.type != "meta"), torch.device("cpu"))
        ids = inputs["input_ids"].to(device)
        mask = inputs["attention_mask"].to(device) if "attention_mask" in inputs else torch.ones_like(ids)
        from warp2.house.held_small.book_linear import held_for_an_answer
        from warp2.house.held_small.hold_tally import HoldTally
        tally = HoldTally()   # BUILD_LOG 2424: what every step of this chance read and held
        brought = 0   # BUILD_LOG 2635: the most any step was handed from the answer before
        for step in range(CHANCE_STEPS + 1):
            keep = _attention_keep(self.model, int(ids.shape[1]))   # BUILD_LOG 2349
            with torch.no_grad(), held_for_an_answer(self.model, keep=keep, carried=self._carried(),
                                                     tokens=int(ids.shape[1])) as hold:   # BUILD_LOG 1951h
                last = self.model(input_ids=ids, attention_mask=mask).logits[0, -1].float()
            tally.add(hold.tally)
            brought = max(brought, int(getattr(hold, "brought", 0) or 0))
            logs = torch.log_softmax(last, dim=-1)
            top = torch.topk(logs, min(CHANCE_OPTIONS, int(logs.shape[-1])))
            picked = top.indices.tolist()
            self.looked = [{"token": self.tokenizer.decode([int(i)]), "logprob": float(v)}
                           for v, i in zip(top.values.tolist(), picked)]
            if step == CHANCE_STEPS or not only_marks(self.looked[0]["token"]):
                break
            ids = torch.cat([ids, torch.tensor([[int(picked[0])]], device=device)], dim=1)
            mask = torch.cat([mask, torch.ones((1, 1), dtype=mask.dtype, device=device)], dim=1)
        # Intention (BUILD_LOG 2352): a chance's line says its shape too - the prompt's tokens, the mark tokens it
        # stepped over, the most it may step - as an answer's does (2327). Granite's first chance after 2349 (02:52Z,
        # 81 s working) could not say how long its prompt was.
        self.counted = chance_counts(int(inputs["input_ids"].shape[1]), int(ids.shape[1]) - int(inputs["input_ids"].shape[1]),
                                     CHANCE_STEPS + 1)   # BUILD_LOG 2355
        self.counted = dict(self.counted, weights=brought_said(tally.said(), brought))   # BUILD_LOG 2424
        yes_ids, no_ids = self.yes_no_ids(int(logs.shape[-1]))
        if not yes_ids or not no_ids:
            return None
        chances = torch.exp(logs)
        yes = float(chances[torch.tensor(yes_ids, device=chances.device)].sum())
        no = float(chances[torch.tensor(no_ids, device=chances.device)].sum())
        return round(yes / (yes + no), 6) if yes + no > 0 else None

    def yes_no_ids(self, size: int) -> tuple:
        """(the token ids that are a word of "yes", those that are a word of "no"), found once per tokenizer.

        Intention (BUILD_LOG 1707): every token whose word is "yes" or "no" (" Yes", "YES", "yes" alike, the same
        reading as warp2/models/yes_no.py:_word); the one-letter words "y" and "n" are left out here, because over a
        whole vocabulary they are mostly pieces of other words, not answers.
        """
        cached = getattr(self, "_yes_no", None)
        if cached is not None and cached[0] is self.tokenizer:
            return cached[1], cached[2]
        from warp2.models.yes_no import NO, YES, _word
        yes_words = {w for w in YES if len(w) > 1}
        no_words = {w for w in NO if len(w) > 1}
        vocab = self.tokenizer.get_vocab() if hasattr(self.tokenizer, "get_vocab") else {}
        # Intention: a vocabulary's own spelling ("Ġyes", "▁Yes") reads to the same word; with none, each id decoded.
        named = {int(i): t for t, i in vocab.items() if int(i) < size} if vocab else \
            {i: self.tokenizer.decode([i]) for i in range(size)}
        yes_ids = sorted(i for i, t in named.items() if _word(t) in yes_words)
        no_ids = sorted(i for i, t in named.items() if _word(t) in no_words)
        self._yes_no = (self.tokenizer, yes_ids, no_ids)
        return yes_ids, no_ids

    def close(self) -> None:
        """Intention: the model and tokenizer let go, with any weights carried between answers."""
        if getattr(self, "carried", None) is not None:
            self.carried.let_go()
        self.model = self.tokenizer = None
