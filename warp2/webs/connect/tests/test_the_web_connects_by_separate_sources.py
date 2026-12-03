# WARP3/warp2/webs/connect/tests/test_the_web_connects_by_separate_sources.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/tests/test_the_web_connects_by_separate_sources.py
#  Used by   : pytest.
#  Uses      : warp2/webs/home.py (db), warp2/webs/connect/passes.py,
#              warp2/webs/reader.py (WebReader).
#  Description:
#    The connected web on a small made KG:
#      - a note copied into forty things is one form, and its copies are one
#        source - so it links to nothing just by being copied;
#      - dog and cat held together by six separate things (and each by other
#        things alone) are linked, with six sources behind the link;
#      - a filing label on every thing links to nothing (no list says so);
#      - a running count's values fold into one notion;
#      - a pass carried over many tiny turns ends with the same links as one
#        whole pass;
#      - the webs' reader offers what a focus is connected to, and a webs
#        file with no connected web yet still answers.
#  User intention (Andrew, 2026-11-15 01:43): "number one, is connect the
#    webs"; 01:56: remember what failed before (the copied note passed as
#    many sources, measured 03:20). BUILD_LOG 1654c.
# ============================================================================
"""Intention: the connected web joins notions by separate sources, lifts copies into one form, folds counts."""
from __future__ import annotations

from warp2.webs.connect import passes
from warp2.webs.home import db
from warp2.webs.reader import WebReader

COPIES = 40
TOGETHER = 6
FILLERS = 30
# Intention: dog and cat are each held by other things too, so they are two notions that meet, not one form.
ALONE = 4
RUNS = 4
# Intention: how many words the copied note has, and how many values each run's count went through.
NOTE_WORDS = 6
VALUES = 10
NOTE = [f"phrase:note-part-{k}" for k in range(NOTE_WORDS)] + ["point:depth"]


def _rows() -> list:
    """Intention: the made KG's (thing, tag) rows."""
    rows = []
    for c in range(COPIES):
        rows += [(f"block:{c}", t) for t in NOTE + [f"tag:block_id={c}", "point:web"]]
    for k in range(TOGETHER):
        rows += [(f"thing:pet{k}", t) for t in ("point:dog", "point:cat", f"point:own{k}a", f"point:own{k}b",
                                               "point:web")]
    for k in range(ALONE):
        rows += [(f"thing:dog{k}", t) for t in ("point:dog", f"point:d{k}", "point:web")]
        rows += [(f"thing:cat{k}", t) for t in ("point:cat", f"point:c{k}", "point:web")]
    for k in range(FILLERS):
        rows += [(f"thing:filler{k}", t) for t in (f"point:f{k}a", f"point:f{k}b", f"point:f{k}c", "point:web")]
    for k in range(RUNS):
        rows += [(f"run:{k}", t) for t in [f"tag:passed={v}" for v in range(k * VALUES, (k + 1) * VALUES)] + ["point:web",
                                                                                                    f"point:r{k}"]]
    rows += [("probe:dog", "point:dog"), ("probe:dog", "point:probe"), ("probe:dog", "point:web")]
    return rows


def _made(state) -> None:
    """Intention: the made KG written into a fresh webs database the way the meaning webs write each thing's tags."""
    con = db(state)
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)", _rows())
    con.close()


def _links(state) -> dict:
    """Intention: {(notion, notion): sources} of the finished links, by name."""
    con = db(state)
    try:
        names = dict(con.execute("SELECT id, text FROM name"))
        return {tuple(sorted((names[a], names[b]))): n for a, b, n in
                con.execute("SELECT a, b, support FROM connect_link")}
    finally:
        con.close()


def _form_of(state, text: str) -> int:
    """Intention: the form a tag is in (its notion's number)."""
    con = db(state)
    try:
        return con.execute("SELECT u.unit FROM connect_unit u JOIN name n ON n.id = u.tag WHERE n.text = ?",
                           (text,)).fetchone()[0]
    finally:
        con.close()


def test_a_copied_note_is_one_form_and_one_source(tmp_path):
    _made(tmp_path)
    did = passes.turn(tmp_path)
    assert did["finished"]["sources"] == 1 + TOGETHER + 2 * ALONE + FILLERS + RUNS + 1
    assert len({_form_of(tmp_path, t) for t in NOTE}) == 1
    links = _links(tmp_path)
    assert not [pair for pair in links if any(t in pair for t in NOTE)]


def test_dog_and_cat_are_linked_by_six_separate_sources(tmp_path):
    _made(tmp_path)
    passes.turn(tmp_path)
    assert _links(tmp_path)[("point:cat", "point:dog")] == TOGETHER


def test_a_label_on_everything_links_to_nothing(tmp_path):
    _made(tmp_path)
    passes.turn(tmp_path)
    assert not [pair for pair in _links(tmp_path) if "point:web" in pair]


def test_a_counts_values_are_one_notion(tmp_path):
    _made(tmp_path)
    passes.turn(tmp_path)
    con = db(tmp_path)
    try:
        held = con.execute("SELECT u.df FROM connect_unit u JOIN name n ON n.id = u.tag WHERE n.text = ?",
                           ("tag:passed=#",)).fetchone()
        values = con.execute("SELECT COUNT(*) FROM connect_unit u JOIN name n ON n.id = u.tag "
                             "WHERE n.text LIKE 'tag:passed=%' AND n.text != 'tag:passed=#'").fetchone()[0]
    finally:
        con.close()
    assert held[0] == RUNS * VALUES and values == 0


def test_a_pass_over_many_tiny_turns_ends_as_one_whole_pass(tmp_path):
    whole, bits = tmp_path / "whole", tmp_path / "bits"
    for state in (whole, bits):
        _made(state)
    passes.turn(whole)
    turns = 0
    while True:
        turns += 1
        did = passes.turn(bits, seconds=0.0)
        if "finished" in did:
            break
    assert turns > 2
    assert _links(bits) == _links(whole)


def test_the_reader_offers_what_a_focus_is_connected_to(tmp_path):
    _made(tmp_path)
    reader = WebReader(tmp_path)
    assert reader.offer("probe:dog") == []
    passes.turn(tmp_path)
    offered = reader.offer("probe:dog")
    pets = {subject: via for subject, _w, via in offered if subject.startswith("thing:pet")}
    assert set(pets) == {f"thing:pet{k}" for k in range(TOGETHER)}
    assert set(pets.values()) == {"conn:point:cat"}
    capped = reader.offer("probe:dog", most=2)
    assert len(capped) == 2 and set(capped) <= set(offered)


FILES = 20
STATEMENT = ["phrase:said-in-every-file", "phrase:every-file-said", "phrase:file-said-in"]
# Intention: "gen" is said in many other places too, so it is its own notion, not lifted into the statement's form.
GEN_ELSEWHERE = 30


def test_a_word_said_inside_one_statement_is_part_of_it_not_met_with_it(tmp_path):
    rows = _rows()
    for k in range(FILES):
        rows += [(f"file:{k}", t) for t in STATEMENT + ["point:gen", "point:web"] +
                 [f"point:file{k}w{m}" for m in range(len(STATEMENT) * 2)]]
    for k in range(GEN_ELSEWHERE):
        rows += [(f"thing:gen{k}", t) for t in ("point:gen", f"point:g{k}", "point:web")]
    rows += [("probe:gen", "point:gen"), ("probe:gen", "point:web")]
    con = db(tmp_path)
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)", rows)
    con.close()
    passes.turn(tmp_path)
    con = db(tmp_path)
    try:
        ids = dict(con.execute("SELECT text, id FROM name"))
        form = con.execute("SELECT unit FROM connect_unit WHERE tag = ?", (ids[STATEMENT[0]],)).fetchone()[0]
        gen = con.execute("SELECT unit FROM connect_unit WHERE tag = ?", (ids["point:gen"],)).fetchone()[0]
        a, b = sorted((form, gen))
        support, part = con.execute("SELECT support, part FROM connect_link WHERE a = ? AND b = ?", (a, b)).fetchone()
    finally:
        con.close()
    assert gen != form and support == FILES and part == 1
    assert not [via for _s, _w, via in WebReader(tmp_path).offer("probe:gen") if via.startswith("conn:phrase:")]
