# Path: APEX/prototype_systems/MiniAPEX/src/apex/core/probe_commit.py
#
# Used by: apex/core/__init__.py,
#          miniapex/discovery_growth.py (imports probe_and_commit)
# Uses:    miniapex/concept_module.py (ConceptModule — type hint only)
#
# Description:
#   ProbeCommit — governance wrapper for structural mutations in concept-pair
#   modules.
#
#   Intent 7 (Probe-Measure-Commit for All Structural Changes):
#     Every structural change to the model — a ghost-slot activation, a
#     weight mask, a capacity bump — must be measured before committing.
#     If the measured improvement is below a configurable threshold, the
#     mutation is rolled back as if it never happened.
#
#   Two APIs:
#     1. ProbeCommit — context-manager class (explicit control; inspectable)
#     2. probe_and_commit — convenience function (wraps ProbeCommit in one call)
#
#   The primary consumer is discovery_growth.py, which imports probe_and_commit:
#
#       result = probe_and_commit(
#           concept_loop,
#           mutation_fn=lambda: concept_loop.activate_ghost_slot(...),
#           measure_fn=self.measure_fn,
#           mutation_tag="activate_ghost:<id>",
#           min_improvement=self.min_improvement,
#       )
#       if not result.committed:
#           continue   # slot was rolled back; move on
#
#   Rollback contract:
#     Rollback is performed via model.deactivate_ghost_slot(slot_idx), where
#     slot_idx is the return value of mutation_fn.  ConceptLoop implements
#     deactivate_ghost_slot as the exact inverse of activate_ghost_slot.
#     Any model that does not support deactivate_ghost_slot commits
#     unconditionally (graceful degradation, logged as a warning).
#
#   Design principles:
#     Clean    — measure before and after; commit or rollback; one result object.
#     Adaptive — min_improvement=0.0 means any positive delta commits; raise
#                it to require meaningful improvement before accepting growth.
#     Smooth   — delta is a float, not a binary accept/reject; callers can log
#                or plot it to track model improvement over time.
#     Modular  — ProbeCommit and CommitResult are the only exported types;
#                all rollback logic is encapsulated here.
#
# User intention:
#   ProbeCommit is the enforcement layer for Intent 7.  It ensures that no
#   ghost slot is permanently activated without evidence that it helps.
#   Rollback is non-destructive (just re-masks the slot) so retrying later
#   with a different candidate is always possible.

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from miniapex.concept_module import ConceptModule

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# CommitResult
# ---------------------------------------------------------------------------

@dataclass
class CommitResult:
    """Outcome of a single ProbeCommit run.

    Intention:
        Single object returned by ProbeCommit.__exit__ and probe_and_commit.
        Callers inspect committed and delta; everything else is for logging.

    Fields:
        committed:    True if the mutation was kept; False if rolled back.
        delta:        measure_after - measure_before (0.0 if no measure_fn).
        mutation_tag: label from the caller (e.g. "activate_ghost:cid").
        note:         human-readable explanation of the decision.
    """
    committed:    bool
    delta:        float
    mutation_tag: str
    note:         str = ""


# ---------------------------------------------------------------------------
# ProbeCommit — context manager
# ---------------------------------------------------------------------------

class ProbeCommit:
    """Context manager that wraps a structural mutation with measure-and-commit.

    Intention:
        Probe → Mutate → Measure → Commit or Rollback.  All four steps happen
        inside one with-block; the caller reads result.committed after exit.

    Usage (explicit)::

        pc = ProbeCommit(
            model,
            mutation_fn=lambda: model.activate_ghost_slot(candidate_id=cid),
            measure_fn=measure_fn,
            mutation_tag=f"activate_ghost:{cid}",
            min_improvement=0.0,
        )
        with pc:
            pass
        if not pc.result.committed:
            log.info("rolled back: %s", pc.result.note)

    Exceptions inside the with-block roll back automatically and re-raise.

    Smooth: delta=0.0 with min_improvement=0.0 commits (≥ satisfied).
    """

    def __init__(
        self,
        model: "ConceptModule",
        *,
        mutation_fn: Callable[[], Any],
        measure_fn: Callable[[], float] | None = None,
        mutation_tag: str = "unnamed_mutation",
        min_improvement: float = 0.0,
    ) -> None:
        # Intention: store all config; __enter__ drives the measurement.
        self._model        = model
        self._mutation_fn  = mutation_fn
        self._measure_fn   = measure_fn
        self._tag          = mutation_tag
        self._min_delta    = min_improvement
        self._slot_idx: int | None = None
        self.result: CommitResult | None = None  # available after __exit__

    # ------------------------------------------------------------------
    # Context manager protocol
    # ------------------------------------------------------------------

    def __enter__(self) -> "ProbeCommit":
        # Step 1 — measure baseline (before mutation).
        # Intention: capture the current quality before touching the model.
        self._before = self._measure_fn() if self._measure_fn is not None else None

        # Step 2 — apply mutation, capture rollback token (slot index).
        # Intention: mutation_fn returns an int (slot_idx) or None (no capacity).
        self._slot_idx = self._mutation_fn()
        return self

    def __exit__(
        self,
        exc_type: type | None,
        exc_val: BaseException | None,
        exc_tb: object | None,
    ) -> bool:
        """Measure after mutation; commit or rollback.

        Intention: always run rollback logic — even if an exception occurred
        inside the with-block — so the model never ends up in a half-mutated
        state.  Then re-raise the exception (return False).
        """
        committed, delta, note = self._decide()
        self.result = CommitResult(
            committed    = committed,
            delta        = delta,
            mutation_tag = self._tag,
            note         = note,
        )

        if not committed and exc_type is None:
            # Normal rollback (no exception) — already handled in _decide.
            pass
        elif exc_type is not None:
            # Exception path — rollback if we haven't already.
            self._rollback(self._slot_idx)
            self.result = CommitResult(
                committed    = False,
                delta        = delta,
                mutation_tag = self._tag,
                note         = f"rollback on exception: {exc_val}",
            )

        # Log at debug level so probe-commit churn doesn't flood logs.
        log.debug(
            "probe_commit [%s]: committed=%s delta=%.4f — %s",
            self._tag, self.result.committed, self.result.delta, self.result.note,
        )

        return False  # always re-raise exceptions

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _decide(self) -> tuple[bool, float, str]:
        """Measure after mutation and decide commit vs rollback.

        Returns (committed, delta, note).

        Intention: isolated so both normal and exception paths share logic.
        """
        slot_idx = self._slot_idx

        # Case 1: mutation returned None — no capacity, nothing to roll back.
        if slot_idx is None:
            return False, 0.0, "no ghost capacity remaining"

        # Case 2: no measure_fn — commit unconditionally.
        if self._measure_fn is None:
            return True, 0.0, "committed (no measure_fn)"

        # Case 3: measure delta and decide.
        after = self._measure_fn()
        delta = after - (self._before or 0.0)

        if delta >= self._min_delta:
            return True, delta, f"committed (delta={delta:.4f} >= min={self._min_delta:.4f})"

        # Rollback.
        self._rollback(slot_idx)
        return (
            False,
            delta,
            f"rolled back (delta={delta:.4f} < min={self._min_delta:.4f})",
        )

    def _rollback(self, slot_idx: int | None) -> None:
        """Call model.deactivate_ghost_slot if the model supports it.

        Intention: deactivate_ghost_slot is the ConceptModule contract for
        rollback.  If the model doesn't implement it, log a warning and
        commit unconditionally (graceful degradation).
        """
        if slot_idx is None:
            return
        if hasattr(self._model, "deactivate_ghost_slot"):
            self._model.deactivate_ghost_slot(slot_idx)
        else:
            log.warning(
                "probe_commit [%s]: model %r has no deactivate_ghost_slot — "
                "cannot roll back slot %d; committing unconditionally.",
                self._tag, type(self._model).__name__, slot_idx,
            )


# ---------------------------------------------------------------------------
# probe_and_commit — convenience function (primary API)
# ---------------------------------------------------------------------------

def probe_and_commit(
    model: "ConceptModule",
    *,
    mutation_fn: Callable[[], Any],
    measure_fn: Callable[[], float] | None = None,
    mutation_tag: str = "unnamed_mutation",
    min_improvement: float = 0.0,
) -> CommitResult:
    """Probe a structural mutation; commit if it improves the metric.

    Intention:
        Single-call entry point for callers that don't need the context-manager
        form.  Wraps ProbeCommit internally; all semantics are identical.

    Args:
        model:          A ConceptModule (or any object implementing
                        activate_ghost_slot / deactivate_ghost_slot).
        mutation_fn:    Callable that applies the mutation; must return an int
                        slot index (for rollback) or None (no capacity).
        measure_fn:     Optional callable → float.  Called before and after the
                        mutation.  If None, the mutation commits unconditionally.
        mutation_tag:   Human-readable label for logging (e.g. "activate_ghost:cid").
        min_improvement: Minimum delta (after - before) to commit.  Default 0.0
                         means any non-negative delta commits.

    Returns:
        CommitResult with .committed, .delta, .mutation_tag, .note.

    Smooth: delta=0.0 with min_improvement=0.0 commits (≥ is satisfied).
    Clean:  all rollback is encapsulated here; the caller only reads the result.
    """
    pc = ProbeCommit(
        model,
        mutation_fn   = mutation_fn,
        measure_fn    = measure_fn,
        mutation_tag  = mutation_tag,
        min_improvement = min_improvement,
    )
    with pc:
        pass  # __enter__ applies mutation; __exit__ decides commit/rollback
    return pc.result  # type: ignore[return-value]
