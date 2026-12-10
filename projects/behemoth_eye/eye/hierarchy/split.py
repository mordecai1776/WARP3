# WARP3/projects/behemoth_eye/eye/hierarchy/split.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/split.py
#  Used by   : eye/hierarchy/tree.py (every split in the tree), eye/tests/
#              test_hierarchy.py.
#  Uses      : torch (lobpcg for a big group's top direction, BUILD_LOG 2851;
#              eigh otherwise); numpy (second solver, when torch's eigh fails);
#              (stdlib) json, time, pathlib. Writes state/diagnostics/
#              eigen_failures/ (the matrix a solver failed on) and
#              state/diagnostics/eigen_failures.jsonl (one line per failure).
#  Description:
#    ONE SPLIT: a group of names cut in two, the way its own relations say.
#    The relations are signed — above 0 the two go together (synonyms),
#    below 0 they go apart (opposites). The cut is the one that puts the most
#    "together" inside each side and the most "apart" across them, more than
#    chance would (signed modularity: the relations less what their totals
#    alone would give). It is read off the strongest direction of that
#    matrix: every name on one side of 0 in it goes one way, the rest the
#    other. So a group of opposites splits along its opposite, and a group of
#    unrelated kinds splits by kind.
#    NO SET DEPTH: the gain is measured (0 or less — there is no cut better
#    than chance, and the group stays whole). The tree stops splitting where
#    the data does.
#  User intention (Andrew, 2026-09-25): "We need to wire it all into
#    something that will separate things out by itself with just activation
#    can invert some models like the models do with their pairs." "Then we
#    need to need a way for it to split out into the shape of the logic
#    breakdown itself."
# ============================================================================
"""A group cut in two by its own signed relations, with the gain over chance."""
from __future__ import annotations

import json
import time
from pathlib import Path

import torch

FAILURES = {"dir": Path(__file__).resolve().parents[4] / "state" / "diagnostics"}


def keep_failed_matrix(b: torch.Tensor, solver: str, error: BaseException) -> str:
    """Keep the matrix a solver failed on, and say where it is kept; '' if it could not be kept.

    Intention (Claude-606 claim, 2026-11-18): the 16:22 UTC eigh failure left
    only its message, not the matrix, so no builder could see what made it
    ill-conditioned. Now the matrix itself is kept (compressed), with its
    shape, how many entries are finite, which solver failed and its words,
    and one line in eigen_failures.jsonl points at the file. Keeping it must
    never end the step: a failed save gives ''.
    """
    import numpy
    folder = FAILURES["dir"] / "eigen_failures"
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + f"-{time.time_ns() % 1000000:06d}"
    target = folder / f"matrix_{stamp}_{solver}.npz"
    m = b.detach().cpu().double().numpy()
    note = {"at": time.time(), "solver": solver, "error": f"{type(error).__name__}: {error}",
            "shape": list(m.shape), "finite": int(numpy.isfinite(m).sum()), "size": int(m.size),
            "largest_abs": float(numpy.nanmax(numpy.abs(m))) if m.size and numpy.isfinite(m).any() else None,
            "matrix": str(target)}
    try:
        folder.mkdir(parents=True, exist_ok=True)
        numpy.savez_compressed(target, matrix=m)
        with open(FAILURES["dir"] / "eigen_failures.jsonl", "a", encoding="utf-8") as out:
            out.write(json.dumps(note) + "\n")
    except OSError:  # fault: ok - the step goes on; '' says nothing was kept
        return ""
    return str(target)


def modularity(weights: torch.Tensor) -> tuple:
    """The relations less what chance gives them, and the total they are measured against.

    Intention: signed — the "together" part and the "apart" part are each
    compared with what their own totals alone would give (Gómez, Jensen and
    Arenas 2009), so a name that goes with everything is not taken to go
    with anything in particular.
    """
    w = weights.double()
    plus, minus = w.clamp(min=0.0), (-w).clamp(min=0.0)
    kp, km = plus.sum(dim=1), minus.sum(dim=1)
    mp, mm = float(kp.sum()), float(km.sum())
    expected = torch.zeros_like(w)
    if mp > 0.0:
        expected += torch.outer(kp, kp) / mp
    if mm > 0.0:
        expected -= torch.outer(km, km) / mm
    return w - expected, mp + mm


def gain_of(weights: torch.Tensor, side: torch.Tensor) -> float:
    """Intention: how much better than chance one cut is, on these relations — 0 when there is nothing to measure."""
    b, total = modularity(weights)
    if total <= 0.0:
        return 0.0
    s = side.double()
    return float(s @ b @ s) / (2.0 * total)


def split(weights: torch.Tensor) -> tuple:
    """The best cut of a group into two sides (+1 / -1 each), and its gain over chance.

    Intention: the strongest direction of the relations-less-chance; names
    on its plus side go one way. A group whose strongest direction brings
    nothing (or has everyone on one side) is not cut: its gain is 0.
    """
    n = weights.shape[0]
    if n < 2:
        return torch.ones(n), 0.0
    b, total = modularity(weights)
    if total <= 0.0:
        return torch.ones(n), 0.0
    strongest = strongest_direction(b)
    if strongest is None:
        return torch.ones(n), 0.0
    value, vector = strongest
    if value <= 0.0:
        return torch.ones(n), 0.0
    side = torch.where(vector >= 0.0, 1.0, -1.0).double()
    if int((side > 0).sum()) in (0, n):
        return torch.ones(n), 0.0
    return side.float(), gain_of(weights, side)


def strongest_direction(b: torch.Tensor):
    """The largest eigenvalue of a symmetric matrix and its direction, or None when it cannot be measured.

    Intention: the solver must not end the whole step. On 2026-11-18 16:22 UTC
    train_chat died because torch.linalg.eigh "failed to converge" on an
    ill-conditioned relations matrix. So: a matrix holding NaN or infinity
    has no measurable direction; the matrix is made exactly symmetric; when
    torch's solver fails, numpy's (a separate LAPACK build) is asked. If
    both fail, numpy's error is raised: that is a real fault to see, not to
    hide. Each failure keeps the matrix it failed on (keep_failed_matrix),
    and the raised error names where.
    """
    if not bool(torch.isfinite(b).all()):
        return None
    b = (b + b.T) / 2.0
    # Intention (BUILD_LOG 2851): a big group asks only for its top direction (top_direction), not every one.
    top = top_direction(b)
    if top is not None:
        return top
    try:
        values, vectors = torch.linalg.eigh(b)
        return float(values[-1]), vectors[:, -1]
    except RuntimeError as torch_error:
        keep_failed_matrix(b, "torch", torch_error)
    import numpy
    try:
        values, vectors = numpy.linalg.eigh(b.detach().cpu().numpy())
    except numpy.linalg.LinAlgError as numpy_error:
        kept = keep_failed_matrix(b, "numpy", numpy_error)
        raise numpy.linalg.LinAlgError(f"{numpy_error} (both solvers failed; matrix kept at {kept or 'nowhere: save failed'})") from numpy_error
    return float(values[-1]), torch.from_numpy(vectors[:, -1].copy()).to(b.dtype)


def top_direction(b: torch.Tensor):
    """The largest eigenvalue of a symmetric matrix and its direction, found alone and checked; None to use eigh.

    Intention (BUILD_LOG 2851; Andrew 2026-10-16, "get everything in working order"): measured 2026-12-10, one
    learn_sounds turn (01:35-02:46 UTC) spent 50 of its 71 minutes rebuilding the concept hierarchy of 3,925 names,
    most of it inside torch.linalg.eigh, which works out all 3,925 directions when a split reads only the strongest.
    Here only that one is found (torch.lobpcg, from a fixed start so the same matrix gives the same cut), and it is
    used only when it is checked: its residual |b v - value v| is small against the size of b, and its value is no
    lower than where the fixed start began (the solver climbed toward the top, not away from it). Otherwise None,
    and the full solver (with its own fallback) answers as before. No size is set: a group too small for the top-only
    solver (torch says so with a ValueError) is solved whole, as before.
    """
    n = b.shape[0]
    work = b.double()
    start = torch.linspace(1.0, 2.0, n, dtype=torch.float64).unsqueeze(1)
    start = start / start.norm()
    try:
        values, vectors = torch.lobpcg(work, k=1, X=start.clone(), largest=True, niter=400, tol=1e-9)
    except Exception:  # fault: ok any failure of the top-only solver only means the full solver answers instead
        return None
    value, vector = float(values[0]), vectors[:, 0]
    if not (torch.isfinite(vector).all() and abs(value) < float("inf")):
        return None
    scale = max(float(work.norm()), 1e-300)
    if float((work @ vector - value * vector).norm()) > 1e-6 * scale:
        return None
    if value < float(start[:, 0] @ work @ start[:, 0]) - 1e-9 * scale:
        return None
    # Intention: the same direction gives the same sides every time - its largest part is put on the plus side.
    if float(vector[int(vector.abs().argmax())]) < 0.0:
        vector = -vector
    return value, vector.to(b.dtype)
