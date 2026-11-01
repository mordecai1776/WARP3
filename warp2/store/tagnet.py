# WARP2/warp2/store/tagnet.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tagnet.py
#  Used by   : warp2/store/overgraph.py (a search runs under a configuration);
#              the loop, which records whether what came back was any use.
#  Uses      : warp2/store/store.py (configurations are facts like everything
#              else), warp2/settings.py; stdlib hashlib.
#  Description:
#    The knobs the tag network can be read with, each carrying a weight that
#    moves with use, so the network finds the reading that actually works
#    instead of the one somebody guessed at.
#  User intention (Andrew, 2026-08-27):
#    "Then we should add weights to tagnet configurations, that way it can find
#    the best by use."
#    This is his 2026-07-02 directive arriving in a place that can hold it —
#    "formation webs scored by config performance" — which in WARP never got a
#    scoreboard. Here a configuration is an ordinary subject in the store, its
#    weight is an ordinary fact, and because facts are temporal the weight's
#    whole trajectory stays readable: not just which reading is best, but when
#    it became best and what it beat.
#  Principles: Smooth — the weight is a magnitude on a gradient, never a flag,
#    and the choice between configurations is proportional, never a switch.
#    Adaptive — nothing here is a fixed threshold; the knobs are the thing being
#    learned. Clean — one owner of the weights, and they live with the data.
# ============================================================================
from __future__ import annotations

import hashlib

from warp2.settings import fraction, number

# The scale every score in WARP uses: 1..1000, neutral in the middle. A new
# configuration starts here — neither trusted nor doubted — so its first few
# uses decide its standing rather than a number somebody picked.
NEUTRAL = number("WARP2_TAGNET_NEUTRAL", 500, minimum=1)
FLOOR = number("WARP2_TAGNET_FLOOR", 1, minimum=1)
CEILING = number("WARP2_TAGNET_CEILING", 1000, minimum=2)

# How sharply the choice favours the leader. 1.0 is proportional to weight;
# higher exploits harder, lower explores more. A setting, because how much
# exploration is worth paying for is a judgement about the work.
SHARPNESS = fraction("WARP2_TAGNET_SHARPNESS", 2.0, minimum=0.1)

# The slowest the running average may move, so a configuration with a thousand
# uses behind it can still be corrected by a run of failures.
MIN_ALPHA = fraction("WARP2_TAGNET_MIN_ALPHA", 0.05, minimum=0.001)

# How much neutral prior a reading is judged against before its own record
# outweighs it. Three trials' worth: enough that two lucky searches cannot
# crown a configuration, small enough that a reading proves itself quickly.
PRIOR_TRIALS = fraction("WARP2_TAGNET_PRIOR_TRIALS", 3.0, minimum=0.0)

# What a use is worth when the work that followed it FAILED. A quarter, not a
# half: an answer that led somewhere wrong is worth less than a correct answer
# that came third, and at a half the ordering came out the other way round.
FAILURE_FACTOR = fraction("WARP2_TAGNET_FAILURE_FACTOR", 0.25, minimum=0.0)

# And the FASTEST it may move, which the first version got wrong: at 2/(n+1)
# the very first use has weight 1.0, so one lucky search crowned a
# configuration outright and threw the neutral prior away. Measured: a config
# jumped 500 -> 900 on a single observation and never left, so its weight had
# no trajectory to read. Half is the most any one use may be worth.
MAX_ALPHA = fraction("WARP2_TAGNET_MAX_ALPHA", 0.5, minimum=0.01)


# The knobs. Each one changes what a search actually returns, which is the only
# reason for a knob to exist — a configuration nobody can tell apart from
# another is a setting pretending to be a choice.
#
#   kinds            which tag addresses may seed a search
#   rarity           how hard a common word is discounted (0 = not at all)
#   depth            hops from a seed tag down to the things
#   expand           whether the query is widened through the network's
#                    neighbours before it is answered
#   min_points       how many of the query's words a thing must carry
#   hops             how far the context slice walks the structure
#   terms            how much the slice trusts what the tag network says
#
# The last two are here because a reading of the network is not only how a
# search is answered — it is also how much of the network a worker is shown.
# Keeping them in the same bundle is what lets one weight say whether that
# whole way of reading is working.
DEFAULTS = {
    "kinds": ("point",),
    "rarity": 1.0,
    "depth": 2,
    "expand": 0,
    "min_points": 1,
    "hops": 1,
    "terms": 0.6,
}


class Configuration:
    """One named way of reading the tag network.

    Intention: a plain, comparable bundle of knobs. It is not stored as an
    object — it is stored as facts — so this class exists only to keep the
    defaults in one place and to give the knobs a name a person can say.
    """

    def __init__(self, name: str, **knobs) -> None:
        """Intention: a named set of knobs, starting from the defaults; knobs that are not known are left out.
        """
        self.name = str(name)
        self.knobs = dict(DEFAULTS)
        self.knobs.update({k: v for k, v in knobs.items() if k in DEFAULTS})

    def __getitem__(self, key: str):
        """Intention: read one knob by name, so a configuration can be used like a dict."""
        return self.knobs[key]

    def __repr__(self) -> str:
        """Intention: show the name and knobs, for reading in logs and tests."""
        return f"Configuration({self.name!r}, {self.knobs})"


class TagNet:
    """The configurations, their weights, and the choice between them.

    Intention: one owner of "which reading of the network is best for this
    purpose, on the evidence so far". Purposes are separate scoreboards,
    because the reading that answers "where is this defined" is not the one
    that answers "what is this area about".
    """

    def __init__(self, store) -> None:
        """Intention: keep the store, and start with no configurations and no trial counts held in memory."""
        self.store = store
        self._configs: dict[str, Configuration] = {}
        self._trials: dict[str, int] = {}

    # -- the configurations --------------------------------------------------

    def register(self, name: str, **knobs) -> Configuration:
        """Declare a way of reading, and put it in the store as a subject.

        Intention: a configuration is a thing like any other — tagged, findable,
        temporal. That is what lets "which readings have we tried" be a question
        the store answers rather than something a person remembers.
        """
        config = Configuration(name, **knobs)
        self._configs[config.name] = config
        subject = f"config:{config.name}"
        self.store.assert_fact(subject, "has", attr="kind", value="configuration")
        for knob, value in sorted(config.knobs.items()):
            printed = ",".join(str(v) for v in value) if isinstance(value, tuple) else str(value)
            self.store.assert_fact(subject, "has", attr=f"knob:{knob}", value=printed)
        return config

    def configurations(self) -> list:
        """Intention: every configuration held, in name order, so a listing is the same each time."""
        return [self._configs[name] for name in sorted(self._configs)]

    # -- the weights ---------------------------------------------------------

    def performance(self, name: str, purpose: str = "search") -> int:
        """HOW WELL IT DID — the running average of its outcomes, and nothing else.

        Intention: recent performance, unqualified by how much evidence stands
        behind it. Kept separate because the two questions Andrew named are
        different: this one is "how well did it do", and `weight` is "what is
        that worth to me, given how much it has been used".
        """
        facts = self.store.current(subject=f"config:{name}", attr=_performance_attr(purpose))
        if not facts:
            return int(NEUTRAL)
        try:
            return int(facts[0]["value"])
        except (TypeError, ValueError):
            return int(NEUTRAL)

    def weight(self, name: str, purpose: str = "search", under=()) -> int:
        """WELL USE AND HOW WELL IT DID, in one number.

        Intention: performance shrunk toward neutral by how little evidence
        stands behind it. Two perfect searches are not proof; two hundred are.
        The formula is one line and says exactly that — the neutral prior counts
        for `PRIOR_TRIALS` uses, and real uses outvote it as they arrive:

            weight = (neutral x prior + performance x trials) / (prior + trials)

        This is why certainty is visible as distance from neutral, and why a
        new reading cannot leap to the top of the ranking on a lucky run.
        """
        trials = float(self.trials(name, purpose))
        performance = float(self.performance(name, purpose))
        # Intention: `under` IS WHERE A NARROW SCOREBOARD STARTS FROM. Andrew,
        # 2026-09-18, folded the lens web in here: the context reading is
        # learned per model and per kind of work. A new model's board does not
        # start from nothing — it starts from what the broader board already
        # knows, and its own uses outvote that as they arrive. The same one
        # line, with the broader weight in place of neutral. Smooth: no switch
        # from "general" to "specific" at some trial count.
        prior = float(self.weight(name, under[0], tuple(under[1:]))) if under else float(NEUTRAL)
        blended = (prior * PRIOR_TRIALS + performance * trials) / (PRIOR_TRIALS + trials)
        return int(max(FLOOR, min(CEILING, round(blended))))

    def trials(self, name: str, purpose: str = "search") -> int:
        """Intention: how many times this configuration was tried for this purpose, read from the store (0 if
        none or unreadable).
        """
        facts = self.store.current(subject=f"config:{name}", attr=_trials_attr(purpose))
        try:
            return int(facts[0]["value"]) if facts else 0
        except (TypeError, ValueError):
            return 0

    def record(self, name: str, score: int, purpose: str = "search") -> dict:
        """Fold one use into a configuration's standing.

        Intention: THE WHOLE POINT — "find the best by use". `score` is a
        magnitude 0..1000 saying how much that reading helped: what the caller
        actually consumed, or how far up the answer it wanted appeared. The
        average eases from "trust this new number" toward "trust the
        accumulated picture" as evidence arrives, but never freezes, so a
        configuration that stops working can still be corrected.

        The new weight is asserted as a fact, which supersedes the old one and
        leaves it readable — so the trajectory of a reading's standing is
        history, not a number that was quietly overwritten.
        """
        subject = f"config:{name}"
        trials = self.trials(name, purpose) + 1
        alpha = min(MAX_ALPHA, max(2.0 / (trials + 1.0), MIN_ALPHA))
        blended = (1 - alpha) * float(self.performance(name, purpose)) + alpha * float(score)
        performance = int(max(FLOOR, min(CEILING, round(blended))))
        self.store.assert_fact(subject, "has", attr=_performance_attr(purpose),
                               value=str(performance), confidence=performance)
        self.store.assert_fact(subject, "has", attr=_trials_attr(purpose), value=str(trials))
        return {"config": name, "purpose": purpose, "performance": performance,
                "weight": self.weight(name, purpose), "trials": trials}

    def record_use(self, name: str, returned: int = 0, chosen_rank: int | None = None,
                   worked: bool | None = None, purpose: str = "search") -> dict:
        """One use of a reading, scored by HOW WELL IT DID.

        Intention: Andrew, 2026-08-27 — "well use and how well it did". Two
        different things, and the weight needs both. USE is the trial count:
        how much evidence stands behind this reading at all. HOW WELL IT DID is
        this score, and it is DERIVED here rather than invented by the caller,
        so every configuration is judged by the same rule and the rule can be
        argued with in one place.

          returned nothing            -> 0    it ran and gave the caller nothing
          returned, nothing taken     -> 250  it answered, and the answer was passed over
          the caller took result #r   -> 1000/r   first place is worth all of it,
                                                  second half, third a third —
                                                  reciprocal rank, because being
                                                  nearly right at position nine is
                                                  not nearly being right
          and the work then failed    -> a quarter  the thing was found and it was
                                                     still the wrong thing. At a half,
                                                     a wrong first place outscored a
                                                     right third place, which is the
                                                     wrong way round.

        Evidence enters the weight on its own, without a separate confidence
        term: the running average starts neutral and no single use may move it
        more than halfway, so a reading with two trials behind it cannot climb
        past about 750 however well it did, while one with two hundred can sit
        at 950. Certainty is visible as distance from neutral.
        """
        if not returned:
            score = 0
        elif chosen_rank is None:
            score = 250
        else:
            score = int(round(CEILING / max(1, int(chosen_rank))))
        if worked is False:
            score = int(score * FAILURE_FACTOR)
        result = self.record(name, score, purpose=purpose)
        result["score"] = score
        result["returned"] = int(returned)
        result["rank"] = chosen_rank
        return result

    # Intention: `among` names which configurations may answer. The fleet
    # registers every model into this same network, so without it a context
    # reading could come back as a model's name, with default knobs. Found
    # 2026-09-18 while folding the lens in.
    def ranking(self, purpose: str = "search", under=(), among=None) -> list:
        names = sorted(self._configs) if among is None else sorted(
            name for name in among if name in self._configs)
        rows = [{"config": name, "weight": self.weight(name, purpose, under),
                 "performance": self.performance(name, purpose),
                 "trials": self.trials(name, purpose)} for name in names]
        rows.sort(key=lambda r: (-r["weight"], r["config"]))
        return rows

    # -- the choice ----------------------------------------------------------

    def best(self, purpose: str = "search") -> Configuration | None:
        """Intention: the configuration ranked first for this purpose, or None when nothing is ranked yet."""
        rows = self.ranking(purpose)
        return self._configs[rows[0]["config"]] if rows else None

    def choose(self, purpose: str = "search", stream: str = "", under=(),
               among=None) -> Configuration | None:
        """Pick a reading, favouring the best without ever silencing the rest.

        Intention: Smooth — proportional to weight raised to a sharpness, not a
        switch that locks onto the leader. A configuration that is behind still
        gets its share of trials, which is the only way a better one is ever
        discovered; and a configuration that was best but has stopped working
        loses its share gradually rather than all at once.

        The draw is DETERMINISTIC — a digest of the purpose, the stream and the
        trial number — because a run that cannot be replayed cannot be
        explained. (WARP learned this the hard way: `abs(hash(stream))` is
        salted per process, so its "deterministic" counter broke across every
        restart.)
        """
        rows = self.ranking(purpose, under, among)
        if not rows:
            return None
        weights = [max(float(FLOOR), float(r["weight"])) ** SHARPNESS for r in rows]
        total = sum(weights)
        key = f"{purpose}|{stream}|{self._trials.get(purpose, 0)}".encode("utf-8")
        draw = int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big")
        point = (draw / float(1 << 64)) * total
        self._trials[purpose] = self._trials.get(purpose, 0) + 1
        running = 0.0
        for row, weight in zip(rows, weights):
            running += weight
            if point <= running:
                return self._configs[row["config"]]
        return self._configs[rows[-1]["config"]]


# Intention: the attribute names are derived, not spelled out at each call site,
# so a purpose can be added without touching anything that reads them.
def _performance_attr(purpose: str) -> str:
    return f"performance:{purpose}"


def _trials_attr(purpose: str) -> str:
    """Intention: the one name of the attribute that holds a trial count for a purpose, so reads and writes
    agree.
    """
    return f"trials:{purpose}"
