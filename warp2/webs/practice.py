# WARP3/warp2/webs/practice.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/practice.py
#  Used by   : warp2/webs/builder.py (turn — the "practice" part),
#              warp2/work/loop.py (Loop.tags_helped — PracticeUse.credit),
#              warp2/webs/tests/test_the_practice_web.py.
#  Uses      : warp2/webs/practice_sources.py (AndrewsWords, BuildRecord,
#              TreeRules, Neighbours), warp2/webs/home.py (db, folder, tick),
#              warp2/webs/arbiter.py (offer_fact — the one door into the base;
#              apart_set — what the oracle set apart), warp2/webs/proof.py
#              (GIVEN); (stdlib) json, time, pathlib.
#  Description:
#    The practice web: one web per code file, named practice:<file>, holding
#    the file and the practices on it — Andrew's design words that guard it,
#    builds on it that were undone (do not repeat) or proven by a test that
#    failed on the old code, and the tree's own header rule. Each practice's
#    member strength is its temperature on that file. A model handed the file
#    (or a part of it, "file.py::name") is handed these through the context
#    slice the webs already feed (warp2/webs/reader.py), and how its work goes
#    is already counted per web (warp2/webs/order.py), so a practice web that
#    does not help is read less.
#    Each turn: the sources are read again only when the build log or the
#    design test changed; a practice no longer found is closed with the date
#    (never deleted); the base gets as many new practices as it already holds
#    plus one, so the first turn is small and the work grows with the record;
#    only practices already in the base are members of a web.
#    (2026-11-02, BUILD_LOG 1076) Three more things, and the web joined to
#    the rest:
#      * neighbours — a file's web also holds the practices of the files its
#        header says it uses or is used by, each shared over how many such
#        neighbours there are (one step only; two was worse in the research);
#      * use — each practice keeps its own pass record from the work it was
#        handed to (PracticeUse, logged so it can be rebuilt); a recorded
#        practice's strength moves from its record temperature toward how it
#        did, as its uses grow; his words and the tree rule are given and
#        never voted down;
#      * joined — what the oracle set apart is never put back; how many
#        members each practice web shares with every other web is counted in
#        web_cross, as the old webs' crossings are.
#  User intention (Andrew, 2026-11-02): "we need to figure out a way for the
#    best practice for a code part in the warp to be obvious to models. Maybe
#    we should make it a system or web in the kg." (design/research/PRACTICE_WEB.md)
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.webs.home import db, folder, tick

PRACTICE = "practice"
# Intention: the order new practices enter the base — his words first, then the tree's rule, then the record.
FIRST = {"andrew": 0, "tree": 1, "undone": 2, "proven": 3}


class PracticeBook:
    """The practices as last found, in the webs' own database: table practice and table practice_on.

    Intention: kept beside the webs (warp2/webs/home.py), not in the base,
    so the base holds only what was offered through the arbiter.
    """

    TABLES = (
        "CREATE TABLE IF NOT EXISTS practice (id TEXT PRIMARY KEY, kind TEXT, says TEXT, example TEXT, "
        "evidence TEXT, level INTEGER, origin TEXT, written INTEGER, closed TEXT)",
        "CREATE TABLE IF NOT EXISTS practice_on (practice TEXT, file TEXT, strength REAL, "
        "PRIMARY KEY (practice, file))",
        # Intention (BUILD_LOG 1076): the files next to each file, from the headers.
        "CREATE TABLE IF NOT EXISTS practice_near (file TEXT, near TEXT, PRIMARY KEY (file, near))",
        # Intention (BUILD_LOG 1076): each practice's own pass record, from the work it was handed to.
        "CREATE TABLE IF NOT EXISTS practice_use (practice TEXT PRIMARY KEY, got REAL, n REAL)",
    )

    def __init__(self, con) -> None:
        """Intention: an open connection to the webs database; the tables made if missing."""
        self.con = con
        for line in self.TABLES:
            con.execute(line)

    def keep(self, found: list, near: dict | None = None) -> dict:
        """Intention: the found practices and the files' neighbours put in; a known practice keeps whether it was
        written; one not found is closed."""
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        ids = {p.pid for p in found}
        closed = [pid for (pid,) in self.con.execute("SELECT id FROM practice WHERE closed IS NULL")
                  if pid not in ids]
        for pid in closed:
            self.con.execute("UPDATE practice SET closed = ? WHERE id = ?", (now, pid))
        self.con.execute("DELETE FROM practice_on")
        for p in found:
            row = self.con.execute("SELECT written FROM practice WHERE id = ?", (p.pid,)).fetchone()
            written = int(row[0]) if row else 0
            self.con.execute("INSERT OR REPLACE INTO practice VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                             (p.pid, p.kind, p.says, p.example, p.evidence, p.level, p.origin, written))
            self.con.executemany("INSERT OR REPLACE INTO practice_on VALUES (?, ?, ?)",
                                 [(p.pid, f, float(s)) for f, s in p.on.items()])
        if near is not None:
            self.con.execute("DELETE FROM practice_near")
            self.con.executemany("INSERT OR REPLACE INTO practice_near VALUES (?, ?)",
                                 [(f, n) for f, ns in near.items() for n in ns])
        return {"found": len(found), "closed": closed}

    def unwritten(self) -> list:
        """Intention: open practices not yet in the base, in the order they should enter it."""
        rows = self.con.execute("SELECT id, kind, says, example, evidence, level, origin FROM practice "
                                "WHERE closed IS NULL AND written = 0").fetchall()
        return sorted(rows, key=lambda r: (FIRST.get(r[1], len(FIRST)), -_number(r[0]), r[0]))

    def written_count(self) -> int:
        """Intention: how many practices the base already holds."""
        return int(self.con.execute("SELECT COUNT(*) FROM practice WHERE written = 1").fetchone()[0])

    def mark_written(self, pid: str) -> None:
        """Intention: this practice is in the base now."""
        self.con.execute("UPDATE practice SET written = 1 WHERE id = ?", (pid,))

    def on_files(self) -> dict:
        """Intention: {file: [(practice, strength, kind, origin)]} for open practices already in the base."""
        out: dict = {}
        for pid, f, s, kind, origin in self.con.execute(
                "SELECT o.practice, o.file, o.strength, p.kind, p.origin FROM practice_on o "
                "JOIN practice p ON p.id = o.practice WHERE p.closed IS NULL AND p.written = 1"):
            out.setdefault(f, []).append((pid, float(s), kind, origin))
        return out

    def near(self) -> dict:
        """Intention: {file: set of files next to it} as last read from the headers."""
        out: dict = {}
        for f, n in self.con.execute("SELECT file, near FROM practice_near"):
            out.setdefault(f, set()).add(n)
        return out

    def uses(self) -> dict:
        """Intention: {practice: (got, n)} — each practice's own pass record."""
        return {pid: (float(got), float(n)) for pid, got, n in self.con.execute("SELECT practice, got, n FROM practice_use")}


def _number(pid: str) -> int:
    """Intention: the build number in a build practice's id (newest first among builds); 0 for the others."""
    for part in str(pid).split(":"):
        if part.isdigit():
            return int(part)
    return 0


class SourceStamp:
    """Whether the build log or the design test changed since the sources were last read.

    Intention: the log is about 4 MB on OneDrive; reading it is the slow
    part, so it is read again only when its size or time moved.
    """

    FILES = ("docs/BUILD_LOG.md", "design/tests/test_andrews_design.py")

    def __init__(self, root: Path, con) -> None:
        """Intention: the tree and the webs database (its meta table keeps the last stamp)."""
        self.root = Path(root)
        self.con = con

    def now(self) -> str:
        """Intention: each source's size and change time, as one string."""
        out = []
        for rel in self.FILES:
            try:
                stat = (self.root / rel).stat()
                out.append(f"{rel}:{stat.st_size}:{stat.st_mtime_ns}")
            except OSError:
                out.append(f"{rel}:-")
        return "|".join(out)

    def changed(self) -> bool:
        """Intention: whether the sources differ from the last time they were read."""
        row = self.con.execute("SELECT value FROM meta WHERE name = 'practice_stamp'").fetchone()
        return (row[0] if row else "") != self.now()

    def keep(self) -> None:
        """Intention: the sources as read now."""
        self.con.execute("INSERT OR REPLACE INTO meta VALUES ('practice_stamp', ?)", (self.now(),))


class PracticeFacts:
    """Practices into the base through the arbiter, a growing number each turn.

    Intention: every fact enters through warp2/webs/arbiter.py offer_fact,
    the webs' one door, under the practice's own proof level (his words are
    stated; the record is proven), so the base grades them as it grades
    everything.
    """

    def __init__(self, state_dir, store, book: PracticeBook, con) -> None:
        """Intention: where the webs live, the base, the book, and the book's connection (committed per practice)."""
        self.state_dir = state_dir
        self.store = store
        self.book = book
        self.con = con

    def write(self) -> dict:
        """Intention: as many unwritten practices as the base holds already, plus one; how many went in."""
        from warp2.webs import arbiter
        room = self.book.written_count() + 1
        went = refused = 0
        for pid, kind, says, example, evidence, level, origin in self.book.unwritten()[:room]:
            facts = [{"subject": pid, "relation": "has", "attr": "kind", "value": PRACTICE},
                     {"subject": pid, "relation": "has", "attr": "practice_kind", "value": kind},
                     {"subject": pid, "relation": "has", "attr": "says", "value": says},
                     {"subject": pid, "relation": "has", "attr": "evidence", "value": evidence},
                     {"subject": pid, "relation": "has", "attr": "origin", "value": origin}]
            if example:
                facts.append({"subject": pid, "relation": "has", "attr": "example", "value": example})
            with _speaking(self.store, int(level)):
                said = arbiter.offer_fact(self.state_dir, self.store, pid, facts, int(level), evidence,
                                          "practice web")
            if said["applied"]:
                self.book.mark_written(pid)
                self.con.commit()
                went += 1
            else:
                refused += 1
        return {"written": went, "refused": refused}

    def close(self, closed: list) -> int:
        """Intention: a practice no longer found says so in the base, with the date; it is never deleted."""
        from warp2.webs import arbiter
        from warp2.webs import proof
        when = time.strftime("%Y-%m-%d %H:%M:%S")
        count = 0
        for pid in closed:
            fact = {"subject": pid, "relation": "has", "attr": "closed_at", "value": when}
            said = arbiter.offer_fact(self.state_dir, self.store, f"close:{pid}", [fact], proof.PROVEN,
                                      f"not found {when}", "practice web")
            count += 1 if said["applied"] else 0
        return count


class _speaking:
    """Intention: the store told who is speaking (store.as_source) while a practice is written, when it can be."""

    def __init__(self, store, level: int) -> None:
        """Intention: the store and the level its writes are graded at."""
        self.inner = store.as_source(level) if hasattr(store, "as_source") else None

    def __enter__(self):
        """Intention: enter the store's own speaker, if it has one."""
        if self.inner is not None:
            self.inner.__enter__()
        return self

    def __exit__(self, *exc) -> bool:
        """Intention: leave it again; an error is never swallowed here."""
        if self.inner is not None:
            self.inner.__exit__(*exc)
        return False


class Strengths:
    """Each file's members and their strengths: its own practices, its neighbours' practices, and the tree rule.

    Intention: a recorded practice (proven or undone build) moves from its
    record temperature toward how it did when used — (temperature + passes)
    / (1 + uses), so the record leads until use has something to say, the way
    the webs' own lift weighs given against done. A given practice (his words,
    the tree rule) stays as given. A neighbour's practice comes at its
    strength shared over the file's neighbours that bring any, so one close
    file says more than one of many; a file's own practice is never lowered
    by a neighbour's copy of it.
    """

    def __init__(self, on_files: dict, near: dict, uses: dict) -> None:
        """Intention: the book's practices per file, the neighbours, and each practice's use record."""
        from warp2.webs.proof import GIVEN
        self.given = GIVEN
        self.on_files = on_files
        self.near = near
        self.uses = uses

    def strength(self, pid: str, temperature: float, origin: str) -> float:
        """Intention: a practice's strength now — as given, or its temperature moved by its own use."""
        if origin == self.given:
            return float(temperature)
        got, n = self.uses.get(pid, (0.0, 0.0))
        return round((float(temperature) + got) / (1.0 + n), 6)

    def of(self) -> dict:
        """Intention: {file: {member: strength}} for every file with practices or with a neighbour that has some."""
        out: dict = {}
        tree = [(pid, s) for held in self.on_files.values() for pid, s, kind, _o in held if kind == "tree"]
        for f, held in self.on_files.items():
            for pid, s, _kind, origin in held:
                out.setdefault(f, {})[pid] = self.strength(pid, s, origin)
        for f in sorted(set(self.near) | set(out)):
            bringing = [n for n in sorted(self.near.get(f, ())) if n in self.on_files]
            for n in bringing:
                for pid, s, kind, origin in self.on_files[n]:
                    if kind == "tree":
                        continue
                    shared = self.strength(pid, s, origin) / (1.0 + len(bringing))
                    mine = out.setdefault(f, {})
                    mine[pid] = max(mine.get(pid, 0.0), round(shared, 6))
        for f in out:
            if f.endswith(".py"):
                for pid, s in tree:
                    out[f][pid] = max(out[f].get(pid, 0.0), float(s))
        return out


class PracticeWebs:
    """The webs themselves: one practice:<file> web per file with practices.

    Intention: the web's id is the file, so its use record (web_use) stays
    with it from turn to turn and is never carried or reset; the file is a
    member at full strength, so the reader finds the web from the file. A
    member the oracle set apart from this web (warp2/webs/arbiter.py) is not
    put back.
    """

    def __init__(self, con) -> None:
        """Intention: an open connection to the webs database."""
        self.con = con

    def write(self, members: dict) -> dict:
        """Intention: every practice web made again; how many webs and members, and how many were left apart."""
        from warp2.webs import arbiter
        apart = arbiter.apart_set(self.con)
        old = [w for (w,) in self.con.execute("SELECT id FROM web WHERE kind = ?", (PRACTICE,))]
        self.con.executemany("DELETE FROM member WHERE web = ?", [(w,) for w in old])
        self.con.execute("DELETE FROM web WHERE kind = ?", (PRACTICE,))
        now = tick(self.con)
        count = left_apart = 0
        for f, held in sorted(members.items()):
            wid = f"{PRACTICE}:{f}"
            rows = [(wid, f, 1.0)]
            for pid, s in sorted(held.items()):
                if (f, pid) in apart:
                    left_apart += 1
                    continue
                rows.append((wid, pid, float(s)))
            self.con.execute("INSERT OR REPLACE INTO web VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (wid, PRACTICE, f, len(rows), 0.0, 0.0, 0.0, now))
            self.con.executemany("INSERT OR REPLACE INTO member VALUES (?, ?, ?)", rows)
            count += len(rows)
        return {"webs": len(members), "members": count, "left_apart": left_apart}


class WebCrossings:
    """How many members each practice web shares with every other web, in web_cross.

    Intention: the old webs' crossings are kept there (warp2/webs/eat_old.py);
    the practice webs' are counted the same way, so the practice web is one
    more web joined to the rest by what they hold in common — a file that is
    in a task tree, a use web or a meaning web crosses that web here.
    """

    def __init__(self, con) -> None:
        """Intention: an open connection to the webs database."""
        self.con = con

    def write(self) -> dict:
        """Intention: the practice webs' crossings counted again; how many pairs, and with how many other kinds."""
        mark = f"{PRACTICE}:%"
        self.con.execute("DELETE FROM web_cross WHERE a LIKE ? OR b LIKE ?", (mark, mark))
        rows = self.con.execute(
            "SELECT CASE WHEN x.web < y.web THEN x.web ELSE y.web END, "
            "CASE WHEN x.web < y.web THEN y.web ELSE x.web END, COUNT(*) "
            "FROM member x JOIN web w ON w.id = x.web AND w.kind = ? "
            "JOIN member y ON y.subject = x.subject AND y.web != x.web "
            "WHERE y.web NOT LIKE ? OR x.web < y.web GROUP BY 1, 2", (PRACTICE, mark)).fetchall()
        self.con.executemany("INSERT OR REPLACE INTO web_cross VALUES (?, ?, ?)", rows)
        kinds = {r[0] for r in self.con.execute(
            "SELECT DISTINCT w.kind FROM web_cross c JOIN web w ON w.id = CASE WHEN c.a LIKE ? THEN c.b ELSE c.a END "
            "WHERE c.a LIKE ? OR c.b LIKE ?", (mark, mark, mark))}
        return {"crossings": len(rows), "crosses_kinds": sorted(kinds)}


class PracticeUse:
    """Each practice's own pass record, from the work it was handed to.

    Intention: the loop already credits the web that brought context
    (warp2/webs/order.py, by `via`); a practice web brings several practices,
    so the credit is also shared over the practices that were in the slice,
    by their weight there. Every unit is logged (state/webs/practice_use.jsonl)
    so the record can be made again from the log alone.
    """

    def __init__(self, state_dir) -> None:
        """Intention: where the webs live."""
        self.state_dir = state_dir

    @staticmethod
    def shares(items) -> dict:
        """Intention: {practice: its share of the practice facts in a slice}, from the slice's own items."""
        brought: dict = {}
        for item in items or ():
            subject = str(item.get("subject") or "")
            if subject.startswith(f"{PRACTICE}:") and str(item.get("via") or "").startswith(f"{PRACTICE}:"):
                brought[subject] = brought.get(subject, 0.0) + float(item.get("weight") or 0.0)
        total = sum(brought.values())
        return {pid: w / total for pid, w in brought.items()} if total > 0 else {}

    def credit(self, items, passed: bool) -> dict:
        """Intention: one settled unit's outcome added to each practice that was in its slice; logged."""
        shares = self.shares(items)
        if not shares:
            return {"practices": 0}
        con = db(self.state_dir)
        try:
            with con:
                PracticeBook(con)
                self._add(con, shares, 1.0 if passed else 0.0)
        finally:
            con.close()
        with (folder(self.state_dir) / "practice_use.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps({"passed": bool(passed), "shares": shares}, sort_keys=True) + "\n")
        return {"practices": len(shares)}

    def rebuild(self) -> int:
        """Intention: the pass records made again from the log alone; how many units were read."""
        con = db(self.state_dir)
        count = 0
        try:
            with con:
                PracticeBook(con)
                con.execute("DELETE FROM practice_use")
                for row in self._log():
                    self._add(con, row.get("shares") or {}, 1.0 if row.get("passed") else 0.0)
                    count += 1
        finally:
            con.close()
        return count

    def _log(self) -> list:
        """Intention: every logged unit, oldest first; a line that does not read is passed over."""
        try:
            lines = (folder(self.state_dir) / "practice_use.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        rows = []
        for line in lines:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
        return rows

    @staticmethod
    def _add(con, shares: dict, outcome: float) -> None:
        """Intention: each practice's share of one outcome added to its record."""
        for pid, share in shares.items():
            row = con.execute("SELECT got, n FROM practice_use WHERE practice = ?", (pid,)).fetchone()
            got, n = row if row else (0.0, 0.0)
            con.execute("INSERT OR REPLACE INTO practice_use VALUES (?, ?, ?)",
                        (pid, got + float(share) * outcome, n + float(share)))


def write(state_dir, store, root=None) -> dict:
    """One turn of the practice web; what it did.

    Intention: `root` is the tree; when not given it is the folder that
    holds the state folder (WARP3/state -> WARP3), as the warp lays it out.
    """
    from warp2.webs.practice_sources import AndrewsWords, BuildRecord, Neighbours, TreeRules
    root = Path(root) if root is not None else Path(state_dir).resolve().parent
    con = db(state_dir)
    said: dict = {}
    try:
        book = PracticeBook(con)
        closed: list = []
        # Intention: the book's own writes are committed before any fact is offered — the arbiter opens its
        # own connection to the same database, and an open write here would lock it out.
        with con:
            stamp = SourceStamp(root, con)
            if stamp.changed():
                found = AndrewsWords(root).practices() + BuildRecord(root, state_dir).practices()
                files = sorted({f for p in found for f in p.on})
                found.append(TreeRules().practice(files))
                kept = book.keep(found, Neighbours(root).of(files))
                stamp.keep()
                said["found"], closed = kept["found"], kept["closed"]
        facts = PracticeFacts(state_dir, store, book, con)
        if closed:
            said["closed"] = facts.close(closed)
        said.update(facts.write())
        with con:
            members = Strengths(book.on_files(), book.near(), book.uses()).of()
            said.update(PracticeWebs(con).write(members))
            said.update(WebCrossings(con).write())
    finally:
        con.close()
    said["did"] = "practice"
    return said

