# WARP3/warp2/seed/start.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/start.py
#  Used by   : START_FROM_SEED.bat (beside the seed; this runs from inside the
#              zip before anything is unpacked), warp2/seed/tests/
#              test_three_ways_to_start_from_a_seed.py.
#  Uses      : warp2/seed/{card,parts,ways,bloom}.py, warp2/util.py
#              (sha256_hex, now_iso), warp2/record/kept_file.py; stdlib
#              argparse, json, zipfile, pathlib.
#  Description:
#    A WARP STARTED FROM A SEED, ONE OF THREE WAYS (ways.py), in order:
#      1. check  - every file against the seed's manifest; the card's
#                  signature against its maker's key and this seed. A seed
#                  that fails is not unpacked at all.
#      2. choose - the parts the way takes (the core and what it needs come
#                  always).
#      3. unpack - only those parts' files, only inside the folder chosen.
#      4. fit    - the machine sized up and the plan recorded, as every bloom
#                  does (bloom.py: probe, fit, record, spawn).
#      5. tie    - what the way ties (only "build on" ties anything).
#      5b. plant - the whole Eye and the whole public KG carried beside the
#                  zip, each file checked against the maker's signature, put
#                  in the new warp (warp2/seed/carried.py, BUILD_LOG 2243).
#      6. record - state/seed/start.json: the way, the name given, where it
#                  came from, the family line, the parts taken. The warp's own
#                  seeds carry this line on (card.line_of).
#    `--ask` asks the person each choice in plain words, so the .bat needs
#    nothing else; `--list` shows the seed's maker and parts without
#    starting.
#  User intention (Andrew, 2026-11-09 01:40): "an adaptive system that can
#    accommodate a person just wanting to start their own, a person wanting to
#    build off of something else, or a person wanting to build something
#    different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)
# ============================================================================
"""Start a warp from a seed: check it, take the parts the way calls for, unpack, fit, tie, record."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from warp2.seed.card import card_checks, read_card
from warp2.seed.parts import CORE, Parts
from warp2.seed.ways import WAYS


class Refused(ValueError):
    """Intention: a start that must not go on, and why, in plain words."""


class SeedFile:
    """An opened seed: its manifest checked file by file, and its card."""

    def __init__(self, path) -> None:
        """Intention: the zip, read whole once; nothing in it is trusted until checked."""
        self.path = Path(path)
        if not self.path.is_file():
            raise Refused(f"there is no seed at {self.path}")
        with zipfile.ZipFile(self.path) as zf:
            names = set(zf.namelist())
            if "seed_manifest.json" not in names:
                raise Refused("the seed has no manifest")
            self.manifest = json.loads(zf.read("seed_manifest.json").decode("utf-8"))
            self.card = read_card(zf)
            self.files = {}
            for rel in (self.manifest.get("files") or {}):
                if rel not in names:
                    raise Refused(f"the seed is missing {rel}")
                self.files[rel] = zf.read(rel)

    def check(self) -> str:
        """Intention: the manifest's own hash, and every file's, checked; the card checked when there is one."""
        from warp2.util import sha256_hex
        listed = self.manifest.get("files") or {}
        if sha256_hex(json.dumps(listed, sort_keys=True).encode("utf-8")) != self.manifest.get("manifest_sha256"):
            raise Refused("the seed's manifest does not match its own hash")
        for rel, want in listed.items():
            if sha256_hex(self.files[rel]) != want:
                raise Refused(f"{rel} is not the file the manifest lists")
        if self.card:
            why = card_checks(self.card, self.manifest["manifest_sha256"])
            if why:
                raise Refused(why)
        return self.manifest["manifest_sha256"]

    def maker(self) -> dict:
        """Intention: who made the seed, as its card says; {} for a seed with no card."""
        return dict(self.card.get("maker") or {})


class Start:
    """One start: a checked seed, a way, the parts, a place."""

    def __init__(self, seed, target, way: str, chosen=(), name: str = "", fingerprint_said: str = "",
                 share_folder: str = "") -> None:
        """Intention: everything the person chose; nothing done yet."""
        if way not in WAYS:
            raise Refused(f"no such way to start: {way} (the ways are {', '.join(WAYS)})")
        self.seed = SeedFile(seed)
        self.target = Path(target).resolve()
        self.state = self.target / "state"
        self.way = WAYS[way]
        self.chosen = [c for c in chosen if c]
        self.name = str(name or self.target.name)
        self.fingerprint_said = fingerprint_said
        self.share_folder = share_folder

    def run(self) -> dict:
        """Intention: check, choose, unpack, fit, tie, record - in that order; a refusal unpacks nothing."""
        manifest = self.seed.check()
        parts = Parts(self.seed.files)
        try:
            taken = self.way.parts(parts, self.chosen)
        except ValueError as exc:
            raise Refused(str(exc)) from exc
        files = parts.files_of(taken)
        if self.way.name == "build_on" and not self.seed.maker().get("key"):
            raise Refused("this seed has no maker on its card, so there is nothing to build on")
        self._unpack(files)
        fitted = self._fit()
        card = dict(self.seed.card)
        if self.share_folder:
            card["share"] = {"folder": self.share_folder}
        try:
            tied = self.way.tie(self.target, self.state, card, self.fingerprint_said)
        except ValueError as exc:
            raise Refused(f"unpacked and fitted, but not tied: {exc}") from exc
        planted = self._plant()
        record = self._record(manifest, taken)
        return {"started": True, "way": self.way.name, "name": self.name, "where": str(self.target),
                "parts": taken, "files": len(files), "tier": fitted.get("tier", ""), "tied": tied,
                "planted": planted, "line": record["line"]}

    def _plant(self) -> dict:
        """Intention (Andrew, 2026-11-25: "It should have the current eye and the public kg"; BUILD_LOG 2243): the
        whole Eye and the whole public KG the seed folder carries, checked against the maker's signature and put in
        the new warp. A seed folder that carries none is said; one whose carried files are not what the maker signed
        refuses the start (the code is in place by then, and says so)."""
        from warp2.seed.carried import Carried
        carried = Carried(self.seed.path.parent)
        if not carried.record:
            return {"planted": False, "why": "the seed folder carries no Eye or public KG"}
        try:
            return dict(carried.plant(self.target, self.state, self.seed.maker(), self.way.name), planted=True)
        except ValueError as exc:
            raise Refused(f"unpacked, fitted and tied, but the Eye and public KG were not put in: {exc}") from exc

    def _unpack(self, files: list) -> None:
        """Intention: only the chosen files, and only inside the target - a path that leaves it refuses the start."""
        for rel in files:
            dest = (self.target / rel).resolve()
            if self.target not in dest.parents:
                raise Refused(f"unsafe path in the seed: {rel}")
        for rel in files:
            dest = self.target / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(self.seed.files[rel])

    def _fit(self) -> dict:
        """Intention: the machine sized up and the plan recorded, as every bloom does."""
        from warp2.seed import bloom
        profile = bloom.probe_hardware(self.target)
        plan = bloom.fit_hardware(profile)
        bloom.record_bloom(self.state, profile, plan)
        bloom.spawn_instance(self.target, self.state, profile, plan)
        return plan

    def _record(self, manifest: str, taken: list) -> dict:
        """Intention: state/seed/start.json - the way, the name, where it came from, the family line, the parts."""
        from warp2.record.kept_file import write_kept
        from warp2.util import now_iso
        maker = self.seed.maker()
        record = {"way": self.way.name, "name": self.name, "started_at": now_iso(), "parts": taken,
                  "from": {"machine": maker.get("machine", ""), "fingerprint": maker.get("fingerprint", ""),
                           "manifest_sha256": manifest, "grown_at": self.seed.card.get("grown_at", "")},
                  "line": list(self.seed.card.get("line") or [])}
        write_kept(self.state / "seed" / "start.json", record, indent=1)
        return record


def listing(seed) -> str:
    """Intention: the seed's maker, its family line and its parts with what each needs, in plain words."""
    opened = SeedFile(seed)
    maker = opened.maker()
    parts = Parts(opened.files)
    needs = parts.needs()
    lines = [f"Seed made by: {maker.get('machine', 'no one (no card)')}",
             f"Maker's fingerprint: {maker.get('fingerprint', '-')}",
             f"Family line: {len(opened.card.get('line') or [])} warp(s) before the maker",
             f"The core always comes, with: {', '.join(p for p in parts.closed([]) if p != CORE) or 'nothing else'}",
             "Parts you can choose (and what each needs):"]
    for name in parts.names():
        if name != CORE:
            lines.append(f"  {name}" + (f"  (needs {', '.join(sorted(needs[name]))})" if needs[name] else ""))
    return "\n".join(lines)


def _asked(seed) -> dict:
    """Intention: each choice asked in plain words, with what it means."""
    print(listing(seed))
    print()
    for i, way in enumerate(WAYS.values(), 1):
        print(f"  {i}. {way.said}")
    pick = input("Which way (1, 2 or 3)? ").strip()
    way = list(WAYS)[int(pick) - 1] if pick in ("1", "2", "3") else "own"
    said = {"way": way, "to": input("Where should the new warp go (a folder)? ").strip() or "WARP3_new",
            "name": input("A name for it (Enter for the folder's name): ").strip()}
    if way == "build_on":
        maker = SeedFile(seed).maker()
        print(f"The seed says its maker's fingerprint is {maker.get('fingerprint', '-')}.")
        said["fingerprint"] = input("Type the fingerprint shown on the maker's machine to trust it: ").strip()
        folder = str((SeedFile(seed).card.get("share") or {}).get("folder", ""))
        said["share"] = input(f"Where is the maker's share folder on this machine (Enter for {folder}): ").strip()
    if way == "different":
        said["parts"] = input("Which parts (names, with commas; Enter for the core only): ").strip()
    return said


def main(argv=None) -> int:
    """Intention: the .bat's door - asks, or takes its choices as arguments; says what was done or why not."""
    import argparse
    parser = argparse.ArgumentParser(description="Start a warp from a seed.")
    parser.add_argument("--seed", required=True)
    parser.add_argument("--to", default="")
    parser.add_argument("--way", default="own", choices=list(WAYS))
    parser.add_argument("--parts", default="")
    parser.add_argument("--name", default="")
    parser.add_argument("--fingerprint", default="")
    parser.add_argument("--share", default="")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--ask", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.list:
            print(listing(args.seed))
            return 0
        said = _asked(args.seed) if args.ask else {"way": args.way, "to": args.to or "WARP3_new", "name": args.name,
                                                    "fingerprint": args.fingerprint, "share": args.share,
                                                    "parts": args.parts}
        got = Start(args.seed, said["to"], said["way"], chosen=str(said.get("parts", "")).replace(" ", "").split(","),
                    name=said.get("name", ""), fingerprint_said=said.get("fingerprint", ""),
                    share_folder=said.get("share", "")).run()
    except Refused as exc:
        print(f"Not started: {exc}")
        return 1
    print(json.dumps(got, indent=1))
    print(f"Started '{got['name']}' in {got['where']} ({got['way']}). Run RUN_TESTS.bat there, then WARP3.bat.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
