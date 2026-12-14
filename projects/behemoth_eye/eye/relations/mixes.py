# WARP3/projects/behemoth_eye/eye/relations/mixes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/mixes.py
#  Used by   : eye/relations/book.py (RelationBook.mix), eye/tests/
#              test_relations.py.
#  Uses      : eye/relations/gram.py (the sums), eye/relations/pair_table.py (PairTable, block_of - the
#              covariance and correlation held only for the pairs that have sums, BUILD_LOG 2931),
#              eye/relations/sparse_sums.py (pack, unpack); torch.
#  Description:
#    COMBINED AND WEIGHTED RELATIONS. A name's strength can be explained as
#    a weighted mix of other names' strengths, with weights above and below
#    0 — cold = -1 × hot; lukewarm = ½ hot + ½ cold; "nearly X" = X less a
#    little of Y. The mix is found from the sums alone: every name's signed
#    strength correlated with every other's, then names are added one at a
#    time, each the one that explains most of what is still unexplained.
#    PROVEN, NOT CAPPED: a name joins the mix only while the mix explains
#    more of the held-back looks than it did without it. When a new name
#    stops helping on looks it never learned from, the mix is done — there
#    is no set number of parts.
#    The opposite of a mix is every part at the opposite weight
#    (`opposite_of`).
#    COMBINATIONS OF MODELS: the target can itself be a combination of
#    names with weights ({hot: 1, warm: 0.5}, or a whole group), read as one
#    weighted signal (`combined_corr`); and any two combinations can be
#    compared (`between`) — synonym above 0, opposite below — all from the
#    same sums. Every two single names at once: `between_each` (one read of
#    the sums, for callers that ask about many pairs).
#    EVERY NAME'S MIX AT ONCE: `mix_each` reads both sets of sums once
#    (`Readings`) and finds every name's mix from that one read, on the
#    common names only (2026-11-09, Claude: the window's hierarchy summary
#    asked `mix` once per name, and each ask read the whole covariance three
#    times and copied the whole correlation table on every step; with the
#    Eye's names grown, one teach_eye_what_was_made save sat in it for
#    over two hours, 5.6 times its usual, with every other step held).
#  User intention (Andrew, 2026-09-25): "we need to be able to do combined
#    opposites and weighted opposites as well along with synonyms and other
#    differentiations in all sorts of combinations." (2026-09-25) "it should
#    be able to do this with combinations of models as well".
# ============================================================================
"""A name as a weighted mix of others, with plus and minus weights, proven on held-back looks."""
from __future__ import annotations

import torch

from .pair_table import PairTable, block_of
from .sparse_sums import pack, unpack


def signed_cov(gram) -> tuple:
    """Intention: every two names' whole strengths (is less is not) — their covariance over the looks they shared, and where they shared any."""
    p, s = gram.pairwise, gram.single
    count = s["n"].clamp(min=1e-12)
    m = (s["si"] - s["sn"]) / count
    v = ((s["qi"] + s["qn"]) / count - m * m).clamp(min=0.0)
    if hasattr(p, "entries"):
        return _pair_cov(p, m, v, len(gram.names))
    ss = p["ii"] + p["nn"] - p["in"] - p["in"].T
    c = p["c"]
    cov = torch.where(c > 0, ss / c.clamp(min=1e-12) - m.unsqueeze(1) * m.unsqueeze(0), torch.zeros_like(ss))
    cov = cov.double()
    cov.diagonal().copy_(v.double())
    return cov, c > 0


def _pair_cov(p, m: torch.Tensor, v: torch.Tensor, size: int) -> tuple:
    """Intention (BUILD_LOG 2931): `signed_cov` for sums kept as pairs - the same steps on the same numbers, one
    pair at a time, held as a PairTable. Two names with no looks shared have no covariance in the full table (0),
    and no entry here; every name's own spread is the table's own diagonal. Before, each ask made the covariance
    as wide as every name squared - twice (learned from, held back) for the mixes of one save."""
    keys, vals = p.entries()
    rows, cols = unpack(keys)
    order = {k: at for at, k in enumerate(p.keys)}
    turned = torch.zeros(keys.numel(), dtype=vals.dtype, device=vals.device)
    if keys.numel():
        back = pack(cols, rows)
        place = torch.searchsorted(keys, back).clamp(max=keys.numel() - 1)
        hit = keys[place] == back
        turned[hit] = vals[order["in"], place[hit]]
    c = vals[order["c"]]
    ss = vals[order["ii"]] + vals[order["nn"]] - vals[order["in"]] - turned
    cov = torch.where(c > 0, ss / c.clamp(min=1e-12) - m[rows] * m[cols], torch.zeros_like(ss))
    return PairTable(keys, cov.double(), size, v.double()), PairTable(keys, c > 0, size)


def _pair_corr(cov: PairTable) -> PairTable:
    """Intention (BUILD_LOG 2931): the correlation of every two names that have a covariance, from a PairTable of
    covariances - the same steps as the full table took; every name goes with itself at 1."""
    d = cov.diagonal().clamp(min=0.0).sqrt()
    rows, cols = unpack(cov.keys)
    spread = d[rows] * d[cols]
    r = torch.where(spread > 1e-12, cov.vals / spread.clamp(min=1e-12), torch.zeros_like(cov.vals)).clamp(-1.0, 1.0)
    return cov.with_vals(r, torch.ones(cov.size, dtype=r.dtype, device=r.device))


def signed_corr(gram) -> torch.Tensor:
    """Intention: the correlation of every two names' whole strengths over the looks they shared."""
    cov, _ = signed_cov(gram)
    if isinstance(cov, PairTable):
        # Intention (BUILD_LOG 2931): the full table is still what is given - it is asked for a small set of names.
        return _pair_corr(cov).dense().float()
    d = cov.diagonal().clamp(min=0.0).sqrt()
    spread = torch.outer(d, d)
    r = torch.where(spread > 1e-12, cov / spread.clamp(min=1e-12), torch.zeros_like(cov)).clamp(-1.0, 1.0)
    r.fill_diagonal_(1.0)
    return r.float()


def as_combination(target) -> dict:
    """Intention: a name, or a combination of names with weights ({name: weight}), as one combination."""
    if isinstance(target, dict):
        return {str(k): float(v) for k, v in target.items() if float(v) != 0.0}
    return {str(target): 1.0}


def combined_corr(gram, target, cov: torch.Tensor = None) -> torch.Tensor:
    """How every name goes with a combination of names — the combination read as one weighted signal.

    Intention: COMBINATIONS OF MODELS. A combination (hot + ½ warm, or a
    whole group) is the weighted sum of its members' strengths; its
    correlation with every name comes from the same sums, so any
    combination can be compared with anything without seeing a look again.
    A name the gram never saw counts as nothing. Zeros when the combination
    never moved. `cov`: the gram's signed covariance when the caller has
    already read it (Readings), so it is not read again.
    """
    if cov is None:
        cov, _ = signed_cov(gram)
    combo = as_combination(target)
    # Intention: READ ONLY THE COMBINATION'S COLUMNS. The weights are zero
    # outside the combination, so the covariance with it is those few
    # columns weighted, and its spread is those few rows of that; the same
    # numbers as a whole-table multiply, without reading the whole table
    # twice per ask (which grew with the square of the names - BUILD_LOG 2808).
    taken = {}
    for name, weight in combo.items():
        if name in gram.index:
            taken[gram.index[name]] = weight
    if not taken:
        return torch.zeros(len(gram.names), dtype=torch.float64, device=cov.device)
    at = torch.tensor(list(taken), dtype=torch.long, device=cov.device)
    weights = torch.tensor(list(taken.values()), dtype=torch.float64, device=cov.device)
    with_it = cov.index_select(1, at) @ weights
    var = float(weights @ with_it[at])
    d = cov.diagonal().clamp(min=0.0).sqrt()
    if var <= 1e-12:
        return torch.zeros(len(gram.names), dtype=torch.float64, device=cov.device)
    out = with_it / (var ** 0.5 * d.clamp(min=1e-12))
    return torch.where(d > 1e-12, out, torch.zeros_like(out)).clamp(-1.0, 1.0)


def between(gram, a, b) -> float:
    """Intention: how one combination goes with another, -1 (opposite) .. 1 (the same), from the sums alone."""
    cov, _ = signed_cov(gram)
    # Intention (BUILD_LOG 2931): ONLY THE TWO COMBINATIONS' OWN ROWS AND COLUMNS ARE READ. The weights are nothing
    # outside the two combinations, so the three sums below are the same sums as over every name; a name the gram
    # never saw counts as nothing, and a side with no name it saw has no spread (0.0, as before).
    sides = []
    for target in (a, b):
        taken = {}
        for name, weight in as_combination(target).items():
            if name in gram.index:
                taken[gram.index[name]] = weight
        if not taken:
            return 0.0
        sides.append((torch.tensor(list(taken), dtype=torch.long, device=cov.device),
                      torch.tensor(list(taken.values()), dtype=torch.float64, device=cov.device)))
    (ia, wa), (ib, wb) = sides
    va = float(wa @ block_of(cov, ia, ia).double() @ wa)
    vb = float(wb @ block_of(cov, ib, ib).double() @ wb)
    if va <= 1e-12 or vb <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, float(wa @ block_of(cov, ia, ib).double() @ wb) / (va * vb) ** 0.5))


def between_each(gram) -> torch.Tensor:
    """How every name goes with every other name, -1 .. 1 (n × n): `between` for every two single names, from one read of the sums.

    Intention (2026-11-06, Claude): READ THE SUMS ONCE. `between` reads the
    whole covariance again for every two names it is asked about; the gap
    finder asked it about every two pairs, so one train_eye turn spent about
    8 minutes rebuilding the same matrix (state/diagnostics/late_train_eye_
    1793942998.txt, four snapshots in signed_cov). This gives the same
    numbers as `between(gram, {a: 1}, {b: 1})` for every a and b at once:
    the shared spread over the root of both spreads, 0 when either never
    moved.
    """
    cov, _ = signed_cov(gram)
    var = cov.diagonal()
    moved = var > 1e-12
    if isinstance(cov, PairTable):
        # Intention (BUILD_LOG 2931): worked out for the pairs that have a covariance (and each name with itself),
        # then given as the full table the callers read - it is asked for the names that fired (the models' own).
        rows, cols = unpack(cov.keys)
        wide = var.clamp(min=0.0)
        spread = (wide[rows] * wide[cols]).sqrt()
        r = torch.where(moved[rows] & moved[cols], cov.vals / spread.clamp(min=1e-300), torch.zeros_like(cov.vals))
        own = torch.where(moved, var / (wide * wide).sqrt().clamp(min=1e-300), torch.zeros_like(var))
        return cov.with_vals(r.clamp(-1.0, 1.0), own.clamp(-1.0, 1.0)).dense()
    spread = torch.outer(var.clamp(min=0.0), var.clamp(min=0.0)).sqrt()
    out = torch.where(moved.unsqueeze(1) & moved.unsqueeze(0), cov / spread.clamp(min=1e-300), torch.zeros_like(cov))
    return out.clamp(-1.0, 1.0)


def _weights(r, parts: list, t: torch.Tensor, noise: float) -> torch.Tensor:
    """The mix weights that best explain the target from these parts (least squares on correlations).

    Intention: ONLY WHAT THE LOOKS CAN TELL APART. A correlation read from n
    looks is only known to about 1/√n; any direction of the parts that is
    weaker than that is noise, and solving along it gives weights without
    end (measured on the real Eye, 2026-09-26). So the solve drops every
    direction below `noise` — the looks' own error, not a set number.
    """
    a = _square(r, parts).double()
    b = t[parts].double()
    values, vectors = torch.linalg.eigh(a)
    keep = values > noise * float(values.abs().max().clamp(min=1e-300))
    inverse = (vectors[:, keep] / values[keep]) @ vectors[:, keep].T
    return inverse @ b


def _explained(r, parts: list, t: torch.Tensor, w: torch.Tensor) -> float:
    """Intention: the share of the target's spread the mix explains on these correlations."""
    a = _square(r, parts).double()
    b = t[parts].double()
    return float(2.0 * (w @ b) - w @ a @ w)


class Readings:
    """One read of a gram's sums: its signed covariance and correlation, for many asks.

    Intention: READ THE SUMS ONCE. Every mix needs the same covariance and
    correlation of the same sums; reading them again per name made the
    window's summary cost grow with the cube of the names.
    """

    def __init__(self, gram) -> None:
        """Intention: the gram, its signed covariance and its correlation, read now."""
        self.gram = gram
        self.cov, _ = signed_cov(gram)
        if isinstance(self.cov, PairTable):
            # Intention (BUILD_LOG 2931): sums kept as pairs are read as pairs - the same numbers (read as float,
            # then double), never a table as wide as every name squared.
            corr = _pair_corr(self.cov)
            self.corr = corr.with_vals(corr.vals.float().double(), corr.diag)
            return
        d = self.cov.diagonal().clamp(min=0.0).sqrt()
        spread = torch.outer(d, d)
        r = torch.where(spread > 1e-12, self.cov / spread.clamp(min=1e-12),
                        torch.zeros_like(self.cov)).clamp(-1.0, 1.0)
        r.fill_diagonal_(1.0)
        # Intention: the same numbers `signed_corr(gram).double()` gives (read as float, then double).
        self.corr = r.float().double()

    def combined(self, combo) -> torch.Tensor:
        """Intention: every name against a combination, from this one read."""
        return combined_corr(self.gram, combo, cov=self.cov)


def mix(train, held, target, read: tuple = None) -> dict:
    """The target — a name, or a combination {name: weight} — as a proven weighted mix of other names: {"parts", "explained", "held"}; {} when nothing proves.

    Intention: a part joins while the held-back looks say the mix is better
    with it; the first name that does not help ends it. The target's own
    members are never parts of it. `read`: (Readings of train, Readings of
    held) when the caller asks about many targets, so the sums are read once.
    """
    combo = as_combination(target)
    if not any(n in train.index for n in combo) or not any(n in held.index for n in combo):
        return {}
    rtrain, rheld = read if read is not None else (Readings(train), Readings(held))
    # Intention: how well a correlation is known here — one over the root of
    # the fewest looks any of the target's members had (held-back ones: fewer).
    looks = [float(held.single["n"][held.index[n]]) for n in combo if n in held.index]
    noise = 1.0 / max(min(looks), 1.0) ** 0.5 if looks else 1.0
    tt, th = rtrain.combined(combo), rheld.combined(combo)
    common = [n for n in train.names if n not in combo and n in held.index]
    ti = torch.tensor([train.index[n] for n in common], dtype=torch.long)
    hi = torch.tensor([held.index[n] for n in common], dtype=torch.long)
    # Intention: every step reads only the rows and columns it needs from
    # the read tables (`_Block`) — never a copy of the whole table per name.
    rt, rh = _Block(rtrain.corr, ti), _Block(rheld.corr, hi)
    tt, th = tt[ti], th[hi]
    found = _grow(rt, rh, tt, th, noise)
    if found is None:
        return {}
    chosen, weights, best_held = found
    return {"target": combo if isinstance(target, dict) else str(target),
            "parts": {common[k]: float(w) for k, w in zip(chosen, weights)},
            "explained": _explained(rt, chosen, tt, weights),
            "held": best_held}


class _Block:
    """The common names' block of a read correlation table, cut only where a step looks.

    Intention: `block[parts][:, parts]` and `block.columns(parts)` give the
    same numbers as cutting the common block out first, without copying
    the whole table for every name asked about.
    """

    def __init__(self, table: torch.Tensor, at: torch.Tensor) -> None:
        """Intention: the whole read table and where the common names sit in it."""
        self.table, self.at = table, at

    def columns(self, parts: list) -> torch.Tensor:
        """Intention: every common name's correlation with these parts (common × parts)."""
        return self.table.index_select(1, self.at[parts]).index_select(0, self.at)

    def square(self, parts: list) -> torch.Tensor:
        """Intention: the parts' own small block (parts × parts), the same numbers as `block[parts][:, parts]`."""
        at = self.at[parts]
        return self.table.index_select(0, at).index_select(1, at)


def _square(r, parts: list) -> torch.Tensor:
    """Intention: the parts' own block of a table — a whole tensor, or a common names' block (`_Block`)."""
    return r.square(parts) if isinstance(r, _Block) else r[parts][:, parts]


def _grow(rt, rh, tt: torch.Tensor, th: torch.Tensor, noise: float):
    """The parts, their weights and the held-back share, adding one name at a time while the held-back looks say it helps; None when none does.

    Intention: PROVEN, NOT CAPPED — the same steps as always, on the common
    names' own block of the tables.
    """
    chosen: list = []
    best_held = 0.0
    weights = None
    while len(chosen) < len(tt):
        residual = tt.clone()
        if chosen:
            # Reuse the weights accepted for this set on the previous iteration.
            residual -= rt.columns(chosen) @ weights
        for k in chosen:
            residual[k] = 0.0
        pick = int(residual.abs().argmax())
        if float(residual[pick].abs()) <= 0.0:
            break
        trying = chosen + [pick]
        w = _weights(rt, trying, tt, noise)
        now_held = _explained(rh, trying, th, w)
        # Intention: a mix can explain at most all of the target; one that
        # claims more has gone past what the looks can tell, and ends here.
        # Intention (2026-11-09): written so a not-a-number share never
        # "helps" — before, NaN passed both checks and the mix took in every
        # name, one eigen-solve larger each time.
        if not now_held > best_held or now_held > 1.0:
            break
        chosen, best_held, weights = trying, now_held, w
    if not chosen:
        return None
    return chosen, weights, best_held


def mix_each(train, held, names=None) -> dict:
    """Every name's proven mix, {name: mix(...)} for the names that have one, from one read of the sums.

    Intention: the same answer as asking `mix` once per name, without
    reading both sets of sums again for every name.
    """
    read = (Readings(train), Readings(held))
    out = {}
    for name in (train.names if names is None else names):
        found = mix(train, held, name, read=read)
        if found:
            out[name] = found
    return out


def opposite_of(found: dict) -> dict:
    """Intention: the opposite of a mix — every part at the opposite weight."""
    if not found:
        return {}
    return {**found, "parts": {n: -w for n, w in found["parts"].items()}}
