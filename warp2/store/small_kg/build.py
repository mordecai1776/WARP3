# WARP3/warp2/store/small_kg/build.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/build.py
#  Used by   : warp2/store/small_kg/fold.py (the side step that folds new
#              segments in), and run by hand: python -m warp2.store.small_kg.build
#              <state folder>.
#  Uses      : warp2/store/small_kg/{book_tables,name_pages,roles,walk,slow,
#              replay,fact_pages,layout,names,codes,reuse}.py, warp2/store/schema.py
#              (fact_key), warp2/record/evidence.py, warp2/record/stop.py
#              (runtime_dir, for the build's working files); numpy.
#  Description:
#    THE SMALL KG MADE FROM THE RECORD'S SMALL FORM ALONE. Every closed
#    segment the record holds small is walked as numbers (several processes at
#    once, how many by what the machine has free); the entries are replayed
#    into facts by identity; and the pages a question unfolds are written, each
#    part kept by function: the facts by number, the ways to find them (by
#    subject, relation, object, attr, key), which ended and when, how often
#    each was said again, and the pages that find a signature. Nothing is read
#    from any copy of the KG - only the book and the corpus of entries. The
#    build works in a folder of its own and is moved into place only when
#    whole; layout.json, written last, says how far the record is folded in.
#    Progress is said as it goes.
#  User intention (Andrew, 2026-11-15 13:19): "The warp should be running on
#    the compressed KG, the one we've already made." (13:59): "The KG should be
#    the dehydrated tag one. All of its files should be stored through ...
#    compression by function."
# ============================================================================
"""Build the small KG from the record's book and corpus of entries."""
from __future__ import annotations

import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from warp2.equation_book.keep import keep_values
from warp2.store.small_kg import fact_pages
from warp2.store.small_kg.book_tables import forms_of, texts_of, web_tags_of
from warp2.store.small_kg.codes import Codes
from warp2.store.small_kg.layout import CURRENT, LAYOUT, folder, record_home, write_json
from warp2.store.small_kg.name_pages import write_name_pages
from warp2.store.small_kg.names import BookPages, Names, read_json
from warp2.store.small_kg.phase_clock import PhaseClock
from warp2.store.small_kg.replay import key_halves, replay
from warp2.store.small_kg.roles import roles_of
from warp2.store.small_kg.slow import read_slow
from warp2.store.small_kg.walk import compiled, start_worker, walk_job

# Intention: the memory one walking or keeping process is measured to take - how many run is the free memory over it.
WORKER_BYTES = 450 * 2**20


def workers_fit() -> int:
    """Intention: how many processes the build runs at once - every core but two, fewer when memory is short."""
    from warp2.store.small_kg.cache import free_bytes
    return max(1, min((os.cpu_count() or 2) - 2, free_bytes() // WORKER_BYTES))


class Keeper:
    """Intention: many columns kept by function at once in a pool of processes, in order - a column the build in
    use already kept the same (BUILD_LOG 2194, reuse.py) taken from it instead of being kept again."""

    def __init__(self, pool, before=None, made: dict | None = None) -> None:
        """Intention: the pool the columns are kept in, the build in use to take unchanged columns from (None: keep
        every one), and where each kept column's two checksums are noted for this build's own index."""
        self.pool = pool
        self.before = before
        self.made = made if made is not None else {}

    def __call__(self, columns: list) -> list:
        """Intention: each column kept by function (keep_values), or taken whole when unchanged, in the order given."""
        from warp2.store.small_kg.reuse import kept_hash, raw_hash
        raws = [raw_hash(column) for column in columns]
        out = [self.before.kept(raw) if self.before is not None else None for raw in raws]
        missing = [at for at, kept in enumerate(out) if kept is None]
        if missing:
            fresh = self.pool.map(keep_values, [columns[at] for at in missing], chunksize=max(1, len(missing) // 32))
            for at, kept in zip(missing, fresh):
                out[at] = kept
        for raw, kept in zip(raws, out):
            self.made[kept_hash(kept)] = raw
        return out


def _text_of(code: int, texts: list, extras: list):
    """Intention: a code's text during the build (book texts in memory, extras so far)."""
    kind = Codes.kind(code)
    if kind == "nothing":
        return None
    if kind == "time":
        return Codes.time_text(code)
    return texts[Codes.number(code)] if kind == "book" else extras[Codes.number(code)]


def build(state_dir, say=print, workers: int | None = None) -> dict:
    """Intention: the small KG built for the store under `state_dir` and moved into place; what it came to."""
    from warp2.record.evidence import Evidence
    from warp2.record.stop import runtime_dir
    from warp2.store.schema import fact_key
    from warp2.store.store import store_home
    from warp2.store.small_kg.reuse import KeptBefore, KeptIndex, index_path
    began = time.time()
    # Intention (Grok 721): each phase's seconds, written beside built_in_seconds.
    clock = PhaseClock()
    store = store_home(Path(state_dir))
    home = record_home(store)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = folder(store) / f"build-{stamp}"
    work = runtime_dir() / "small_kg_build"
    for place in (out, work):
        if place.exists():
            shutil.rmtree(place)
        place.mkdir(parents=True)
    tell = lambda text: say(f"{time.time() - began:7.1f}s {text}")
    # Intention (BUILD_LOG 2194): the build in use, to take the columns it already kept; what this build keeps.
    before, columns_kept = KeptBefore.of(store, tell), {}
    done = read_json(home / "done.json")
    names = sorted(done)
    pages = BookPages(home)
    tell(f"record: {len(names)} segments held small, {sum(done[n]['entries'] for n in names):,} entries; "
         f"book {pages.total:,} signatures")
    forms = forms_of(pages)
    tables = web_tags_of(pages)
    np.savez(work / "tables.npz", **tables)
    tell(f"book: {len(forms)} web forms, {len(tables['web_forms']):,} web tags")
    texts, marks = texts_of(pages, tell)
    roles = [roles_of(form) for form in forms]
    wanted = {where[1] for role in roles for where in role.values() if isinstance(where, tuple) and where[0] == "text"}
    found = {text: at for at, text in enumerate(texts) if text in wanted}
    extras: list = []
    constants = {}
    for text in wanted:
        if text in found:
            constants[text] = Codes.book(found[text])
        else:
            constants[text] = Codes.extra(len(extras))
            extras.append(text)
    forms_done = compiled(roles, constants)
    clock.mark("book")
    many = workers or workers_fit()
    tell(f"working with {many} processes")
    with ProcessPoolExecutor(many) as pool:
        keep = Keeper(pool, before, columns_kept)
        write_name_pages(out, texts, marks, keep, tell)
        del marks
    clock.mark("name_pages")
    write_json(out / "extras.json", extras)
    with ProcessPoolExecutor(many, initializer=start_worker, initargs=(str(work / "tables.npz"), forms_done)) as pool:
        jobs = [{"name": n, "home": str(home), "small": done[n]["small"], "entries": done[n]["entries"],
                 "out": str(work / f"{n}.npz")} for n in names]
        slow_in = []
        for count, said in enumerate(pool.map(walk_job, jobs), 1):
            if said["slow"]:
                slow_in.append(said["name"])
            if count % 10 == 0 or count == len(jobs):
                tell(f"walked {count} of {len(jobs)} segments")
    del tables
    clock.mark("walk")
    if slow_in:
        evidence = Evidence(store / "evidence")
        reader = Names(home, out)
        reader.extras = extras
        reader._extra_at = {text: at for at, text in enumerate(extras)}

        def code_of(text):
            """Intention: a text's code - the book's number when it holds it, else a new extra name."""
            got = reader.code(text)
            return got if got is not None else reader.extra_code(str(text))
        for name in slow_in:
            columns = dict(np.load(work / f"{name}.npz"))
            facts_found = read_slow(columns, texts, forms, evidence, code_of)
            np.savez_compressed(work / f"{name}.npz", **columns)
            tell(f"{name}: {facts_found} entries read the whole way")
        extras = reader.extras
        write_json(out / "extras.json", extras)
    clock.mark("slow")
    # -- replay --------------------------------------------------------------
    kinds, first_ids, second_ids, sizes, last_seq = [], [], [], [], -1
    for at, name in enumerate(names):
        with np.load(work / f"{name}.npz") as columns:
            kinds.append(columns["kind"].astype(np.int8))
            a, b = _entry_keys(columns, texts, extras, fact_key)
            first_ids.append(a)
            second_ids.append(b)
            sizes.append(len(columns["kind"]))
            if len(columns["seq"]):
                last_seq = int(columns["seq"][-1])
        if at % 20 == 0:
            tell(f"keys worked out through {name}")
    kinds, first_ids, second_ids = np.concatenate(kinds), np.concatenate(first_ids), np.concatenate(second_ids)
    offsets = np.concatenate([[0], np.cumsum(sizes)]).astype(np.int64)
    clock.mark("keys")
    played = replay(kinds, first_ids, second_ids, tell)
    clock.mark("replay")
    del kinds
    made = played["made"]
    total = len(made)
    tell(f"facts: {total:,}; ended {len(played['ended_fact']):,}; repeats {len(played['repeated']):,}")
    # -- the facts' parts, in fact order, as columns on disk -----------------
    parts = {name: np.lib.format.open_memmap(work / f"col_{name}.npy", mode="w+", dtype=np.int64, shape=(total,))
             for name in fact_pages.ROW_COLUMNS}
    source = {"valid_from": "at"}
    ended_to = np.zeros(len(played["ended_fact"]), dtype=np.int64)
    ended_why = np.zeros(len(played["ended_fact"]), dtype=np.int64)
    rep = played["repeated"]
    rep_count, rep_first, rep_last = (np.zeros(len(rep), dtype=np.int64) for _ in range(3))
    for at, name in enumerate(names):
        lo, hi = offsets[at], offsets[at + 1]
        with np.load(work / f"{name}.npz") as columns:
            mine = made[(made >= lo) & (made < hi)]
            place = np.searchsorted(made, lo)
            for part in fact_pages.ROW_COLUMNS:
                parts[part][place:place + len(mine)] = columns[source.get(part, part)][mine - lo]
            ends = (played["ended_by"] >= lo) & (played["ended_by"] < hi)
            ended_to[ends] = columns["at"][played["ended_by"][ends] - lo]
            ended_why[ends] = columns["why"][played["ended_by"][ends] - lo]
            reps = (rep >= lo) & (rep < hi)
            for target, column in ((rep_count, "at"), (rep_first, "first"), (rep_last, "last")):
                target[reps] = columns[column][rep[reps] - lo]
        if at % 20 == 0:
            tell(f"facts gathered through {name}")
    for part in parts.values():
        part.flush()
    clock.mark("gather")
    with ProcessPoolExecutor(many) as pool:
        keep = Keeper(pool, before, columns_kept)
        row_pages = fact_pages.write_rows(out, parts, keep, tell)
        ways = {name: fact_pages.write_way(out, name, parts, keep, tell) for name in fact_pages.WAYS}
        endings = fact_pages.write_endings(out, played["ended_fact"], ended_to, ended_why, keep, tell)
        counts = np.asarray([int(_text_of(code, texts, extras) or 0) for code in rep_count.tolist()], dtype=np.int64)
        repeats = fact_pages.write_repeats(out, first_ids[rep], second_ids[rep], counts, rep_first, rep_last, keep,
                                           tell)
        keys = fact_pages.write_keys(out, first_ids[made], second_ids[made], keep, tell)
    clock.mark("pages")
    layout = {"through": names[-1] if names else "", "last_seq": last_seq, "entries": int(offsets[-1]),
              "facts": total, "ended": int(len(played["ended_fact"])), "row_page": fact_pages.ROW_PAGE,
              "sorted_page": fact_pages.SORTED_PAGE, "row_columns": list(fact_pages.ROW_COLUMNS),
              "row_pages": row_pages, "ways": ways, "endings": endings, "repeats": repeats, "keys": keys,
              "signatures": len(texts), "extras": len(extras), "built_in_seconds": round(time.time() - began, 1),
              "phases": clock.phases,
              "reused": before.taken if before is not None else 0, "columns": len(columns_kept)}
    # Intention: the working columns let go before their folder is taken away (Windows keeps an open file).
    del parts
    import gc
    gc.collect()
    write_json(out / LAYOUT, layout)
    if before is not None:
        before.close()
    # Intention: this build's own index, so the next build takes from it without unfolding anything.
    try:
        KeptIndex.of_new_build(out, columns_kept).save(index_path(out.name))
    except OSError as error:
        tell(f"reuse: the index of {out.name} was not written ({error}); the next build makes it from the packs")
    tell(f"reuse: {layout['reused']:,} columns taken unchanged from the build before")
    write_json(folder(store) / CURRENT, {"build": out.name, "at": stamp})
    # Intention: the builds before this one let go - each is only the record folded in once; a build a reader still
    # has open stays until the next build tries again (Windows will not remove an open file).
    for old in folder(store).glob("build-*"):
        if old != out and old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    clock.mark("finish")
    tell("phases: " + ", ".join(f"{k} {v:.0f}s" for k, v in clock.phases.items()))
    tell(f"small KG built: {total:,} facts through {layout['through']} (order number {last_seq:,})")
    return layout


def _entry_keys(columns: dict, texts: list, extras: list, fact_key) -> tuple:
    """Intention: each entry's fact as the two halves of its key - the key signed on when it is, else worked out from
    the fact's parts as the store works it out; (0, 0) for an entry that is no fact."""
    first = np.zeros(len(columns["kind"]), dtype=np.int64)
    second = np.zeros(len(columns["kind"]), dtype=np.int64)
    parts = [columns[name].tolist() for name in ("subject", "relation", "object", "attr", "value", "key", "known")]
    for index in np.nonzero((columns["kind"] >= 1) & (columns["kind"] <= 3))[0].tolist():
        s, r, o, a, v, k, known = (part[index] for part in parts)
        if k:
            key = _text_of(k, texts, extras)
        elif known:
            key = fact_key(_text_of(s, texts, extras), _text_of(r, texts, extras), _text_of(o, texts, extras),
                           _text_of(a, texts, extras), _text_of(v, texts, extras))
        else:
            continue
        first[index], second[index] = key_halves(key)
    return first, second


def main(argv: list) -> int:
    """Intention: build the small KG for the state folder given (the working folder's state/ when none is)."""
    state = Path(argv[1]) if len(argv) > 1 else Path.cwd() / "state"
    build(state, say=lambda text: print(text, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
