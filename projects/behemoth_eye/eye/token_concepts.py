# WARP3/projects/behemoth_eye/eye/token_concepts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/token_concepts.py
#  Used by   : eye/eye.py (Eye.token_concepts — after each look that is not
#              quiet), eye/keeping.py, eye/tests/test_tokens_and_tasks.py.
#  Uses      : eye/token_collision.py (two pairs claiming one token),
#              eye/need_rule.py (Need), eye/pace.py (Pace), eye/turn_clock.py
#              (whether the turn has ended), the Eye (its
#              holders, the hierarchy's spreads, `here_and_away`,
#              `teach_looks`, receipts); torch; (stdlib) time.
#  Description:
#    EVERY TOKEN THE EYE KEEPS SEEING GETS A CONCEPT OF ITS OWN. A token no
#    concept owns is first held, with others, by a numbered synthetic pair
#    (eye.py `_held_from`). Here a held token is given a concept of its own
#    name — the concept of that token — when need says so:
#      * it has come back (held on more than one piece);
#      * it is not a hub: its spread (how evenly everything fires on it,
#        hierarchy/placing.py) is no more than the usual token's — a token
#        that fires with everything names nothing;
#      * its holder answers its place poorly: what a concept of its own would
#        bring is how far the holder is from saying "is" there;
#      * that, per second a token concept costs, is at least what the token
#        concepts already made are learning a second (need_rule.py).
#    The new concept is taught its token's place as what it is and the rest
#    of the piece as what it is not, and its holder lets the token go. It
#    fires first, on the token's own place, and the concepts above it read
#    its tag in the cycles after — so each token's concept is what brings on
#    the higher, deeper concepts for the task at hand.
#    THE TOKENS ARE GONE THROUGH INSIDE THE TURN (BUILD_LOG 1595c). Between
#    one token and the next the turn's clock is read (turn_clock.py, the one
#    clock BUILD_LOG 1001 gave every look); at the turn's end the rest stay
#    with their holders, as they were, and are met again on the next look.
#    Which tokens were measured to be a different concept from the pair of
#    their name (token_collision.py) is kept with the Eye, so a new turn
#    does not measure the same ones again.
#  User intention (Andrew, 2026-09-26): "It should try to spawn new concepts
#    from the tokens they see and that should be the concept of that token
#    that should activate higher more in-depth concepts for the task at hand
#    to all be under the concept of that task."
# ============================================================================
"""A concept of its own for each token the Eye keeps seeing — spawned by need."""
from __future__ import annotations

import time

import torch

from . import turn_clock
from .need_rule import Need
from .pace import Pace


def usual_spread(spread: dict) -> float | None:
    """Intention: the middle token's spread — what "not a hub" is measured against; None with none measured."""
    values = sorted(spread.values())
    return values[len(values) // 2] if values else None


class TokenConcepts:
    """Tokens given concepts of their own, and what that has bought."""

    def __init__(self) -> None:
        """Intention: nothing spawned yet, nothing measured."""
        self.pace = Pace()
        self.each = 0.0
        self.spawned = 0
        from .token_collision import TokenCollision
        self.collision = TokenCollision()

    def _cost(self, seconds: float) -> None:
        """Intention: what one spawn costs, as a running mean."""
        self.spawned += 1
        self.each += (float(seconds) - self.each) / self.spawned

    def spawn(self, eye, sides: dict, tags, tokens: list) -> list:
        """Every held token on this piece that need says should be a concept of its own, made; their names."""
        spread = getattr(eye.concept_hierarchy, "spread", {}) or {}
        usual = usual_spread(spread)
        made = []
        for tag in tokens:
            # Intention (BUILD_LOG 1595c): a token is one whole piece of work (a concept made and taught, or a trial
            # measured on every held-back piece), so between tokens is where this can stop cleanly. Two train_eye
            # turns on 2026-11-13 ran 2-3 hours inside ONE look here, on a turn given about 40 minutes: nothing in
            # this loop read the turn's clock. What is not reached stays with its holder for the next look.
            if turn_clock.over(eye.clock):
                break
            holder = eye.concepts.holder_of(tag.name)
            if holder is None or holder.holds.get(tag.name, 0) < 2:
                continue
            same = eye.named(tag.name)
            if same in eye.concepts.pairs:
                # Intention (Andrew, 2026-11-01, token_fold.py): the token is
                # another way of writing a concept already made (made earlier
                # on this same piece, from its other spelling): it becomes a
                # second token of that concept, taught here, and is not made
                # twice.
                # Intention (BUILD_LOG 1517): the same holds when the token's
                # OWN name is already a pair while a holder still holds it -
                # it is taught to that pair and let go, never made again
                # (making it again killed the 2026-11-11 17:16 train_eye turn).
                here, away = eye.here_and_away(sides, tag.side, tag.center, tag.span)
                if same == tag.name:
                    # Intention (Andrew 2026-11-11 15:31, BUILD_LOG 1531): TWO PAIRS CLAIM THIS TOKEN - the holder
                    # and the pair named for it. Whether they are one concept is decided by evidence: tried as one,
                    # measured on held-back pieces, kept only if the score did not drop (token_collision.py). 1517
                    # taught the named pair and let the token go without measuring.
                    self.collision.settle(eye, tag.name, holder, sides, here, away, tags)
                    continue
                eye.aliases[str(tag.name)] = same
                eye.growth.record("token fold", tag.name, f"another way of writing {same}: a second token for it")
                eye.teach_looks(same, sides, here, away, tags)
                holder.holds.pop(tag.name, None)
                continue
            if usual is not None and spread.get(tag.name, 0.0) > usual:
                continue
            here, away = eye.here_and_away(sides, tag.side, tag.center, tag.span)
            before = self._answer(eye, holder.name, sides, here, tags)
            gain = (1.0 - before) / 2.0
            if not Need.worth(gain, self.each, self.pace):
                continue
            started = time.monotonic()
            seen_times = holder.holds.get(tag.name, 0)
            pair = eye.concepts.add_synthetic(tag.name, "the Eye: a token it keeps seeing")
            eye.concept_activation.join(pair.name)
            eye.teach_looks(pair.name, sides, here, away, tags)
            holder.holds.pop(tag.name, None)
            after = self._answer(eye, pair.name, sides, here, tags)
            seconds = time.monotonic() - started
            self.pace.add(max(after - before, 0.0) / 2.0, seconds, 1)
            self._cost(seconds)
            eye.growth.record("synthetic", pair.name,
                              f"token seen on {seen_times} pieces, held by {holder.name}, "
                              f"answered there {before:+.2f} by its holder")
            made.append(pair.name)
        return made

    @staticmethod
    def _answer(eye, name: str, sides: dict, here: list, tags) -> float:
        """Intention: how strongly one pair says "is" on a token's own place, -1..1."""
        adapted, _ = eye.concept_cycle.read_looks(sides, here)
        seen = torch.stack([tags.seen_by(look, sides[look.side].shape)[0].to(adapted.device) for look in here])
        return float(eye.concepts.pairs[name].strength(torch.cat([adapted, seen], dim=1)).mean())

    def kept(self) -> dict:
        """Intention: the record as plain data."""
        known: dict = {}
        self.pace.into(known)
        # Intention (BUILD_LOG 1595c): the tokens MEASURED to be a different concept are kept. Each train_eye turn
        # is a new process, so without this every turn measured the same collisions again before anything else.
        return {"pace": known["pace"], "each": self.each, "spawned": self.spawned,
                "apart": sorted(self.collision.measured)}

    @classmethod
    def restore(cls, kept: dict) -> "TokenConcepts":
        """Intention: back as kept."""
        out = cls()
        kept = kept or {}
        out.pace = Pace.of({"pace": kept.get("pace")})
        out.each, out.spawned = float(kept.get("each", 0.0)), int(kept.get("spawned", 0))
        out.collision.measured = {str(token) for token in kept.get("apart") or ()}
        out.collision.apart = set(out.collision.measured)
        return out
