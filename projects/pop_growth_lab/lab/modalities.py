# WARP3/projects/pop_growth_lab/lab/modalities.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/modalities.py
#  Used by   : lab/dials.py (at), lab/path_run.py (task_named), lab/ladder_run.py (the ladder as concepts),
#              lab/stuck.py and lab/shapes.py (a task's own network), tests.
#  Uses      : lab/tasks.py (the rungs), lab/eye_path.py (the Eye's road and its concept pair); torch, numpy.
#  Description:
#    EVERY RUNG AS A CONCEPT, SEEN IN EVERY MODALITY BY ONE NETWORK. A rung's rule on two numbers is the concept.
#    Each row's two numbers are made into a real piece - of text, a picture, a sound or a 3-D volume, turn and
#    turn about within the same batch - and that piece goes down the Eye's own road (its head, its looks, its
#    adapter) into the shared space. ONE network, the Eye's concept pair, is taught "is" / "is not" from all of
#    them together; there is no network for a modality.
#      text    - "<word for the first> <word for the second>" as UTF-8 bytes (the text head's form);
#      picture - 3 x side x side, a soft spot whose place is the two numbers (the picture head's form);
#      sound   - a wave's samples; pitch and loudness are the two numbers, its start drawn for each row;
#      volume  - one channel, three axes, a soft ball; across and up are the two numbers, its depth drawn.
#    The pieces of a task are made once and kept for the run (the Eye's road is far slower than drawing numbers):
#    a pool to teach from and a pool never shown, each batch a draw from its pool by the seed.
#    DIFFERENT AMOUNTS AND COMBINATIONS (Andrew 2026-11-27 20:27): a concept is not met evenly in every modality.
#    `mix` says how much of the taught pieces come by each modality (a share each; a modality left out or at
#    nought is never taught). The pieces follow the shares smoothly, turn by turn, not in blocks. The pieces
#    never shown are always spread evenly over ALL the modalities, so what the concept gets right can be read
#    for each one apart - also for a modality it was never taught in (right_by_modality).
#    (2026-11-27 16:45 this file gave each modality a network of its own, pictures through the picture front.
#    Andrew, 17:02: not so - one network a concept. That form is in
#    archive/2026-11-27_pop_growth_lab_before_one_network_a_concept/.)
#  User intention (Andrew, 2026-11-27 16:45): "we need at least text images and audio and 3d"; 17:02: "The test
#    and the eye should be using the same networks. They should not be separated by modality only concept."
# ============================================================================
"""The ladder's rungs as concepts one network learns from text, pictures, sound and 3-D together."""
from __future__ import annotations

import math

import numpy as np
import torch

from .tasks import HARDER, LADDER

# Intention: the made-up pieces' sizes - a measure's own detail, as the plain rungs' eight numbers are; nothing
# in a network is set by them.
WORDS_EACH = ("far-low", "low", "just-low", "just-high", "high", "far-high")  # fault: ok the words a number can be said with
PICTURE_SIDE = 32    # fault: ok how many points across a made-up picture is
SAMPLES = 256        # fault: ok how many samples a made-up sound has
VOLUME_SIDE = 8      # fault: ok how many points along each axis a made-up volume has
POOL = 1024          # fault: ok how many made pieces a task teaches from; a quarter as many again are never shown


def _unit(value: float) -> float:
    """Intention: a normal number brought into -1..1, keeping its order."""
    return math.tanh(float(value))


def as_text(a: float, b: float, draw) -> np.ndarray:
    """Intention: "<word for the first> <word for the second>" as bytes, one channel; the word is by where the
    number lies among the normal numbers' sixths."""
    cuts = (-0.9674, -0.4307, 0.0, 0.4307, 0.9674)     # fault: ok the normal curve's sixths - where each word starts
    word = lambda value: WORDS_EACH[sum(value > cut for cut in cuts)]
    return np.frombuffer(f"{word(a)} {word(b)}".encode("utf-8"), dtype=np.uint8).reshape(1, -1).copy()


def as_picture(a: float, b: float, draw) -> np.ndarray:
    """Intention: a picture with one soft spot; across is the first number, up is the second."""
    axis = np.linspace(-1.0, 1.0, PICTURE_SIDE)
    across, up, wide = _unit(a) * 0.75, _unit(b) * 0.75, 2.0 / 8       # fault: ok the spot stays whole inside; its size against the picture's
    spot = np.exp(-((axis[None, :] - across) ** 2 + (axis[:, None] - up) ** 2) / (2 * wide ** 2))
    return np.repeat((spot * 255).astype(np.uint8)[None], 3, axis=0)


def as_sound(a: float, b: float, draw) -> np.ndarray:
    """Intention: a wave's samples, one channel; the first number is its pitch (two octaves either way of the
    middle), the second its loudness; its start is drawn, as a sound cut from anywhere would have."""
    time = np.arange(SAMPLES) / SAMPLES
    cycles, loud = 8.0 * 2.0 ** (2.0 * _unit(a)), 0.5 + 0.45 * _unit(b)   # fault: ok 2 to 32 waves in the window; never silent, never past full
    return (loud * np.sin(2 * math.pi * cycles * time + float(draw.random()) * 2 * math.pi)).astype(np.float32)[None]


def as_volume(a: float, b: float, draw) -> np.ndarray:
    """Intention: a volume with one soft ball, one channel; across and up are the two numbers, its depth is drawn."""
    axis = np.linspace(-1.0, 1.0, VOLUME_SIDE)
    across, up, deep, wide = _unit(a) * 0.75, _unit(b) * 0.75, float(draw.random()) * 1.5 - 0.75, 2.0 / 4   # fault: ok the ball stays whole inside
    far = (axis[:, None, None] - across) ** 2 + (axis[None, :, None] - up) ** 2 + (axis[None, None, :] - deep) ** 2
    return np.exp(-far / (2 * wide ** 2)).astype(np.float32)[None]


# Intention: each modality by the name of the Eye's head that takes it, and how the two numbers are shown in it.
MODALITIES = {"text": as_text, "picture": as_picture, "sound samples": as_sound, "volume": as_volume}

_ROAD = []


def road():
    """Intention: the Eye's road, made once for the run (its heads and adapters are the same for every concept)."""
    if not _ROAD:
        from .eye_path import EyePath
        _ROAD.append(EyePath())
    return _ROAD[0]


class ConceptRung:
    """Intention: a rung as a concept - "is" where the rung's rule gives its last class, "is not" elsewhere - whose
    rows are pieces of every modality brought down the Eye's road; taught to ONE network, the Eye's concept pair."""

    def __init__(self, rung, pool: int = POOL, mix: dict | None = None) -> None:
        """Intention: named "<rung>/concept" (a dial keeps its turn last); the pieces are made when first asked for.
        `mix` is how much of the taught pieces come by each modality (None: evenly by all); it is said in the name."""
        base, at, turn = rung.name.partition("@")
        self.mix = None if mix is None else {name: float(mix.get(name, 0.0)) for name in MODALITIES}
        if self.mix is not None and sum(self.mix.values()) <= 0:
            raise ValueError("a mix needs at least one modality with a share above nought")
        said = "" if self.mix is None else "[" + ",".join(f"{name}:{share:g}" for name, share in self.mix.items() if share > 0) + "]"
        self.rung, self.pool, self.name, self.classes = rung, int(pool), f"{base}/concept{said}{at}{turn}", 2
        from behemoth_eye.eye.concepts import CONCEPT_INPUT
        self.width, self._made = int(CONCEPT_INPUT), {}

    def network(self, name: str, device: str = ""):
        """Intention: this task's network - the Eye's concept pair, not a network made for a modality."""
        from .eye_path import concept_network
        return concept_network(name, device)

    def pieces(self, seed: int, shown: bool) -> tuple:
        """Intention: (rows, spread, which modality each row came by) for this seed - the taught pool or the pool
        never shown; made once. The rows' modalities go turn and turn about, so every batch holds them all."""
        key = (int(seed), bool(shown))
        if key not in self._made:
            count = self.pool if shown else max(len(MODALITIES), self.pool // 4)
            numbers, plain = self.rung.batch(count, (int(seed) + 1) * (1 if shown else -1))
            draw, rows = np.random.default_rng(abs(int(seed)) * 2 + int(shown)), []
            # taught pieces follow the mix; the pieces never shown are spread evenly over every modality
            came_by = in_turn(count, self.mix if shown and self.mix is not None else {name: 1.0 for name in MODALITIES})
            for at, modality in enumerate(came_by):
                rows.append(road().place(modality, MODALITIES[modality](float(numbers[at, 0]), float(numbers[at, 1]), draw)))
            said = plain.argmax(1) == self.rung.classes - 1
            spread = torch.stack([said.float(), (~said).float()], dim=1)          # [is, is not], as the Eye's pair answers
            self._made[key] = (torch.stack(rows), spread, came_by)
        return self._made[key]

    def batch(self, rows: int, seed: int) -> tuple:
        """Intention: a batch drawn from the seed's pool - the pool never shown for a seed below nought (all of
        it, the measure), else `rows` of the taught pool picked by the seed. The run's own seed is the big part
        of the lab's batch seed (lab/stuck.py batch_seed)."""
        run_seed = abs(int(seed)) // 1_000_003                                   # fault: ok lab/stuck.py batch_seed's own stride
        inputs, spread, _names = self.pieces(run_seed, seed >= 0)
        if seed < 0:
            return inputs, spread
        pick = torch.randint(0, inputs.shape[0], (int(rows),), generator=torch.Generator().manual_seed(int(seed)))
        return inputs[pick], spread[pick]


def in_turn(count: int, shares: dict) -> list:
    """Intention: `count` pieces' modalities following the shares smoothly - each next piece comes by the modality
    furthest behind its share so far - so any stretch of the pieces holds the mix, not blocks of one modality."""
    whole = sum(share for share in shares.values() if share > 0)
    given, out = {name: 0 for name, share in shares.items() if share > 0}, []
    for at in range(int(count)):
        name = max(given, key=lambda n: shares[n] / whole * (at + 1) - given[n])
        given[name] += 1
        out.append(name)
    return out


def right_by_modality(net, task, seed: int) -> dict:
    """Intention: on the pieces never shown, the share right for each modality apart ({modality: share}) - so a
    concept taught in some modalities can be seen in the ones it was taught little in, or not at all."""
    inputs, spread, came_by = task.pieces(int(seed), False)
    was = net.model.training
    net.model.train(False)
    try:
        with torch.no_grad():
            right = (net.logits(inputs.to(net.device)).float().cpu().argmax(1) == spread.argmax(1))
    finally:
        net.model.train(was)
    return {name: float(right[[at for at, by in enumerate(came_by) if by == name]].float().mean())
            for name in MODALITIES if name in came_by}


def as_concept(rung):
    """Intention: the rung as a concept every modality shows."""
    return ConceptRung(rung)


def ladder_as_concepts(harder: bool = False) -> tuple:
    """Intention: the whole ladder as concepts."""
    return tuple(as_concept(rung) for rung in (*LADDER, *(HARDER if harder else ())))
