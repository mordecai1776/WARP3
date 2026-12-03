# WARP3/warp2/tags/dehydrated/small_to_deep.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/small_to_deep.py
#  Used by   : warp2/work/side/keep_kg_small.py (each turn, after the record's
#              segments are kept in the KG's corpus; free_small, 1653c);
#              warp2/corpus/tests/.
#  Uses      : warp2/corpus/convert/kg.py (kg_parts);
#              warp2/corpus/varint.py (pack); warp2/tags/dehydrated/
#              warp2/record/kept_file.py (read_kept); (stdlib) pathlib.
#  Description:
#    THE CORPUS IS THE ONLY SMALL FORM OF THE RECORD IN THE WARP. A segment
#    of the record whose anchor in the KG's corpus gives back the very bytes
#    of its own small file (entries-NNNN.bin) has that file taken out of the
#    record's folder (the warp reads it from the corpus from then on -
#    small_bytes.py). 1653c (Andrew 2026-11-15 00:56: "if we have the old
#    files ... in exact forms we can free up at least disk space removing the
#    originals"): with no copy to deep storage - it is on the same disk, and
#    the corpus gives back the very bytes; `free_small` takes out of deep
#    storage the small files sent there before, each once the corpus gives
#    it back the same.
#  User intention (Andrew, 2026-11-12 09:38): "The small form of the kg should
#    be the only thing there"; 2026-11-13 20:35: "everything needs to be in
#    and run from a fully dehydrated form." BUILD_LOG 1622c.
# ============================================================================
"""The record's small files taken out once the KG's corpus gives each back the same, and out of deep storage too."""
from __future__ import annotations

from warp2.equation_book import kept_files

from pathlib import Path

FOLDER = "kg_small_segments"


def send_small(record_home, deep_folder) -> dict:
    """Intention: {"sent", "left", "why"} - every small file held the same in the corpus taken out of the record's
    folder (1653c: with no copy - the corpus gives back its very bytes)."""
    from warp2.corpus.convert.kg import kg_parts
    from warp2.corpus.varint import pack
    from warp2.record.kept_file import read_kept
    record_home = Path(record_home)
    record = read_kept(record_home / "done.json", dict)
    parts = kg_parts(record_home)
    waiting = [record_home / kept["small"] for kept in record.values()
               if (record_home / kept["small"]).exists() and parts.holds(kept["small"])]
    done = {"sent": 0, "left": len(waiting), "why": ""}
    if not waiting:
        return done
    for path in waiting:
        if pack(parts.read(path.name)) != kept_files.read(path):
            return {**done, "why": f"{path.name} does not come back from the corpus the same; it stays"}
        # Intention (1653c; Andrew 2026-11-15 00:56): the corpus gives back its very bytes, so it is taken out of the
        # record's folder with no copy - deep storage is on the same disk, a copy there frees nothing.
        try:
            path.unlink()
        except OSError as err:
            return {**done, "why": f"{path.name} could not be taken out of the record's folder ({type(err).__name__})"}
        done["sent"] += 1
        done["left"] -= 1
    return done


def free_small(record_home, deep_folder) -> dict:
    """Intention (1653c; Andrew 2026-11-15 00:56: "if we have the old files ... in exact forms we can free up at least
    disk space removing the originals"): {"removed", "bytes", "why"} - the small files sent to deep storage before,
    each taken out of it once the corpus gives back its very bytes; one that does not stays."""
    from warp2.corpus.convert.kg import kg_parts
    from warp2.corpus.varint import pack
    done = {"removed": 0, "bytes": 0, "why": ""}
    home = Path(deep_folder) / FOLDER if deep_folder is not None else None
    if home is None or not home.is_dir():
        return {**done, "why": "nothing in deep storage"}
    parts = kg_parts(Path(record_home))
    for path in sorted(home.glob("*.bin")):
        if not parts.holds(path.name) or pack(parts.read(path.name)) != kept_files.read(path):
            done["why"] = f"{path.name} does not come back from the corpus the same; it stays"
            continue
        size = path.stat().st_size
        path.unlink()
        done["removed"] += 1
        done["bytes"] += size
    return done
