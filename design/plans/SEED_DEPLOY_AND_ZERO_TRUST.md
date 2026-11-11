# Plan: the seed on a second, stronger machine

Written 2026-11-02 by Claude; cut down at 02:39 to what Andrew asked for.

Andrew, 2026-11-02 02:39: "The plan is a lot less complex than any of that. It is simply to make a machine that is going to work in parallel with what we're working with. Something that's stronger than the current paradigm that we're doing and adapt to it. That way we have a starting point, a test dummy of sorts."

## What Thursday needs

1. **The seed blooms on the new machine.** The warp already grows it (state/seed/warp_seed.zip, the whole code tree, re-grown when code changes) and bloom.py already unpacks it, checks every file and fits the hardware.
2. **It fits itself to the stronger hardware.** bloom.py's fit already picks the tier from CPU, RAM, card and disk; the settings that follow from it (how many Eye pairs it holds at once, memory budget, which model sizes it runs) must come from the new machine's own numbers, not this PC's. To check before Thursday: every place a setting was tuned to this 16 GB, 8 GB-card PC reads the fit instead.
3. **It runs on its own, in parallel.** Its own state folder, its own KG and Eye, its own watcher and window (the window keeper opens it there too: it is a nexus).
4. **We can see how it is doing.** Its status and build log readable from here, so the two can be compared: same warp, stronger machine.

## Checklist for the new machine
- Windows, Python 3.11, the warp's packages (torch built for its card, numpy, Pillow, PySide6, pyqtgraph, pytest).
- Ollama and the roster's models, one model at a time (or more, if its memory allows — the fit decides).
- The seed zip and light_eye.pt copied over; bloom; start with WARP2.bat.

## Before Thursday
- Find the settings tuned to this PC and have them read the hardware fit.
- Dry run: bloom the seed into a separate folder on this PC and check it starts and fits.

## Later (not for Thursday)
Signed seeds and keys, signed feeds between machines, and measuring what one machine offers the other before it counts — the zero-trust work. The research for it is kept here so it is ready when it is wanted:
- NIST SP 800-207 explained — https://securityboulevard.com/2025/08/zero-trust-architecture-nist-800-207-explained-principles-components-and-workflow/
- Secure Scuttlebutt (signed append-only feeds) — https://ssbc.github.io/ssb-db
- FLTrust (trust a peer's update by your own clean data) — https://arxiv.org/pdf/2012.13995
Found tonight: the seed's manifest is a checksum, not a signature; the golem relay files carry no identity; `cryptography` is not installed on this PC.
