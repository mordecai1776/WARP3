# `warp2/nexus`

6 files of code (516 lines), 2 test files (171 lines). Made by `bench/code_map.py` from each file's own header.

> Levels of control, families, and internal and external coins.

## Code

### `warp2/nexus/__init__.py` (34 lines)

Levels of control between machines, and the families they belong to (BUILD_LOG 1159). Every machine has a standing — its family and its level — said in a certificate its family's owner key signed. The standings decide who may direct whom and who serves whom, and the coin record keeps two kinds: internal coins for work inside one family, which never leave it, and external coins for work between families — so a family never pays itself.

- **Used by:** warp2/work/side/share.py (FamilyHere), warp2/nexus/tests/.
- **Uses:** warp2/nexus/{levels,family,control,coins,here}.py.
- **User intention:** "First we need to make sure the system recognizes levels of control. The nexuses should be able to layer in levels. We need to make sure that with this set up we don't have the system pay itself for what it has done for itself. So we need to get that in there so all within the same family it dose not produce coins and just dose so between nexus families." 00:03: "Basically we need internal coins and external coins".

### `warp2/nexus/coins.py` (145 lines)

The coin record (state/nexus/coins.jsonl, append only). Every piece of work one machine did for another is written down with both certificates, the seconds it took and the score the asker gave it on its own data, signed by the doer (I did this) and by the asker (I graded it). Its coins are the graded seconds: seconds taken times the score given, both measured, nothing set. Two kinds, never mixed: - internal coins, for work inside one family: the doer machine is owed them by the asking machine, within the family only — its track record of what it did for the family. They never leave the family and never count as external coins, so the family never pays itself. - external coins, for work between families: the doer's family is owed them by the asker's family.

- **Used by:** warp2/nexus/tests/; the work lane between machines (asking another machine for work) is its coming caller — receipt and sign_as, and the balances internal, external and between, are declared doors until it is built.
- **Uses:** warp2/nexus/family.py (standing_of, signed_bytes, verified), warp2/nexus/control.py (serves), warp2/util.py; stdlib json.
- **User intention:** "we don't have the system pay itself for what it has done for itself ... all within the same family it dose not produce coins and just dose so between nexus families." 00:03: "Basically we need internal coins and external coins". 00:31: "It should be useless be design and incentives to where if they did they would get nothing from it without the work."

### `warp2/nexus/control.py` (42 lines)

Levels of control, by the rules of the nexus layers plan (muse-99): within a family the person's own nexus is in control — his intention is law there — and it directs the nexuses layered above it and the golems below; a nexus higher in the family directs the levels beneath it but never the personal nexus; a golem directs nothing. Across families nobody directs anybody: control does not funnel down past a family's trust boundary. Serving is wider than directing: a family serves itself, and across families a higher layer serves a lower one that asks.

- **Used by:** warp2/nexus/coins.py (serves), warp2/nexus/tests/; the work lane between machines will ask may_direct before it sends work.
- **Uses:** warp2/nexus/levels.py (Standing, PERSONAL).
- **User intention:** "the system recognizes levels of control. The nexuses should be able to layer in levels."

### `warp2/nexus/family.py` (107 lines)

A family is everything one owner key vouches for: the person's own nexus, the nexuses he layers above it, and the golems made from them. The family's name is that key's public half, so a family cannot be claimed — only shown, by a certificate the owner key signed: {machine, its own key, family, level}. FamilyKey makes the owner key once (state/share/keys/family.key, never copied, never shared) and signs certificates; standing_of checks one and gives the standing, or None when it is not what it says. A machine's own certificate is kept in state/share/keys/certificate.json and published beside its key.

- **Used by:** warp2/nexus/{coins,here}.py, warp2/nexus/tests/.
- **Uses:** warp2/nexus/levels.py (Standing, level_named), warp2/util.py (atomic_write_bytes); cryptography (Ed25519); stdlib json.
- **User intention:** "all within the same family it dose not produce coins and just dose so between nexus families."

### `warp2/nexus/here.py` (130 lines)

This machine's own standing, kept every share turn (BUILD_LOG 1159). - It has a certificate of its own key: that is its standing. - It holds its family's owner key: it is the family's personal nexus and certifies itself so. - No machine in the share folder has a certificate yet: it is the first, so it starts the family and is its personal nexus (Andrew's PC, the memory, is the first). - Otherwise it waits to be taken into the family: it publishes what it bloomed as (asks.json) and looks for its certificate in the feeds of machines it trusts. The family's personal nexus takes in every machine Andrew trusted by its key's fingerprint: a machine that bloomed as a nexus as an extension nexus (Layer 1), anything lighter as a golem. Its certificate is put in the personal nexus's own feed, certificates/<machine>.json.

- **Used by:** warp2/work/side/share.py (ShareStep, every share turn).
- **Uses:** warp2/nexus/family.py (FamilyKey, standing_of, keep_certificate, certificate_of), warp2/nexus/levels.py (PERSONAL, EXTENSION, GOLEM, name_of), warp2/share/trust.py (MachineKey, Peers); stdlib json.
- **User intention:** "the system recognizes levels of control. The nexuses should be able to layer in levels."

### `warp2/nexus/levels.py` (58 lines)

The levels a machine can stand at, from the nexus layers plan Andrew approved (muse-99, go in muse-103): a golem (a light warp on a phone or device, not a nexus) below; the personal nexus (Layer 0, the person's own machine, where his intention is law); extension nexuses (Layer 1, bigger machines serving Layer 0 — a home server, the stronger PC); and higher nexuses (Layer 2 and up). Levels are numbers so they can layer as deep as they come; the names are only the first ones.

- **Used by:** warp2/nexus/{family,control,here}.py, warp2/nexus/tests/.
- **Uses:** stdlib dataclasses.
- **User intention:** "the system recognizes levels of control. The nexuses should be able to layer in levels."

## Tests

- `warp2/nexus/tests/__init__.py` - The tests of levels of control, families, and coins between families (BUILD_LOG 1159).
- `warp2/nexus/tests/test_levels_families_and_coins.py` - Levels of control and coins only between families (BUILD_LOG 1159): a certificate shows a machine's family and level, and a changed or self-made one shows nothing; the personal nexus directs its family, a higher nexus only what is beneath it, a golem nothing, and no family directs another; work inside a family makes internal coins, owed by the asking machine to the doing one, that never count outside the family; work between families makes external coins, the graded seconds owed by the asker's family to the doer's; a receipt one machine did not sign, or one written twice, settles nothing; a family that bills a second family of its own gets coins that buy nothing from anyone else, and work the other family does pays a debt down; every external coin is one family's credit and another's debt, so they add up to nothing; and the first machine in a share starts the family as its personal nexus while a second waits until Andrew trusts it, then is taken in as an extension nexus — one family, not two.
