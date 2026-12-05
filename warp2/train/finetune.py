# WARP3/warp2/train/finetune.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/finetune.py
#  Used by   : warp2/run.py (train finetune), warp2/train/runner.py, callers.
#  Uses      : warp2.train.lora, warp2.util, warp2/tags/dehydrate.py (hydrate_text),
#              warp2/house/held_small/{door,text_base}.py (the model filled from its small form),
#              warp2/train/teach_order.py (every row, ordered by weight),
#              warp2/train/answer_loss.py (chat_parts — prompt and answer apart),
#              warp2/train/teach_example.py (one example, answer-weighted, in pieces),
#              warp2/train/validation.py (rows held back, read as the round goes; the
#              best adapter kept and the round ended when they stop improving - BUILD_LOG 1488).
#  Description:
#    PyTorch LoRA fine-tuning runner for local models. Trains parameter-efficient
#    adapter layers on local models using supervised ground-truth datasets.
#  User intention (Andrew):
#    "Get the models to where they should be for a task."
#    2026-11-09 21:46 (BUILD_LOG 1488): "let's get all that in there" - a
#    round is read on rows held back from it, keeps its best adapter, and ends
#    when they stop improving.
# ============================================================================
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any

from warp2.train.lora import CheckpointManager, inject_lora
from warp2.settings import fraction
from warp2.util import now_iso
from warp2.record.swallowed import noted

log = logging.getLogger(__name__)

# The outer edges of one example's weight AS THE TRAINER WILL USE IT.
# Intention: the dataset is written by something else, and a weight that
# arrives as text, as nothing, as a negative number or as a thousand must not
# be able to wipe out a training run. The weighing already bounds what it
# writes; this bounds what is read, because the two are different programs.
HEAVIEST = fraction("WARP3_TRAIN_WEIGHT_MOST", 8.0, minimum=1.0)
LIGHTEST = fraction("WARP3_TRAIN_WEIGHT_LEAST", 0.05, minimum=0.0)


def weight_of(sample) -> float:
    """How much this one example counts, bounded and never fatal.

    Intention: a sample with no weight counts one, which is exactly what every
    sample counted before weighting existed. An unweighted dataset therefore
    trains the way it always did, and the weighting is a thing that was added
    rather than a thing that has to be there."""
    try:
        weight = float((sample or {}).get("weight", 1.0))
    except (TypeError, ValueError):
        return 1.0
    if weight != weight:          # not-a-number is not a weight
        return 1.0
    return max(float(LIGHTEST), min(float(HEAVIEST), weight))


class Progress:
    """Where the trainer says how far it has got, in a file that outlives it.

    Intention: FIFTEEN TRAINING RUNS, AND NOT ONE STEP HAS EVER BEEN SEEN.
    The trainer prints `WARP3_TRAIN_BEGIN` and a line per step, and every one
    of those goes into the child's output file, which the parent reads ONCE —
    when the child ends. A run killed at minute twenty-nine therefore leaves
    nothing at all: no steps, no loss, no sign of how far it got. That is
    exactly what happened on 2026-09-12, when training ran for thirty minutes
    and the record holds not a single word about it.

    So the trainer writes where it has got to as it goes, into the state
    folder, flushed every line. It is deliberately a plain append-only file
    and not the journal: the journal belongs to the parent, and a child
    writing into it would be a second writer on a hash-chained lane.
    """

    FOLDER = "training"
    NAME = "progress.jsonl"

    def __init__(self, state_dir) -> None:
        """Intention: open the progress file for appending; if it cannot be opened, progress is simply not written."""
        self.path = Path(state_dir) / self.FOLDER / self.NAME
        self.handle = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.handle = open(self.path, "a", encoding="utf-8")
        except OSError:
            # Intention: a progress note must never be the thing that stops a
            # training run. Unable to write, it says nothing and the run goes on.
            self.handle = None

    def say(self, stage: str, **fields) -> None:
        """Intention: append one progress line (stage, time, fields); stops writing quietly if the file fails."""
        if self.handle is None:
            return
        try:
            self.handle.write(json.dumps({"stage": str(stage), "at": now_iso(),
                                          **fields}, default=repr) + chr(10))
            self.handle.flush()
        except (OSError, ValueError):
            self.handle = None

    def close(self) -> None:
        """Intention: close the progress file if it is open."""
        if self.handle is not None:
            try:
                self.handle.close()
            except OSError:
                pass
            self.handle = None

def on_meta(model) -> list:
    """Every parameter that has no real storage behind it.

    Intention: MEASURED ON ANDREW'S OWN RECORD, 2026-09-12. Training has run
    fourteen times and finished zero times, and the first four died on
    "Function MmBackward0 returned an invalid gradient at index 1 - expected
    device meta but got cuda:0". The `meta` device means the weights were
    never actually read: transformers loads that way when accelerate is
    present, and `.to(device)` does not bring a meta tensor back. LoRA was
    then injected onto parameters that were not there, and the whole thing
    surfaced deep in the backward pass as a device mismatch — which says
    nothing at all about what went wrong.

    So it is asked directly, before any of that, and the answer is a plain
    sentence rather than an exception three layers down."""
    try:
        return [name for name, value in model.named_parameters()
                if getattr(value, "device", None) is not None
                and value.device.type == "meta"]
    except Exception:
        return []


def load_dtype(torch, device):
    """What precision to load the base weights in.

    Intention: MEASURED 2026-09-23. qwen3-1.7b in float32 is about 6.8 GB of
    weights on a 7.96 GB card, before a single activation. Every round from
    02:59 on died with CUDA out of memory, 14.3 GB "allocated" because Windows
    spilled it into shared memory. bfloat16 halves the weights, and LoRA only
    trains the small adapters, which PEFT keeps in float32 itself. A card that
    cannot do bf16, and the CPU, keep float32 as before.
    """
    try:
        if device.type == "cuda" and torch.cuda.is_bf16_supported():
            return torch.bfloat16
    except Exception:  # Intention: a card that cannot say whether it does bf16 is treated as one that cannot; float32 below is the safe path.
        pass
    return torch.float32


class LoRATrainer:
    """Trains parameter-efficient LoRA adapters on local models."""

    def __init__(self, state_dir: Path | str, model_name: str = "qwen3-1.7b") -> None:
        """Intention: keep the state folder and model name, and set up this model's checkpoint folder and manager."""
        self.state_dir = Path(state_dir)
        self.model_name = model_name
        self.ckpt_dir = self.state_dir / "checkpoints" / model_name
        self.ckpt_mgr = CheckpointManager(self.ckpt_dir, max_checkpoints=5)

    def _find_model_path(self) -> Path | None:
        """Find local model weights directory in standard locations or the house shelf."""
        appdata = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            Path(appdata) / "hf_dl" / self.model_name if appdata else None,
            Path("models") / self.model_name,
            Path.home() / ".cache" / "huggingface" / "hub" / self.model_name,
        ]
        try:
            from warp2.house.shelf import Shelf
            for entry in Shelf(Path.cwd(), self.state_dir).entries():
                if entry.get("name") == self.model_name and entry.get("path"):
                    candidates.append(Path(entry["path"]))
        except Exception as exc:
            noted("warp2/train/finetune.py:LoRATrainer._find_model_path", exc)
        for cand in candidates:
            if cand and cand.is_dir():
                return cand
        return None

    def train_epoch(
        self,
        dataset_path: Path | str,
        epochs: int = 3,
        learning_rate: float = 2e-4,
        rank: int = 8,
        max_steps: int | None = None,
        carry_from: str = "",
        gradient_accumulation_steps: int = 4,
        max_length: int = 1024,
    ) -> dict[str, Any]:
        """Execute a PyTorch/PEFT training pass and record adapter checkpoints.

        Intention: `carry_from` is a PROVED adapter to continue rather than a
        new one to start. Empty means start fresh, which is the default and
        what STaR and ReST-EM both do. warp2/train/cycle.py decides which;
        this only carries out the decision.
        """
        # Intention (check A2): `max_steps` is a cap only when the person sets
        # one; left as None, every example is taught. Nothing here limits it.
        if epochs < 1 or (max_steps is not None and max_steps < 1):
            return {"status": "refused", "reason": "epochs and max_steps must be positive",
                    "at": now_iso()}
        dpath = Path(dataset_path)
        train_file = dpath / "train.jsonl" if dpath.is_dir() else dpath
        if not train_file.exists():
            return {
                "status": "error",
                "reason": f"Dataset file not found: {train_file}",
                "at": now_iso(),
            }

        # Read dataset samples
        samples = []
        with open(train_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        samples.append(json.loads(line))
                    except Exception as exc:
                        noted("warp2/train/finetune.py:LoRATrainer.train_epoch", exc)

        if not samples:
            return {
                "status": "error",
                "reason": "No valid training samples in dataset",
                "at": now_iso(),
            }

        # Intention: the examples this round teaches — all of them, unless the
        # person set a cap.
        active_samples = samples if max_steps is None else samples[:int(max_steps)]
        # Intention (BUILD_LOG 1488): some rows are held back and never taught; the round is read on them
        # (warp2/train/validation.py).
        from warp2.train.validation import BestSoFar, check_every, held_back, loss_on
        active_samples, validation = held_back(active_samples)
        watch = BestSoFar()
        best_dir = None
        started = time.monotonic()
        epoch_history = []
        told = Progress(self.state_dir)
        told.say("about_to", model=self.model_name, samples=len(samples),
                 epochs=epochs, max_steps=max_steps, rank=rank,
                 learning_rate=learning_rate)
        model_path = self._find_model_path()
        if model_path is None or not model_path.is_dir():
            return {"status": "refused", "reason": "Local model weights not found; no training performed",
                    "at": now_iso()}

        # Attempt real PyTorch/PEFT training if available
        if model_path:
            try:
                import torch
                from transformers import AutoModelForCausalLM, AutoTokenizer

                tokenizer = AutoTokenizer.from_pretrained(str(model_path), trust_remote_code=True)
                if tokenizer.pad_token_id is None:
                    tokenizer.pad_token_id = tokenizer.eos_token_id

                device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
                weights = load_dtype(torch, device)
                told.say("dtype", dtype=str(weights).replace("torch.", ""))
                # Intention (Andrew 2026-11-12 09:09: "the internal models all of them stored and working from the
                # dehydrated tag form"; BUILD_LOG 1571): the model that is trained is filled from its small form
                # when it has one that still matches its weight files; the files are read otherwise. What follows
                # (whether the weights arrived, where the model goes) is asked of it either way.
                from warp2.house.held_small.door import small_home
                from warp2.house.held_small.text_base import base_from_book
                placed = (
                    {"where": "card", "kwargs": {"device_map": "auto"}}
                    if device.type == "cuda"
                    else {"where": "memory", "kwargs": {}}
                )
                model = base_from_book(model_path, str(weights).replace("torch.", ""), placed,
                                       small_home(self.state_dir))
                told.say("base", from_small_form=model is not None)
                if model is None:
                    model = AutoModelForCausalLM.from_pretrained(
                        str(model_path),
                        torch_dtype=weights,
                        low_cpu_mem_usage=False,
                        trust_remote_code=True,
                    )
                # Intention: DID THE WEIGHTS ACTUALLY ARRIVE. See `on_meta`.
                # Asking accelerate to place the model directly is the one
                # reliable way back from meta; moving it is not, because a
                # meta tensor has nothing to move.
                if on_meta(model):
                    model = AutoModelForCausalLM.from_pretrained(
                        str(model_path),
                        torch_dtype=weights,
                        low_cpu_mem_usage=False,
                        trust_remote_code=True,
                        device_map={"": str(device)},
                    )
                    ghosts = on_meta(model)
                    if ghosts:
                        return {
                            "status": "refused",
                            "reason": (f"the base model loaded with {len(ghosts)} "
                                       f"parameters that have no weights behind them "
                                       f"(first: {ghosts[0]}); nothing can be trained from it"),
                            "at": now_iso(),
                        }
                else:
                    model.to(device)

                from warp2.train.lora import carry_lora
                attached = (carry_lora(model, carry_from, r=rank, lora_alpha=rank * 2,
                                       small_home=small_home(self.state_dir))
                            if carry_from else
                            inject_lora(model, r=rank, lora_alpha=rank * 2))
                peft_model = attached["model"]
                told.say("adapter", carried=bool(attached.get("carried")),
                         because=str(attached.get("reason", "")),
                         carried_from=str(attached.get("carried_from", "")))
                # Intention: AND THE ADAPTERS TOO. PEFT builds new layers
                # beside the base ones, and a new layer follows the base
                # model's device only when that device is real. Refused
                # rather than moved if it still is not, because a trainer
                # that quietly trains nothing is the thing this whole file
                # was already failing at, fourteen times over.
                ghosts = on_meta(peft_model)
                if ghosts:
                    return {
                        "status": "refused",
                        "reason": (f"{len(ghosts)} adapter or base parameters have no "
                                   f"weights behind them (first: {ghosts[0]}); the run would fail in the backward pass"),
                        "at": now_iso(),
                    }
                # Intention: KEEP LESS ON THE CARD WHILE LEARNING (2026-09-24: two
                # rounds out of card memory at step 6-7). Gradient checkpointing
                # recomputes each layer's inner values on the way back instead of
                # holding them all — slower a step, a fraction of the memory — and
                # the cache a model keeps for writing is not needed for learning.
                if device.type == "cuda":
                    try:
                        peft_model.gradient_checkpointing_enable(
                            gradient_checkpointing_kwargs={"use_reentrant": False})
                        peft_model.enable_input_require_grads()
                        peft_model.config.use_cache = False
                        told.say("checkpointing", on=True)
                    except Exception as exc:
                        told.say("checkpointing", on=False, why=f"{type(exc).__name__}: {exc}")
                optimizer = torch.optim.AdamW(peft_model.parameters(), lr=learning_rate)

                device = next(peft_model.parameters()).device
                print(f"WARP3_TRAIN_BEGIN epochs={epochs} "
                      f"samples={len(active_samples)}", flush=True)
                # Intention: WHAT THE CARD HAD FREE, written down, so an out of
                # memory can be read as "something else held the card" or "an
                # example was too long" instead of guessed at (2026-09-24).
                free_mb = total_mb = 0
                if device.type == "cuda":
                    free_b, total_b = torch.cuda.mem_get_info(device)
                    free_mb, total_mb = free_b // 2**20, total_b // 2**20
                told.say("loaded", device=str(device),
                         samples=len(active_samples), card_free_mb=free_mb, card_mb=total_mb)
                accum_steps = max(1, int(gradient_accumulation_steps))
                use_cuda = device.type == "cuda"
                # Intention: the autocast follows the weights. bf16 weights run
                # under bf16; fp32 weights on a card without bf16 keep the fp16
                # autocast they always had.
                amp_dtype = (weights if weights != torch.float32 else torch.float16) if use_cuda else torch.float32

                from warp2.tags.dehydrate import hydrate_text   # BUILD_LOG 2649: rows are taught in plain words
                from warp2.train.answer_loss import chat_parts
                from warp2.train.teach_example import teach_example
                from warp2.train.teach_order import teach_order

                def tokenize(text):
                    """Intention: plain token ids, no marks added — the chat shape already carries its own."""
                    return tokenizer(text, add_special_tokens=False)["input_ids"]

                def step_now():
                    """Intention: one optimizer step over what has been added, clipped as it always was."""
                    torch.nn.utils.clip_grad_norm_(peft_model.parameters(), max_norm=1.0)
                    optimizer.step()
                    optimizer.zero_grad()

                def parts_of(row):
                    """Intention: a row's prompt and answer, exactly as it is taught."""
                    return chat_parts(hydrate_text(row.get("instruction", "")), row.get("response", ""))

                def read_held_back(ep, step):
                    """Intention (BUILD_LOG 1488): the loss on the rows held back; the adapter kept when it is the
                    lowest so far; "stop" the first time it rises above the lowest."""
                    nonlocal best_dir
                    if not validation:
                        return ""
                    loss = loss_on(peft_model, tokenize, validation, int(max_length), device, amp_dtype, use_cuda,
                                   parts_of)
                    said = watch.read(loss)
                    told.say("held_back", epoch=ep, step=step, loss=None if loss is None else round(loss, 4),
                             rows=len(validation), said=said, seconds=round(time.monotonic() - started, 1))
                    if said == "keep":
                        best_dir = self.ckpt_dir / "adapter-best"
                        peft_model.save_pretrained(str(best_dir))
                    return said

                every = check_every(len(validation)) if validation else 0
                stopped_early = False
                # Intention (2026-10-09, check A12): every example actually
                # taught, over all epochs. A round that taught none is not a
                # completed round, whatever else happened.
                taught_steps = 0
                for ep in range(1, epochs + 1):
                    if stopped_early:
                        break
                    peft_model.train()
                    total_loss = 0.0
                    step_count = 0
                    pending = 0
                    optimizer.zero_grad()
                    # Intention (check A2): EVERY ROW, EVERY EPOCH, in an order
                    # drawn by its own weight — not the first fifty in file order.
                    order = teach_order([weight_of(s) for s in active_samples], seed=f"{ep}")
                    cluster_expanded = False
                    for sample_idx in order:
                        sample = active_samples[sample_idx]
                        # Intention: every row taught in dehydrated tags, whatever made it
                        # (Andrew, 2026-09-24) — the one place all training text passes.
                        prompt, answer = chat_parts(hydrate_text(sample.get("instruction", "")),
                                                    sample.get("response", ""))
                        weight = weight_of(sample)
                        # Intention: AN EXAMPLE THE CARD CANNOT HOLD IS TAUGHT IN
                        # SMALLER PIECES, NOT THE END OF THE ROUND (2026-09-24: two
                        # rounds died at step 6 and 7 with CUDA out of memory).
                        # The room halves until it fits; the answer is split, never
                        # cut (check A9). One that fits at no room is passed over
                        # and said. Nothing is set: the room is found by trying.
                        length = int(max_length)
                        unweighted_loss = None
                        while length >= 64:
                            try:
                                unweighted_loss = teach_example(peft_model, tokenize, prompt, answer, weight,
                                                                length, device, amp_dtype, use_cuda, accum_steps)
                                break
                            except Exception as oom:  # OutOfMemoryError, or AcceleratorError on torch 2.11
                                if "out of memory" not in str(oom).lower():
                                    raise
                                optimizer.zero_grad(set_to_none=True)
                                pending = 0
                                if use_cuda:
                                    torch.cuda.empty_cache()
                                told.say("shortened", epoch=ep, sample=sample_idx, length=length // 2)
                                length //= 2
                        if unweighted_loss is None:
                            told.say("passed_over", epoch=ep, sample=sample_idx,
                                     why="it had nothing to teach or did not fit on the card at any length")
                            continue

                        pending += 1
                        if pending >= accum_steps:
                            step_now()
                            pending = 0

                        total_loss += unweighted_loss
                        step_count += 1
                        print(f"WARP3_TRAIN_STEP epoch={ep} step={step_count} "
                              f"loss={unweighted_loss:.4f} "
                              f"weight={weight:.3f}", flush=True)
                        told.say("step", epoch=ep, step=step_count,
                                 loss=round(unweighted_loss, 4),
                                 weight=round(weight, 4),
                                 seconds=round(time.monotonic() - started, 1))

                        # Intention (BUILD_LOG 1488): read on the held-back rows as the round goes; the first rise
                        # above the lowest ends the round where it stands.
                        if every and step_count % every == 0:
                            if pending:
                                step_now()
                                pending = 0
                            if read_held_back(ep, step_count) == "stop":
                                stopped_early = True
                                break

                        # User intention (Andrew, 2026-09-27):
                        # "and if it is training and it hits this it trains like this on all of its data in that thing like this."
                        if unweighted_loss <= 0.05 and not cluster_expanded:
                            cluster_expanded = True
                            try:
                                from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                                from warp2.train.speaking import Speaking
                                skill_lbl = (dpath.name if dpath.is_dir()
                                             else dpath.parent.name)
                                # Intention (2026-10-17, BUILD_LOG 305): the
                                # expansion prints nothing for minutes; the
                                # child says it is still working, and the
                                # progress file says how long it took.
                                told.say("cluster_began", epoch=ep, step=step_count, rows=len(active_samples))
                                with Speaking("cluster_expansion") as speaking:
                                    CentroidClusterTrainingEngine(state_dir=self.state_dir).process_dataset(
                                        label=skill_lbl,
                                        dataset=active_samples,
                                    )
                                told.say("cluster_ended", epoch=ep,
                                         seconds=round(time.monotonic() - speaking.began, 1))
                            except Exception as exc:
                                noted("warp2/train/finetune.py:LoRATrainer.train_epoch", exc)

                    # Intention: what was added at the end of the epoch is
                    # stepped, not thrown away by the next epoch's zero_grad.
                    if pending:
                        step_now()
                        pending = 0
                    taught_steps += step_count
                    avg_train_loss = total_loss / max(1, step_count)
                    if not stopped_early and read_held_back(ep, step_count) == "stop":
                        stopped_early = True
                    epoch_history.append({
                        "epoch": ep,
                        "train_loss": round(avg_train_loss, 4),
                        "eval_loss": watch.readings[-1] if watch.readings else None,
                    })

                if taught_steps == 0:
                    told.say("failed", reason="no example could be taught",
                             seconds=round(time.monotonic() - started, 1))
                    told.close()
                    return {"status": "error", "reason": "no example could be taught "
                            "(every one was passed over)", "at": now_iso()}

                # Persist actual adapter tensors, not checkpoint metadata alone.
                adapter_dir = self.ckpt_dir / ("adapter-" + str(time.time_ns()))
                # Intention (BUILD_LOG 1488): the round's adapter is the one kept where the held-back loss was lowest,
                # when one was kept; a round with nothing held back keeps its last, as before.
                if best_dir is not None and (best_dir / "adapter_config.json").is_file():
                    import shutil
                    shutil.move(str(best_dir), str(adapter_dir))
                    told.say("kept_best", held_back_loss=round(watch.best, 4), readings=len(watch.readings),
                             stopped_early=stopped_early)
                else:
                    peft_model.save_pretrained(str(adapter_dir))
                tokenizer.save_pretrained(str(adapter_dir))
                if not (adapter_dir / "adapter_config.json").is_file() or not any(
                    (adapter_dir / name).is_file()
                    for name in ("adapter_model.safetensors", "adapter_model.bin")
                ):
                    raise RuntimeError("PEFT did not save adapter weights and configuration")
                try:
                    from warp2.house.held_small.door import WEIGHTS, door_of, small_home
                    door = door_of(small_home(self.state_dir))
                    for file in sorted(f for f in adapter_dir.glob(WEIGHTS) if f.is_file()):
                        door.keep(adapter_dir, file)
                except Exception as exc:
                    noted("warp2/train/finetune.py:LoRATrainer.keep_small", exc)
            except Exception as exc:
                log.exception("Fine-tuning failed")
                told.say("failed", reason=f"{type(exc).__name__}: {exc}",
                         seconds=round(time.monotonic() - started, 1))
                told.close()
                return {"status": "error", "reason": f"{type(exc).__name__}: {exc}",
                        "at": now_iso()}

        duration = round(time.monotonic() - started, 3)
        told.say("finished", seconds=duration,
                 final_train_loss=epoch_history[-1]["train_loss"] if epoch_history else None)
        told.close()

        # Save checkpoint metadata & adapter configuration
        final_metrics = {
            "model_name": self.model_name,
            "total_samples": len(samples),
            "epochs": epochs,
            "rank": rank,
            "learning_rate": learning_rate,
            "final_train_loss": epoch_history[-1]["train_loss"],
            "final_eval_loss": epoch_history[-1]["eval_loss"],
            "best_eval_loss": None if watch.best is None else round(watch.best, 4),
            "eval_readings": list(watch.readings),
            "held_back_rows": len(validation),
            "history": epoch_history,
            "seconds": duration,
            "trained_at": now_iso(),
            "real_training": True,
            "weighted": bool(any("weight" in sample for sample in samples)),
            "evaluation_status": "not_evaluated",
        }

        ckpt_path = self.ckpt_mgr.save_checkpoint(
            epoch=epochs,
            metrics=final_metrics,
        )

        # Return the adapter already saved and checked above. CheckpointManager
        # owns metadata; a second, unchecked save there could fail silently and
        # leave callers trying to load a directory containing only JSON.
        # Intention (check A12): whether the adapter asked to be carried
        # really was, so the round is judged against the right bar.
        return {
            "status": "completed",
            "checkpoint": {"path": str(ckpt_path)},
            "adapter_path": str(adapter_dir),
            "metrics": final_metrics,
            "carried": bool(attached.get("carried")) if carry_from else False,
            "carry_reason": str(attached.get("reason", "")),
            "at": now_iso(),
        }


# Intention: the runtime owns this child and can terminate model loading or training.
if __name__ == "__main__":
    import sys
    result = LoRATrainer(sys.argv[1], sys.argv[2]).train_epoch(
        sys.argv[3], carry_from=(sys.argv[4] if len(sys.argv) > 4 else ""))
    print("WARP2_TRAIN=" + json.dumps(result, ensure_ascii=True), flush=True)
