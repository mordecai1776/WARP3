# MiniAPEX

Status: seed program for the full APEX. Date: 2026-06-03.

The two-level convergence loop, as its own program. Everything is a positive/
negative PAIR, and both loops carry an ENERGY system.

## Flow

```
binary -> holo / tori (representation, imported from UHE)
  CONCEPT LOOP (repeat until no new firing OR max depth):
    activation PAIR reads (v, prime) -> fires concept PAIRS (the pair-form)
    each fired pair gets ENERGY (granted on firing, depletes each iteration)
    the pair reads (v, prime) and maps its energy-scaled output INTO the prime
    updated prime feeds the next iteration; a pair fires once per pass
  master PAIR reads (v, full prime)
  ACTION LOOP (repeat until no new firing OR max depth):
    master's activation PAIR fires action PAIRS; each gets ENERGY and acts
    repeatedly with depleting energy until spent
  -> output
```

## Run

```
cd APEX/MiniAPEX
set PYTHONPATH=src;..\UHE\src;..\Adaptive layers by attention\src
python run_miniapex.py
```

## Design notes / invariants

- Every sub-network is a pos/neg PAIR (activation, concept, master, action).
  `_block()` is a thin placeholder for a PopUpGraph net — "the network used for
  everything is the PopUp network, refine as needed."
- The prime mapping IS the competition ("fighting and getting along are the same
  in a math space"); no explicit winner-take-all.
- Convergence = firing falls below eps OR a safety max depth. Early stopping is
  a LEARNED behaviour (at init the untrained activation fires everything).
- Energy is granted on firing and depletes (decay) so a pair/action keeps acting
  with decaying strength until spent.

## Depends on UHE

For now MiniAPEX imports the holo/tori encoders and config from `UHE` (the
representation layer). That dependency can be vendored in later if MiniAPEX
should be fully self-contained.

## TODO (build out into full APEX)

- Trainer + GUI (reuse the UHE twonet patterns).
- Swap `_block` -> real PopUpGraph nets.
- Self-training loop + new concept/action discovery (the loop's energy / depth /
  uncertainty in `aux` are the hooks for these).
- Growable/prunable activation nodes; metanetwork oversight of every factor.
