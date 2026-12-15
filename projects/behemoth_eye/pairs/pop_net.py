# WARP3/projects/behemoth_eye/pairs/pop_net.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/pop_net.py
#  Used by   : pairs/pop_pair.py.
#  Uses      : pairs/revive.py (restarts dead-born nodes),
#              pairs/rest.py (optimizer state let go while not learning),
#              pairs/task_guard.py (every edit tried against the task first),
#              pairs/ability_probe.py (what ability is measured on),
#              pairs/compensate.py (a removed node's work handed on),
#              pairs/importance.py (what the task needs least is offered for removal),
#              pairs/useful_growth.py (new nodes start useful; growth where it helps),
#              pairs/pop_source.py (the tested pop network, its controller and
#              helpers), pairs/signed_model.py (its -1..1 nodes),
#              pairs/mould.py (a saved network is cast from the last one
#              built, not built from nothing - BUILD_LOG 1498),
#              pairs/fronts.py, pairs/targets.py (soft_loss);
#              pairs/kept_once.py (held-back examples, one tensor each); torch;
#              (stdlib) collections, copy, dataclasses, hashlib.
#  Description:
#    ONE pop network that learns a batch at a time and grows while it learns,
#    the way the adaptive layers trainer grows it: after every batch the
#    growth controller may change the graph, and when the graph is full it is
#    rebuilt bigger with everything learned carried over.
#  User intention (Andrew, 2026-09-19):
#    Every network in the Eye is the pop network. It learns from what the
#    machine sees, a batch at a time, not from a fixed dataset.
#    2026-11-09 23:15: "fix the popup network to[o]" - a saved network is not
#    built from nothing to be written over (BUILD_LOG 1498).
# ============================================================================
"""One growing pop network, trained a batch at a time."""
from __future__ import annotations

import hashlib
import math
from collections import deque
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import replace

import torch

from . import kept_once
from . import pop_source as pop
from .fronts import IMAGE, VECTOR, VECTOR_WIDTH, ThroughFront, VectorFront
from .ability_probe import AbilityProbe
from .compensate import compensating
from .importance import Importance, removal
from .useful_growth import best_level, gradient_map, growth_at, start_useful
from .revive import active_count, keep_one, refresh_dormant, revive
from .rest import enlist, learned, wake
from .resting_rows import RestingRows
from .task_guard import TaskEffectGuard
from .signed_model import SignedPopUpGraphModel
from .targets import soft_loss

# Intention: how many batches count as one "epoch" for the controller's
# end-of-epoch pass. The trainer ran that pass once per pass over a dataset —
# about 1,900 batches in the tested run. MEASURED 2026-09-19: at 20 batches an
# "epoch", the pass ran a hundred times more often than it was tested at and
# pruned a cat network from 31 nodes to 2 in 500 batches, after which it knew
# nothing. Here there is no fixed dataset, so it is a count of batches.
BATCHES_PER_EPOCH = 500

# Intention (BUILD_LOG 921, measured live 2026-10-29): the most rows one
# class-taught batch keeps in the ability probe (an even random sample; a
# smaller batch is kept whole, as before). Concept pairs were taught batches
# of 8,000-41,000 rows; sixteen kept whole per network held 11.8 GB on the
# graphics card and the runner's private memory reached 25 GB in one
# train_eye. The probe measures ability on a sample, as the painter's does.
# Intention (Claude, 2026-11-01, measured live on runner 1836 by the memory
# card at 16:51 UTC): at 4096 rows the probes of the concept pairs again held
# 7.9 GB on the graphics card (704 kept batches of [4096, 512] = 5.6 GB, the
# rest [~3170, 512]), and the runner's private memory went from 3.1 GB to
# 16.4 GB in one hour and stayed there after train_eye. The bound grew with
# the number of pairs. 1024 rows keeps one network's probe at most 32 MB of
# 512-wide rows (16 batches); every row still trains the step, only what
# ability is measured on shrinks. A stand-in reads two batches, and "a couple
# of hundred rows settle it" (`_probe_inputs`), so 1024 still settles it.
PROBE_ROWS = 1024

# Intention: how many of the controller's recent events are kept to be read.
# It writes several every batch; kept without a bound they fill memory.
EVENTS_KEPT = 200

# Intention: how many held-back examples the network is checked on. The
# controller's growth decisions read a validation loss and accuracy, and they
# must come from examples it did not learn from.
HELD_BACK = 256


def seed_of(name: str) -> int:
    """Intention: a start seed from the network's name — the same name starts the same way on every machine."""
    return int.from_bytes(hashlib.blake2b(str(name).encode("utf-8"), digest_size=8).digest(), "little") % (2**31)


def device_of(prefer: str = "") -> torch.device:
    """Intention: the GPU when there is one (Andrew's standing rule), else the CPU."""
    if prefer:
        return torch.device(prefer)
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _mean_one(weights, count: int, device) -> torch.Tensor | None:
    """Intention: per-row weights scaled to average one (as soft_loss scales them); None when there are none, or none above nought."""
    if weights is None:
        return None
    w = torch.as_tensor(weights, dtype=torch.float32, device=device).reshape(-1).clamp(min=0.0)
    if int(w.numel()) != count or float(w.sum()) <= 0.0:
        return None
    return w * (count / w.sum())


class PopNet:
    """A pop network with its growth controller and optimizer.

    Intention: the model, the controller and the optimizer change together
    when the graph is rebuilt, so they are kept in one place.
    """

    def __init__(self, name: str, classes: int, kind: str = IMAGE, device: str = "",
                 config=None, width: int = VECTOR_WIDTH, model=None, settings: dict | None = None) -> None:
        """Intention: built from the tested run's settings unless a saved config is given.

        `model` (BUILD_LOG 1498) is a network already made for these settings - a restore hands in a copy of the
        last one built, to be filled with the saved weights - so none is built from nothing here.

        `width` is how many numbers a vector input has; the Eye's parts each
        read their own width (a glimpse, a whole prime space), so it is theirs
        to say. Pictures ignore it.
        """
        if kind not in (IMAGE, VECTOR):
            raise ValueError(f"unknown input kind {kind!r}")
        if int(classes) < 2:
            raise ValueError("a pop network needs at least two classes")
        self.name, self.kind, self.classes = str(name), str(kind), int(classes)
        self.width = int(width)
        self.device = device_of(device)
        self.config = config if config is not None else self._tested_config()
        # Intention (pairs/best_settings.py): a network born with settings the lab has proven has them set on its
        # own config before it is built. None or empty: born exactly as before.
        if settings:
            from .best_settings import apply
            apply(self.config, settings)
        self.amp = bool(self.config.train.amp) and self.device.type == "cuda"
        self.model = model.to(self.device) if model is not None else self._built(self.config.graph)
        self.optimizer = pop.build_optimizer(self.model, self.config.train)
        self.scaler = torch.GradScaler(device="cuda", enabled=True) if self.amp else None
        self.controller = pop.build_adaptive_controller(self.config, self.model)
        # Intention (BUILD_LOG 2320): the held-back examples can rest on disk while the network is not used and come
        # back exactly (pairs/resting_rows.py) - in the live runner they were the largest thing held.
        self.held_x = RestingRows(HELD_BACK)
        self.held_t = RestingRows(HELD_BACK)
        self.batches, self.epoch = 0, 1
        # Save invalidation only: helper resets can change weights without
        # advancing training counters. This is not a model identity proof.
        self.checkpoint_revision = 0
        self.running = {"loss": 0.0, "accuracy": 0.0, "seen": 0}
        self.last_val = {"loss": 1.0, "accuracy": 0.0}
        self.events: deque = deque(maxlen=EVENTS_KEPT)
        # Intention: known to pairs/rest.py, so its optimizer state can be let
        # go while it is not learning (2026-10-02).
        enlist(self)
        self.probe = AbilityProbe(seed=seed_of(self.name))
        self._guard()
        self._wrap_edits()
        self.importance = Importance()
        self.last_ability = None
        # Intention (Claude, 2026-11-02, BUILD_LOG 1094): a network taught its
        # WHOLE set in every step (the say pair) is not a stream of new
        # batches, so its epoch cannot be "500 batches of a stream". It is
        # set by whoever teaches it so (PopPair.whole_set); `epoch_from` is
        # the batch its epoch began at. See `_epoch_due`.
        self.whole_set = False
        self.epoch_from = 0
        # Intention (Andrew, 2026-11-05: "freezing while it's running its previous concept pairs"): held from
        # growing while the parts its concept is made of are taught (warp2/capability/components.py).
        self.growth_held = False
        # Intention (2026-10-25, BUILD_LOG 586; Andrew's one-node rule, muse-540,
        # asked for by muse-541): the birth receipt — how many active nodes
        # this network had the moment it was born, read from the network
        # itself and kept for life, so "born at one" can be checked from the
        # network and not inferred from the config file or a later mask.
        # `restore` replaces it with the saved receipt.
        self.birth = {"active_nodes": self.nodes(), "read": "at_birth"}

    def _probe_inputs(self):
        """Intention: inputs to read the nodes on when one is removed — the two most recent batches.

        A stand-in is a straight-line fit (scale and constant), so a couple of
        hundred rows settle it; reading all sixteen probe batches on every
        tried edit made one painter epoch take minutes (measured 2026-10-01).
        """
        recent = list(self.probe.recent)[-2:]
        if not recent:
            return None
        width = recent[-1][0].shape[1:]
        rows = [b[0] for b in recent if b[0].shape[1:] == width]
        return torch.cat(rows).to(self.device) if rows else None

    def _wrap_edits(self) -> None:
        """Intention: every edit to this network — tried by the guard or applied for real — hands a removed node's work to its stand-in (pairs/compensate.py).

        (2026-11-02, BUILD_LOG 1088): a wrap already on the model is kept only
        when it serves THIS model and THIS network; one left from a network
        that was let go is replaced, so an edit never finds its network gone.
        """
        model = self.model
        current = getattr(model, "apply_edit", None)
        if getattr(current, "compensating", False) and current.serves(model, self):
            return
        model.apply_edit = compensating(type(model).apply_edit.__get__(model), model, self._probe_inputs)

    def _guard(self) -> None:
        """Every edit the controller proposes is tried against the task before it is applied (pairs/task_guard.py) — on THIS network.

        Intention (BUILD_LOG 1057, live 2026-11-01 19:26 UTC, train_eye
        child 14040): the guard holds its network weakly, and a guard copied
        with a checkpoint can be left pointing at a copy that was let go; the
        next edit then read None ("'NoneType' object has no attribute
        'probe'") and the whole train_eye step was lost. The guard is only
        ever asked by this network's own controller, so before each of this
        network's turns the guard is pointed at this network.
        """
        import weakref
        bundle = self.controller.bundle
        if not isinstance(bundle.validation, TaskEffectGuard):
            bundle.validation = TaskEffectGuard(self, bundle.validation)
        elif bundle.validation.net is not self:
            bundle.validation._net = weakref.ref(self)

    # -- building ------------------------------------------------------------

    def _tested_config(self):
        """Intention: the tested run's settings, with only what must differ changed."""
        config = pop.load_config(pop.TESTED_RUN)
        config.seed = seed_of(self.name)
        config.device = self.device.type
        config.train.compile = False
        config.data.image_size = 32
        return config

    def _built(self, graph_config):
        """A fresh pop network for this graph size, with this task's front.

        Intention: started from the seed of its name, so it is the same network
        every time it is built from nothing.
        """
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed_of(self.name))
            # Intention (BUILD_LOG 654, Andrew: no fixed blocks): a vector
            # network's nodes read its input directly (ThroughFront) — so it is
            # built with its feature width equal to the input's width.
            tiny = self.kind == VECTOR
            widths = [self.width] if tiny else self.config.model.stage_widths
            blocks = [1] if tiny else self.config.model.stage_blocks
            front = ThroughFront(self.width) if tiny else None
            model = SignedPopUpGraphModel(
                stage_widths=widths, stage_blocks=blocks,
                num_classes=self.classes, dropout=self.config.model.dropout,
                graph_config=graph_config, grouping_config=self.config.grouping,
                features=front)
            if self.kind == VECTOR and not tiny:
                model.features = VectorFront(self.width, model.feature_dim)
        return model.to(self.device)

    # -- learning ------------------------------------------------------------

    def hold(self, inputs: torch.Tensor, targets: torch.Tensor) -> None:
        """Intention: keep examples back for checking; they are never learned from.

        Intention (BUILD_LOG 2140): a row with an infinite or not-a-number value is not held - one such row makes
        every answer the same, and the check then stays fixed (the "game" pair sat at exactly 50% since 11-14)."""
        for x, t in zip(inputs.detach().cpu(), targets.detach().cpu()):
            if not _finite(x):
                continue
            # Intention (pairs/balanced_hold.py): a network of two answers keeps both answers held - when the hold
            # is full the oldest row of the commoner answer goes, not simply the oldest row.
            if self.classes == 2 and len(self.held_x) >= self.held_x.maxlen:
                from .balanced_hold import place_to_drop
                at = place_to_drop(self.held_t)
                self.held_x.drop(at)
                self.held_t.drop(at)
            self.held_x.append(x)
            self.held_t.append(t)

    def learn(self, inputs: torch.Tensor, targets: torch.Tensor,
              weights: torch.Tensor | None = None, rate: float = 1.0) -> dict:
        """One batch, then the controller's turn, exactly as the trainer does it.

        Intention: `targets` is a spread over the classes, so the same step
        teaches the normal network and the inverse one. `weights`, when given,
        is how much each example counts (Andrew: every item with its own
        weight). `rate` is how many trains this step stands for: the step's
        size is multiplied by it for this step only (tensegrity training uses
        weights as the number of trains, Andrew 2026-09-19).
        """
        targets = targets.to(self.device)

        def loss_for(index):
            """Intention: the loss on the whole batch (index None) or on the probe's sampled rows, each row with its own weight."""
            wanted = targets if index is None else targets[index]
            by = weights if (weights is None or index is None) else weights.to(self.device)[index]

            # Intention: the batch loss for these logits, each row with its own weight.
            def loss_of(logits):
                return soft_loss(logits.float(), wanted, by)
            return loss_of

        # Intention: how many rows the network named right, for the step's ability count.
        def right_of(logits):
            return (logits.argmax(dim=1) == targets.argmax(dim=1)).float().sum().item()
        # Intention (BUILD_LOG 921, measured live 2026-10-29): a batch bigger
        # than PROBE_ROWS is kept in the ability probe as an even sample of
        # PROBE_ROWS rows, as the painter's batches are (`_probe_entry`).
        return self._step(inputs, loss_for(None), right_of, int(targets.size(0)), rate,
                          kept=self._probe_entry(inputs, PROBE_ROWS, loss_for))

    def learn_values(self, inputs: torch.Tensor, values: torch.Tensor, rate: float = 1.0,
                     weights: torch.Tensor | None = None, keep: int = 0, value_shape=None,
                     pixel_weights: torch.Tensor | None = None) -> dict:
        """One batch that teaches values, not classes: each output, squashed to -1..1, toward its value.

        Intention: for the parts of the Eye that answer with values — the
        painter's pixels — the same network and the same controller turns,
        with a squared-error loss. The painter supplies `value_shape` to add
        pooled structure and edge losses; its ability probe uses that same
        objective, including when it retains only some rows.
        `weights` (2026-10-04, Andrew: "We should try to get all of them
        fixed"): how much each row counts, scaled to average one as
        soft_loss does — many pictures taught in one step each keep their own
        weight instead of sharing the mean. `keep`: how many of the rows the
        ability probe keeps (an even random sample; 0 keeps them all) — see
        `_probe_entry`. The answer carries each row's loss ("each", on the
        processor) so a caller can tell how each picture did.
        """
        from .value_loss import value_loss
        values = values.to(self.device).float()
        share = _mean_one(weights, int(values.size(0)), self.device)
        # Intention (BUILD_LOG 666): each value's own weight, when given (value_loss pixel_weights).
        each_value = pixel_weights.to(self.device).float() if pixel_weights is not None else None

        # Intention: each row's value loss (squashed to -1..1), so the caller can tell how each picture did.
        def each_of(logits, wanted=values, by=each_value):
            return value_loss(torch.tanh(logits.float()), wanted, value_shape, pixel_weights=by)

        # Intention: the value loss on the whole batch (index None) or on the probe's rows, each row and value with its own weight.
        def loss_for(index):
            wanted = values if index is None else values[index]
            by = each_value if (each_value is None or index is None) else each_value[index]
            part = share if (share is None or index is None) else _mean_one(share[index], int(index.numel()), self.device)

            # Intention: the weighted mean value loss for these logits.
            def loss_of(logits):
                each = each_of(logits, wanted, by)
                return each.mean() if part is None else (each * part).mean()
            return loss_of

        # Intention: a row counts as right when every value it gave has the sign of the value wanted.
        def right_of(logits):
            return float((torch.sign(torch.tanh(logits.float())) == torch.sign(values)).all(dim=1).sum())
        return self._step(inputs, loss_for(None), right_of, int(values.size(0)), rate,
                          kept=self._probe_entry(inputs, keep, loss_for), each_of=each_of)

    def _probe_entry(self, inputs: torch.Tensor, keep: int, loss_for) -> tuple | None:
        """What the ability probe keeps of a batch: an even random sample of `keep` rows and their own loss; None keeps the whole batch.

        Intention (2026-10-04, measured live): the probe was made for batches
        of one level of one picture; taught many pictures at once a batch was
        tens of thousands of rows, sixteen of them were held on the graphics
        card (up to about 5 GB) and every tried edit read them all. The
        caller says how many rows stand for the batch — the painter, the rows
        one picture has at that level — so the probe holds what it was made
        for, drawn evenly from every picture in the batch.
        """
        count = int(inputs.size(0))
        if keep <= 0 or keep >= count:
            return None
        index = torch.tensor(sorted(self.probe.draw.sample(range(count), int(keep))), dtype=torch.long)
        return inputs.detach()[index.to(inputs.device)].to(self.device), loss_for(index.to(self.device))

    def _step(self, inputs: torch.Tensor, loss_of, right_of, size: int, rate: float,
              kept: tuple | None = None, each_of=None) -> dict:
        """One optimizer step on a loss, with the step's size times `rate`, then the controller's turn.

        Intention: the one way a pop network takes a step, whatever it is
        taught, so the rate, the counting and the growth turns never differ.
        A network the controller's edits left with no node gets one first, and
        a resting network's packed statistics are opened out (pairs/rest.py).
        """
        wake(self.model)
        self._keep_one()
        self.model.train(True)
        inputs = inputs.to(self.device)
        self.optimizer.zero_grad(set_to_none=True)
        autocast = (torch.autocast(device_type="cuda", dtype=torch.float16)
                    if self.amp else nullcontext())
        with autocast:
            logits = self.model(inputs)
            loss = loss_of(logits)
        rates = [group["lr"] for group in self.optimizer.param_groups]
        for group in self.optimizer.param_groups:
            group["lr"] = group["lr"] * float(rate)
        if self.scaler is not None:
            self.scaler.scale(loss).backward()
            self.scaler.step(self.optimizer)
            self.scaler.update()
        else:
            loss.backward()
            self.optimizer.step()
        learned(self)
        for group, lr in zip(self.optimizer.param_groups, rates):
            group["lr"] = lr
        self.importance.read(self.model)
        self._refresh_dormant()
        right = right_of(logits)
        probe_inputs, probe_loss = kept if kept is not None else (inputs.detach(), loss_of)
        self.probe.add((probe_inputs, probe_loss, float(loss.item()), self.batches))
        self._count(float(loss.item()), right, size)
        self._batch_turn()
        self.batches += 1
        if self._epoch_due():
            self._epoch_turn()
        said = {"loss": round(float(loss.item()), 4), "right": int(right), "of": size, "nodes": self.nodes()}
        if each_of is not None:
            said["each"] = each_of(logits.detach()).cpu()
        return said

    def _epoch_due(self) -> bool:
        """Whether this batch ends an epoch.

        Intention: a network learning from a stream ends an epoch every
        BATCHES_PER_EPOCH batches, as measured on 2026-09-19 (unchanged). A
        network taught its whole set in every step ends one when its ability
        probe has been filled with its own batches since the last epoch —
        the probe's own size (AbilityProbe.each), not a number set by hand
        (Muse-1070: "the probe gives the floor").
        MEASURED 2026-11-02 on this PC (command lane, claude-hourly-1530-
        epochdiag), the five "hello , friend !" rows taught to a fresh say
        pair: with 500 it is 1 node and still wrong after 600 steps; with the
        probe's size (8) it says the answer at step 130 with 4 nodes, and
        three answers together at step 364. Ending the epoch only when the
        loss makes no new low (Muse's second half) never ended it: on the
        same rows the loss falls a little every step (1.62 to 1.41 in 256
        steps) while one node cannot hold the words. Growth itself is still
        asked for by the task: the controller and `_grow_where_it_helps`
        judge at each turn whether a node is wanted.
        """
        if not self.whole_set:
            return self.batches % BATCHES_PER_EPOCH == 0
        return self.batches - int(self.epoch_from) >= self.probe.each

    def _count(self, loss: float, right: float, size: int) -> None:
        """Intention: the running loss and accuracy the controller reads, since the epoch began."""
        seen = self.running["seen"] + size
        self.running["loss"] = (self.running["loss"] * self.running["seen"] + loss * size) / seen
        self.running["accuracy"] = (self.running["accuracy"] * self.running["seen"] + right) / seen
        self.running["seen"] = seen

    def _metrics(self) -> dict:
        """Intention: the running figures in the shape the controller reads."""
        return {"loss": float(self.running["loss"]), "accuracy": float(self.running["accuracy"])}

    def _batch_turn(self) -> None:
        """The trainer's batch callback — edits in place, a rebuild when full.

        Intention: NOT BEFORE THE FIRST EPOCH PASS. The controller's batch
        edits read each group's pressure from an average it only forms at the
        end of an epoch; before that it reads ONE batch's pressure and calls it
        "sustained". MEASURED 2026-09-19 on a two-class task: from batch 1 it
        pruned 77 nodes to 9 in 40 batches and the network never learned one
        of the classes (0.54 / 0.00); with no edits at all the same network
        learned both (1.00 / 0.00). So the network learns plainly until the
        first epoch pass has formed that average, then the controller grows
        and prunes on what has actually been sustained.
        """
        if self.epoch <= 1:
            return
        self._guard()
        self._wrap_edits()
        events = self.controller.end_of_batch_events(self._metrics(), self.last_val)
        pop.reset_for_edits(self.model, self.optimizer, events)
        self._start_grown(events)
        self.events.extend(events)
        self._rebuild_if_asked()

    def _revive(self) -> None:
        """Intention: restart any node left with nothing coming in, and say so in the events.

        A node with all-zero incoming weights never learns again (2026-10-01:
        the live painter had 93 of 165 such nodes and drew only grey). This is
        the check that keeps it from happening silently: run on restore and at
        every epoch turn, it finds them and starts them again.
        """
        brought = revive(self.model, self.optimizer, self.name)
        if brought:
            self.checkpoint_revision += 1
            self.events.append({"type": "nodes_revived", "count": len(brought), "nodes": brought[:20]})
        self._keep_one()

    def _refresh_dormant(self) -> None:
        """Intention (2026-10-09, fix 4.5): one node gone dormant started again, and said so in the events."""
        started = refresh_dormant(self.model, self.optimizer, self.importance, self.name)
        if started:
            self.checkpoint_revision += 1
            self.events.append({"type": "node_refreshed", "node": started})

    def _keep_one(self) -> None:
        """Intention: a network with no active node gets one again (pairs/revive.py keep_one) — it cannot learn with none."""
        started = keep_one(self.model, self.optimizer, self.name)
        if started:
            self.checkpoint_revision += 1
            self.events.append({"type": "started_from_no_nodes", "node": started})

    def _epoch_turn(self) -> None:
        """Intention: check on the held-back examples, then the controller's epoch pass (its guard and its edits first pointed at this network, BUILD_LOG 1057, 1088)."""
        self._guard()
        self._wrap_edits()
        self._revive()
        self.last_val = self.check()
        events = self.controller.end_of_epoch_events(self.epoch, self._metrics(), self.last_val)
        pop.reset_for_edits(self.model, self.optimizer, events)
        self._start_grown(events)
        self.events.extend(events)
        self._rebuild_if_asked()
        self._offer_removals()
        self._grow_where_it_helps()
        self.epoch += 1
        self.epoch_from = self.batches
        self.running = {"loss": 0.0, "accuracy": 0.0, "seen": 0}

    def _start_grown(self, events) -> None:
        """Intention: every node an edit grew starts useful — nothing coming in, gate open, outgoing along the loss's strongest pull (pairs/useful_growth.py)."""
        from adaptive_layers.model import _parse_node_id
        entries = self.probe.batches()
        if not entries:
            return
        for event in events or []:
            if event.get("type", "edit_applied") != "edit_applied" or event.get("action") not in ("add_node", "push_node"):
                continue
            node_id = str(event.get("node_id", ""))
            if not node_id:
                continue
            level, index = _parse_node_id(node_id)
            start_useful(self.model, level, index, gradient_map(self.model, entries, level))

    def _ability(self) -> float:
        """Intention: the loss on the probe batches now — the measure of ability (lower is better)."""
        from .task_guard import _losses
        found = [x for x in _losses(self.model, self.probe.batches()) if x is not None]
        return sum(found) / len(found) if found else float("inf")

    def _grow_where_it_helps(self) -> None:
        """When an epoch ends no better than the last, one node is grown where a new node would cut the loss fastest.

        Intention: growth is asked for by the task, not by a schedule — only
        when ability has stopped improving. Where is read from the loss's
        pull on each level (useful_growth.best_level); the edit goes through
        the guard like every other, and the node starts useful. A node grown
        here that never comes to matter is offered for removal later by
        importance, so the network stays the smallest for the job.
        """
        if getattr(self, "growth_held", False):
            return
        now = self._ability()
        before, self.last_ability = self.last_ability, now
        if before is None or now < before:
            return
        level, score = best_level(self.model, self.probe.batches())
        proposal = growth_at(self.model, level) if score > 0.0 else None
        if proposal is None:
            return
        from adaptive_layers.automation import ControllerContext
        context = ControllerContext(epoch=self.epoch, train_loss=float(self.running["loss"]),
                                    val_loss=float(self.last_val.get("loss", 0.0)),
                                    train_accuracy=float(self.running["accuracy"]),
                                    val_accuracy=float(self.last_val.get("accuracy", 0.0)))
        if not self.controller.bundle.validation.validate(proposal, context).accepted:
            return
        if self.model.requires_external_rebuild(proposal):
            said = self._rebuild({"proposal": proposal, "plan": self.model.plan_external_rebuild(proposal)})
            self.events.append({"type": "grown_where_it_helps", "level": level, "pull": round(score, 5), **said})
            return
        result = self.model.apply_edit(proposal)
        if result is None:
            return
        pop.reset_for_edits(self.model, self.optimizer, [result])
        self._start_grown([dict(result, type="edit_applied")])
        self.events.append({"type": "grown_where_it_helps", "level": level, "pull": round(score, 5),
                            "node": result.get("node_id")})

    def _offer_removals(self) -> None:
        """Intention: the nodes the task needs least are offered for removal, least first, each through the guard — stopping at the first one whose removal would cost ability (pairs/importance.py).

        The controller removes by how nodes fire together; this removes by
        what the task measures, so the network becomes the smallest that does
        the job. It stops where the task says stop — no count is set.
        """
        from adaptive_layers.automation import ControllerContext
        context = ControllerContext(epoch=self.epoch, train_loss=float(self.running["loss"]),
                                    val_loss=float(self.last_val.get("loss", 0.0)),
                                    train_accuracy=float(self.running["accuracy"]),
                                    val_accuracy=float(self.last_val.get("accuracy", 0.0)))
        guard = self.controller.bundle.validation
        removed, harms, stopped = [], [], None
        for _, level, index in self.importance.least(self.model):
            # Intention (2026-10-03): never the last node — a network with
            # none answers nought for everything and cannot learn again.
            if active_count(self.model) <= 1:
                break
            proposal = removal(self.model, level, index)
            if proposal is None:
                continue
            decision = guard.validate(proposal, context)
            if not decision.accepted:
                stopped = {"node": "L%d_N%d" % (int(level), int(index)),
                           "harm": _harm_of(decision), "reason": str(getattr(decision, "reason", ""))}
                # Intention (Muse-1073, BUILD_LOG 1098): the probe loss the
                # harm was measured against, filed beside it when the guard
                # measured one (never made up), so the share reads off the row.
                loss = _metric_of(decision, "probe_loss")
                if loss is not None:
                    stopped["probe_loss"] = loss
                break
            result = self.model.apply_edit(proposal)
            if result is None:
                continue
            pop.reset_for_edits(self.model, self.optimizer, [result])
            # Native prune/pull effects name the removed slot in node_id;
            # merge/split effects use retired_node_id. Keep either identity.
            removed.append(str(result.get("retired_node_id") or result.get("node_id", "")))
            harms.append(_harm_of(decision))
        if removed:
            # Intention (Muse-1071, BUILD_LOG 1096): each removal's cost on the
            # probe ("harm", what the guard measured) is filed beside the node,
            # with the node the pass stopped at and the count left, so a
            # peak-to-stable claim can be checked node by node.
            self.events.append({"type": "removed_as_least_needed", "count": len(removed), "nodes": removed[:20],
                                "harm": harms[:20], "stopped_at": stopped, "left": int(active_count(self.model))})

    def held_batch(self):
        """Intention (2026-11-07): the held-back rows as one probe batch (inputs, loss_of) - the rows this network never
        learned, which is what an edit is judged on; None when none are held."""
        self._only_this_shape()
        if not self.held_x:
            return None
        inputs = torch.stack(list(self.held_x)).to(self.device)
        targets = torch.stack(list(self.held_t)).to(self.device)
        return inputs, (lambda logits: soft_loss(logits.float(), targets))

    def held_noise(self) -> float:
        """Intention (2026-11-07): the measured spread of the held loss - the standard error of the per-row losses as a
        share of their mean. An edit that moves the held loss by no more than this is "as able": the tolerance is
        measured from the rows, not set. 0.0 with fewer than two held rows."""
        held = self.held_batch()
        if held is None:
            return 0.0
        inputs, _ = held
        targets = torch.stack(list(self.held_t)).to(self.device)
        was = self.model.training
        self.model.train(False)
        with torch.inference_mode():
            each = -(targets * torch.log_softmax(self.model(inputs).float(), dim=1)).sum(dim=1)
        self.model.train(was)
        n = int(each.numel())
        mean = float(each.mean()) if n else 0.0
        if n < 2 or mean <= 0.0:
            return 0.0
        return float(each.std(unbiased=True)) / (n ** 0.5) / mean

    def check(self) -> dict:
        """Loss and accuracy on the held-back examples.

        Intention: with nothing held back yet it says the running figures,
        which is what the trainer's stale starting value stood in for.
        """
        if not self.held_x:
            return {"loss": float(self.running["loss"] or 1.0),
                    "accuracy": float(self.running["accuracy"])}
        # Intention: A PAIR THAT HAS GROWN CANNOT BE CHECKED ON ITS OLD SHAPE
        # (#128). The activation pair gains a class every time a concept is
        # made, so a target held back when it had twelve names does not stack
        # with one held at twenty-one — measured on the live Eye: "stack
        # expects each tensor to be equal size, but got [12] at entry 0 and
        # [21] at entry 57", which stopped the whole Eye step. The newest
        # held-back example is the shape this pair is now, and the ones from
        # before it are let go rather than carried as a crash waiting to
        # happen.
        self._only_this_shape()
        if not self.held_x:
            return {"loss": float(self.running["loss"] or 1.0),
                    "accuracy": float(self.running["accuracy"])}
        inputs = torch.stack(list(self.held_x)).to(self.device)
        targets = torch.stack(list(self.held_t)).to(self.device)
        self.model.train(False)
        with torch.inference_mode():
            logits = self.model(inputs).float()
            loss = soft_loss(logits, targets).item()
            right = (logits.argmax(dim=1) == targets.argmax(dim=1)).float().mean().item()
        return {"loss": float(loss), "accuracy": float(right)}

    def _only_this_shape(self) -> None:
        """Intention: the held-back set, as the pair is NOW — its own class count.

        The newest held example is not the measure: one may be held between a
        class being added and the network being widened, and then it is wider
        than the network's own answer. What the network can be checked against
        is what it can answer, which is `self.classes`.
        """
        if not self.held_x:
            return
        wide_x = self.held_x[-1].shape
        kept = [(x, t) for x, t in zip(self.held_x, self.held_t)
                if x.shape == wide_x and int(t.shape[-1]) == int(self.classes)]
        if len(kept) == len(self.held_x):
            return
        self.held_x.clear()
        self.held_t.clear()
        for x, t in kept:
            self.held_x.append(x)
            self.held_t.append(t)

    # -- growing -------------------------------------------------------------

    def _rebuild_if_asked(self) -> None:
        """Intention: a full graph is rebuilt bigger between batches, never mid-batch."""
        request = self.controller.consume_rebuild_request()
        if request is not None:
            self.events.append(self._rebuild(request))

    def _rebuild(self, request: dict) -> dict:
        """The trainer's external rebuild, with this task's front carried over.

        Intention: the same steps as adaptive_layers' `_apply_external_rebuild`
        — bigger bank or more levels, everything learned copied across, the
        edit applied, the optimizer state moved over. The one difference is
        that a vector task keeps its vector front instead of getting a picture
        front back.
        """
        proposal, plan = request["proposal"], dict(request.get("plan", {}))
        graph = self.config.graph
        bank = max(int(plan.get("target_node_bank_size", graph.node_bank_size)), graph.node_bank_size)
        levels = max(int(plan.get("target_max_levels", graph.max_levels)), graph.max_levels)
        active = int((self.model.active_mask > 0.5).sum().item())
        if proposal.action in {"add_node", "push_node"} and active >= graph.max_nodes:
            return {"type": "model_rebuild_skipped", "reason": "active_node_count_reached_max_nodes"}
        old_graph = deepcopy(graph)
        snapshot = self.model.snapshot_growth_state()
        self.config.graph = replace(graph, node_bank_size=bank, max_nodes=max(graph.max_nodes, bank),
                                    max_levels=levels, test_level_limits=[levels])
        rebuilt = self._built(self.config.graph)
        rebuilt.load_growth_state(snapshot)
        result = rebuilt.apply_edit(proposal)
        if result is None:
            self.config.graph = old_graph
            return {"type": "model_rebuild_failed", "action": proposal.action}
        self._swap_in(rebuilt, str(result.get("node_id", "")))
        # Intention (BUILD_LOG 654, Andrew: "grow one node each step"): a node
        # grown or promoted by a rebuild counts as this step's one of its kind.
        guard = self.controller.bundle.validation
        if hasattr(guard, "one"):
            guard.one.took(proposal, self.batches)
        return {"type": "model_rebuilt", "action": proposal.action,
                "node_bank_size": bank, "max_levels": levels}

    def _swap_in(self, rebuilt, node_id: str = "") -> None:
        """Intention: the new network takes over, keeping what the optimizer had learned."""
        optimizer = pop.build_optimizer(rebuilt, self.config.train)
        pop.transfer_optimizer_state(self.model, rebuilt, self.optimizer, optimizer)
        if node_id:
            pop.reset_node_state(rebuilt, optimizer, node_id)
        self.model, self.optimizer = rebuilt, optimizer
        self.controller.model = rebuilt
        self._wrap_edits()
        if node_id:
            self._start_grown([{"type": "edit_applied", "action": "add_node", "node_id": node_id}])

    def widen(self, classes: int) -> None:
        """More classes, keeping everything learned.

        Intention: the pair trained on everything meets new things as the
        machine meets new tasks. The pop network's own rebuild copies the
        classifier by columns only, so the rows are carried here: the old
        classes keep their weights exactly, and the new rows start from the
        network's own seed.
        """
        classes = int(classes)
        if classes <= self.classes:
            return
        old = self.model.classifier
        wider = torch.nn.Linear(old.in_features, classes).to(self.device)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(seed_of(f"{self.name}:classes:{classes}"))
            torch.nn.init.kaiming_uniform_(wider.weight, a=5**0.5)
        with torch.no_grad():
            wider.weight[:self.classes].copy_(old.weight)
            wider.bias.zero_()
            wider.bias[:self.classes].copy_(old.bias)
        self.model.classifier = wider
        self.model.num_classes = classes
        self.classes = classes
        # Intention: THE HELD-BACK SET WAS ABOUT THE OLD SHAPE (#128). Those
        # examples are spreads over the classes there were; against a wider
        # network they cannot even be stacked, and carrying them is how the
        # Eye's step died mid-run. They are let go, and the next held-back
        # examples are about the pair as it is now.
        self.held_x.clear()
        self.held_t.clear()
        # Intention: the batches ability was measured on were taught at the
        # old width; they cannot be scored by the wider network, so it starts
        # a fresh probe.
        self.probe = AbilityProbe(seed=seed_of(self.name))
        optimizer = pop.build_optimizer(self.model, self.config.train)
        self.optimizer = optimizer
        self.controller.model = self.model

    # -- reading and keeping -------------------------------------------------

    def logits(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: the network's raw answer for each class, before it is turned into shares."""
        self.model.train(False)
        with torch.inference_mode():
            return self.model(inputs.to(self.device)).float().cpu()

    def read(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: how strongly the network gives each class, for each input."""
        return torch.softmax(self.logits(inputs), dim=1)

    def nodes(self) -> int:
        """Intention: how big it has grown — active nodes over all levels."""
        return int((self.model.active_mask > 0.5).sum().item())

    def kept(self) -> dict:
        """Intention: everything needed to bring this network back exactly as it is."""
        from adaptive_layers.config import config_to_dict
        return {"name": self.name, "kind": self.kind, "classes": self.classes, "width": self.width,
                "config": _restorable_config(config_to_dict(self.config)),
                "growth": self.model.snapshot_growth_state(),
                "optimizer": self.optimizer.state_dict(),
                "batches": self.batches, "epoch": self.epoch,
                "checkpoint_revision": self.checkpoint_revision,
                "held_x": list(self.held_x), "held_t": list(self.held_t),
                "controller": controller_memory(self.controller),
                "birth": dict(self.birth), "whole_set": bool(self.whole_set),
                "growth_held": bool(self.growth_held)}

    def held(self) -> dict:
        """Intention (BUILD_LOG 2969): the tensors kept() would carry, as they are held now and never copied - the
        live weights, the optimizer's state, the held rows in memory and the controller's memory - so the room can
        size a pair it is about to let go without cloning every weight first (the teach child of 2026-12-15 spent
        12 of 92 thread dumps cloning pairs only to measure them)."""
        return {"weights": self.model.state_dict(), "optimizer": self.optimizer.state_dict(),
                "held_x": self.held_x.in_memory(), "held_t": self.held_t.in_memory(),
                "controller": {name: getattr(self.controller, name) for name in CONTROLLER_MEMORY
                               if hasattr(self.controller, name)}}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "PopNet":
        """Intention: the saved size, front, weights and held-back examples, all back."""
        from adaptive_layers.config import config_from_dict
        if _has_fixed_front(kept):
            # Intention (BUILD_LOG 654; Andrew 2026-10-25: no fixed blocks,
            # "begin with basics"): a network saved with the old fixed front
            # comes back as a fresh tiny one (its file is archived before 644
            # loads); nothing of the old front is carried in.
            fresh = cls(kept["name"], int(kept["classes"]), kept["kind"], device=device,
                        width=int(kept.get("width", VECTOR_WIDTH)))
            fresh.events.append({"type": "rebuilt_tiny_from_fixed_front", "old_batches": int(kept.get("batches", 0))})
            return fresh
        # Intention (Andrew, 2026-11-09 23:15: "fix the popup network to[o]"; BUILD_LOG 1498): NOT BUILT FROM
        # NOTHING TO BE WRITTEN OVER. A saved network whose tensors fill every tensor of the last one built for
        # these settings is cast from a copy of it (pairs/mould.py); any other is built as before and becomes the
        # mould. The saved weights go in the same way after either, so what comes back is the same.
        from .mould import MOULD
        cast = MOULD.cast(kept)
        raw = _restorable_config(kept["config"])
        net = cls(kept["name"], int(kept["classes"]), kept["kind"], device=device,
                  config=config_from_dict(_birth_checkable(raw)),
                  width=int(kept.get("width", VECTOR_WIDTH)), model=cast)
        _keep_adapted_ceiling(net.config, raw)
        if cast is None:
            MOULD.keep(kept, net.model)
        net.model.load_growth_state(kept["growth"])
        net.optimizer = pop.build_optimizer(net.model, net.config.train)
        try:
            net.optimizer.load_state_dict(kept["optimizer"])
        except (ValueError, KeyError) as exc:
            # Intention (2026-11-07): said where it can be seen, not only in a bounded event list - the weights are
            # whole, the optimizer's moments start again.
            import logging
            logging.getLogger(__name__).warning("%s: optimizer state not restored (%s: %s); its moments start again",
                                                kept.get("name"), type(exc).__name__, exc)
            net.events.append({"type": "optimizer_state_not_restored", "why": f"{type(exc).__name__}: {exc}"[:200]})
        net.controller.model = net.model
        remember(net.controller, kept.get("controller"))
        net.checkpoint_revision = int(kept.get("checkpoint_revision", 0))
        net.birth = _kept_birth(kept)
        net._revive()
        net.batches, net.epoch = int(kept.get("batches", 0)), int(kept.get("epoch", 1))
        # Intention (BUILD_LOG 1094): a whole-set network comes back as one;
        # its probe starts empty, so its epoch starts counting again here.
        net.whole_set = bool(kept.get("whole_set", False))
        net.growth_held = bool(kept.get("growth_held", False))
        net.epoch_from = net.batches
        # Intention (BUILD_LOG 1600c): the held-back examples are only ever read (stacked to measure ability); a
        # pair's two networks hold the very same ones, and many pairs hold the same pieces. Each is handed on as the
        # one tensor this process holds for it (kept_once.py) - measured: 90 MB pointed at, 45 MB distinct.
        # Intention (BUILD_LOG 2140): rows saved with infinite values (half-precision overflow, fixed at the source
        # in 2139) are not brought back; the file keeps them until the pair is saved again, and the pair's next
        # held rows take their place. How many were let go is said in the pair's events.
        dropped = 0
        for x, t in zip(kept.get("held_x", []), kept.get("held_t", [])):
            if not _finite(x):
                dropped += 1
                continue
            net.held_x.append(kept_once.KEPT.same(x))
            net.held_t.append(kept_once.KEPT.same(t))
        if dropped:
            net.events.append({"type": "non_finite_held_rows_let_go", "count": dropped})
        return net


def _finite(x) -> bool:
    """Intention (BUILD_LOG 2140): True when every value of a held row is a real number."""
    return not torch.is_tensor(x) or bool(torch.isfinite(x).all())


def _harm_of(decision) -> float | None:
    """Intention: the probe-loss change the guard measured for one edit (task_guard "harm"), or None when it was not tried on the task."""
    return _metric_of(decision, "harm")


def _metric_of(decision, name: str) -> float | None:
    """Intention: one number the guard filed on its decision (rounded to 6 places), or None when it filed none."""
    metrics = getattr(decision, "metrics", None) or {}
    value = metrics.get(name) if isinstance(metrics, dict) else None
    return None if value is None else round(float(value), 6)


def _kept_birth(kept: dict) -> dict:
    """Intention: the saved birth receipt, or an honest unknown for one saved before receipts.

    A network kept before 2026-10-25 has no receipt; its birth count is NOT
    guessed from its config or its current mask — it is recorded unknown.
    """
    birth = kept.get("birth")
    if isinstance(birth, dict) and "active_nodes" in birth:
        count = birth.get("active_nodes")
        return {"active_nodes": None if count is None else int(count),
                "read": str(birth.get("read", "at_birth"))}
    return {"active_nodes": None, "read": "saved_before_birth_receipts"}


def _has_fixed_front(kept: dict) -> bool:
    """Intention: whether a saved vector network carries the old fixed front (VectorFront's layers)."""
    state = ((kept or {}).get("growth") or {}).get("state_dict") or {}
    return str((kept or {}).get("kind")) == VECTOR and any(str(k).startswith("features.body.") for k in state)


def _restorable_config(raw: dict) -> dict:
    """Intention: a saved config whose birth counts fit its adapted growth ceiling.

    During life, factor_adaptation can lower `adaptive.grow_threshold` (down to
    0.300) below the birth ratio `initial_active_nodes / node_bank_size` (77 /
    191 = 0.403 in pop_config.toml), or `_rebuild` can grow `node_bank_size`
    past `max_nodes`. On restore, `load_growth_state(kept["growth"])` replaces
    the initial active mask immediately, so clamping `initial_active_nodes`
    below `grow_threshold * node_bank_size` lets `config_from_dict` validate
    the saved config while keeping the adapted `grow_threshold` and real active
    nodes intact.
    """
    out = deepcopy(raw)
    graph = out.setdefault("graph", {})
    adaptive = out.setdefault("adaptive", {})
    penalty = out.setdefault("growth_penalty", {})
    bank = max(1, int(graph.get("node_bank_size", 1)))
    max_nodes = max(int(graph.get("max_nodes", bank)), bank)
    graph["max_nodes"] = max_nodes
    if "hard_node_budget" in penalty or "soft_node_budget" in penalty:
        soft = int(penalty.get("soft_node_budget", max_nodes))
        penalty["hard_node_budget"] = max(int(penalty.get("hard_node_budget", max_nodes)), soft)
    if adaptive.get("enabled", True):
        grow = float(adaptive.get("grow_threshold", 1.0))
        ceiling = max(1, int(math.ceil(grow * bank)) - 1)
        initial = int(graph.get("initial_active_nodes", 1))
        graph["initial_active_nodes"] = max(1, min(initial, ceiling, bank))
    return out


# Intention (BUILD_LOG 2165): a network born at ONE node (Andrew: "It should never start off with more than a
# single node") can have a bank of 2, and factor_adaptation can lower grow_threshold below 1/2 (it did: 0.451).
# Then even one node is "above the ceiling" and the birth check in config_from_dict refused the whole pair, so
# train_pairs died on 2026-11-22 06:05. The birth check is for a NEW network; a restored one gets its real
# active nodes from its growth state right after. So the check is shown a ceiling just above the birth
# density, and the adapted ceiling the network had is put back at once, unchanged.
def _birth_checkable(raw: dict) -> dict:
    """Intention: the saved config, with a ceiling the birth check accepts when one node is already over it."""
    adaptive = raw.get("adaptive", {})
    if not adaptive.get("enabled", True):
        return raw
    graph = raw.get("graph", {})
    density = int(graph.get("initial_active_nodes", 1)) / max(1, int(graph.get("node_bank_size", 1)))
    if density < float(adaptive.get("grow_threshold", 1.0)):
        return raw
    out = deepcopy(raw)
    out["adaptive"]["grow_threshold"] = density + 1e-6
    return out


def _keep_adapted_ceiling(config, raw: dict) -> None:
    """Intention: the restored network keeps the grow_threshold it had learned, exactly as saved."""
    saved = raw.get("adaptive", {}).get("grow_threshold")
    if saved is not None:
        config.adaptive.grow_threshold = float(saved)


# Intention (2026-10-09, fix 4.9, check C5): what the growth controller has
# learned, kept with the network — its averaged pressures (what it grows and
# prunes by), when it last edited each group, its nursery and its epoch. Lost
# on a restore, the next edits read one batch's raw pressure as "sustained":
# the case that once pruned 77 nodes to 9.
CONTROLLER_MEMORY = ("_pressure_ema", "_suppression_pressure", "_factor_baselines", "_factor_residuals",
                     "_last_edit_epoch", "_nursery", "_current_epoch", "_counter_epoch", "_batch_counter")


def controller_memory(controller) -> dict:
    """The controller's learned memory, as plain values; {} for a controller without it."""
    from copy import deepcopy
    from dataclasses import asdict, is_dataclass
    memory = {name: deepcopy(getattr(controller, name)) for name in CONTROLLER_MEMORY if hasattr(controller, name)}
    state = getattr(controller, "state", None)
    if is_dataclass(state):
        memory["state"] = asdict(state)
    return memory


def remember(controller, memory: dict | None) -> None:
    """Intention: a saved memory put back into a freshly built controller; a save from before this has none."""
    for name, value in (memory or {}).items():
        if name == "state":
            for field, held in value.items():
                if hasattr(controller.state, field):
                    setattr(controller.state, field, held)
        elif name in CONTROLLER_MEMORY and hasattr(controller, name):
            setattr(controller, name, value)
