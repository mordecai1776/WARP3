# WARP3/warp2/tags/dehydrated/design_search.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/design_search.py
#  Used by   : warp2/work/side/keep_kg_small.py, warp2/tags/dehydrated/web_tagger.py,
#              warp2/tags/dehydrated/tests/.
#  Uses      : warp2/tags/dehydrated/{book,segment_writer,segment_reader,web_tagger}.py,
#              warp2/record/kept_file.py; (stdlib) pathlib, time.
#  Description:
#    Searches for better web-tag designs by measuring candidate designs on real
#    lane entries, judged by both byte gain and time taken, and keeping only a
#    design whose read-back is byte-for-byte exact.
#  User intention (Andrew, 2026-11-10 19:50-19:53): "And is there a system to
#    look for better designs for web tags." "Well that needs to be in there.
#    And start it and quit just saying things and doing nothing."
#    (2026-11-11 22:09): "the measure should be judged by time and gain".
# ============================================================================
"""Measured search for better web-tag designs, judged by exactness, gain, and time."""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

DESIGN_FILE = "web_tag_design.json"

CANDIDATE_DESIGNS = (
    {"name": "settled_50", "settled": 50, "near": False},
    {"name": "settled_16", "settled": 16, "near": False},
    {"name": "near_commons", "settled": 50, "near": True},
    {"name": "adaptive_near", "settled": 16, "near": True},
)


def chosen_design(lane_folder) -> dict:
    """Intention: the best measured web-tag design for this lane, or the default `near_commons` design."""
    place = Path(lane_folder) / "dehydrated" / DESIGN_FILE
    kept = read_kept(place, {})
    if isinstance(kept, dict) and isinstance(kept.get("chosen"), dict):
        return dict(kept["chosen"])
    return {"name": "near_commons", "settled": 50, "near": True}


class WebTagDesignSearch:
    """Evaluates candidate web-tag designs by exact read-back, byte gain, and time."""

    def __init__(self, lane_folder) -> None:
        """Intention: the tag lane folder whose entries and chosen design live under `dehydrated/`."""
        self.lane = Path(lane_folder)
        self.place = self.lane / "dehydrated" / DESIGN_FILE

    def sample_lines(self, max_lines: int = 512) -> list[bytes]:
        """Intention: up to `max_lines` raw JSONL lines from the lane or its small segments for benchmarking."""
        lines: list[bytes] = []
        live = self.lane / "tags.jsonl"
        if live.is_file():
            with open(live, "rb") as handle:
                for raw in handle:
                    if raw.strip():
                        lines.append(raw if raw.endswith(b"\n") else raw + b"\n")
                        if len(lines) >= max_lines:
                            return lines
        for seg in sorted((self.lane / "archive").glob("tags-*.jsonl")):
            if seg.is_file():
                with open(seg, "rb") as handle:
                    for raw in handle:
                        if raw.strip():
                            lines.append(raw if raw.endswith(b"\n") else raw + b"\n")
                            if len(lines) >= max_lines:
                                return lines
        from warp2.tags.dehydrated.lane_source import LaneSource
        source = LaneSource(self.lane)
        for seg_name in source.names("tags"):
            for text in source.lines(self.lane / "archive" / seg_name):
                raw = text.encode("utf-8") if isinstance(text, str) else bytes(text)
                lines.append(raw if raw.endswith(b"\n") else raw + b"\n")
                if len(lines) >= max_lines:
                    return lines
        return lines

    @staticmethod
    def evaluate_one(lines: list[bytes], design: dict) -> dict:
        """Intention: measure one design on `lines` — exact read-back, total bytes (segment + book page), and seconds."""
        from warp2.tags.dehydrated.book import Book
        from warp2.tags.dehydrated.segment_reader import SegmentReader
        from warp2.tags.dehydrated.segment_writer import SegmentWriter
        from warp2.tags.dehydrated.web_tagger import WebTagger
        from warp2.tags.dehydrated.whole_lane import WholeLane

        began = time.monotonic()
        book = Book()
        tagger = WebTagger(
            book,
            settled=int(design["settled"] if "settled" in design else 50),
            near=bool(design["near"] if "near" in design else False),
        )
        writer = SegmentWriter(book, form=2, tagger=tagger)
        first_prev = WholeLane._prev(lines[0]) if lines else ""
        for line in lines:
            writer.add(line)
        with tempfile.TemporaryDirectory() as tmp:
            page_bytes = book.write_page(Path(tmp) / "book-0001.json")
        rebuilt = list(SegmentReader(book, bytes(writer.raw), writer.entries, first_prev, 2).lines())
        seconds = max(1e-6, time.monotonic() - began)
        exact = (rebuilt == lines)
        total_bytes = len(writer.raw) + page_bytes
        return {
            "name": str(design["name"]),
            "settled": int(design["settled"] if "settled" in design else 50),
            "near": bool(design["near"] if "near" in design else False),
            "exact": exact,
            "segment_bytes": len(writer.raw),
            "book_bytes": page_bytes,
            "total_bytes": total_bytes,
            "web_tags": len(book.web_tags),
            "seconds": round(seconds, 6),
        }

    def evaluate(self, lines: list[bytes]) -> dict:
        """Intention: compare all candidate designs on `lines` and select the best exact design by gain and time."""
        if not lines:
            default = {"name": "near_commons", "settled": 50, "near": True}
            return {"chosen": default, "designs": [], "lines": 0, "raw_bytes": 0, "gain_bytes": 0}
        raw_bytes = sum(len(line) for line in lines)
        results = [self.evaluate_one(lines, cand) for cand in CANDIDATE_DESIGNS]
        baseline = next((r["total_bytes"] for r in results if r["name"] == "settled_50" and r["exact"]), raw_bytes)
        for row in results:
            gain = (baseline - row["total_bytes"]) if row["exact"] else -raw_bytes
            row["gain_bytes"] = int(gain)
            row["gain_per_second"] = round(gain / max(row["seconds"], 1e-6), 2)
        valid = [r for r in results if r["exact"]]
        best = min(valid, key=lambda r: (r["total_bytes"], r["seconds"])) if valid else results[0]
        chosen = {"name": best["name"], "settled": best["settled"], "near": best["near"]}
        return {
            "chosen": chosen,
            "designs": results,
            "lines": len(lines),
            "raw_bytes": raw_bytes,
            "baseline_bytes": baseline,
            "best_bytes": best["total_bytes"],
            "gain_bytes": int(baseline - best["total_bytes"]),
            "seconds": round(sum(r["seconds"] for r in results), 6),
        }

    def run(self, max_lines: int = 512) -> dict:
        """Intention: sample lines from the lane, evaluate candidate web-tag designs, and persist the winner."""
        lines = self.sample_lines(max_lines=max_lines)
        report = self.evaluate(lines)
        if lines:
            write_kept(self.place, report)
        return report
