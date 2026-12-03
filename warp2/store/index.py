# WARP3/warp2/store/index.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/index.py
#  Used by   : the loop (piece 3), to know what exists before it builds; any
#              question of the form "where is this" or "what would break".
#  Uses      : warp2/store/store.py (facts go through the one door),
#              warp2/tags/grounding.py (its writes graded by who is speaking),
#              warp2/util.py (sha256_hex); stdlib ast, pathlib.
#  Description:
#    Reads a source tree and states what it finds as facts: what contains what,
#    what defines which symbols, what imports what, and which symbol calls
#    which. Re-reads only the files whose content digest has changed.
#  User intention (Andrew):
#    This is the best-measured improvement available to a code-building agent
#    and WARP never had it. In the 2026 study, adding a structural index
#    (lexical + AST call graph, updated by content diff) to the same harness
#    moved file localisation from 44.3% to 84.5% at top-5, task resolution from
#    41.9% to 50.4%, and did it with FEWER turns and tokens and a lower cost per
#    solved task. WARP knew 30,446 things and could not find the file to change.
#    Stdlib `ast` only: Python today, honestly stated, rather than a tree-sitter
#    dependency that would put a build step under the floor everything stands on.
# ============================================================================
from __future__ import annotations

from warp2.tags import grounding

import ast
from pathlib import Path

from warp2.util import sha256_hex

# The attribute that records what a file looked like when it was last read.
# Intention: this is the whole incremental mechanism — a digest per file, so a
# re-index costs only the files that actually changed. The alternative, re-
# reading everything, is what makes an index stale in practice: it gets skipped.
DIGEST_ATTR = "content_digest"


# Intention: name a symbol the same way every time, and in a form a person can
# paste into an editor. `path::Class.method` reads as what it is and sorts with
# its file.
def symbol_id(path: str, qualname: str) -> str:
    return f"{path}::{qualname}"


# Intention: read one file's structure. Returns plain data — no store, no
# writes — so the parsing can be tested on its own and the fact-writing can be
# tested on its own. A file that does not parse yields what it can rather than
# raising: an index that dies on one broken file indexes nothing.
def read_structure(source: str, path: str) -> dict:
    out = {"defines": [], "imports": [], "calls": [], "concepts": [],
           "import_map": {}, "parsed": True}
    try:
        tree = ast.parse(source)
    except SyntaxError:
        out["parsed"] = False
        return out

    # Extract module-level docstring
    module_doc = ast.get_docstring(tree)
    if module_doc and len(module_doc.strip()) > 3:
        out["concepts"].append(("", module_doc.strip()))

    import_map: dict[str, tuple] = {}

    def walk(node, scope: str) -> None:
        """Intention: go through the tree once, collecting definitions, their docstrings, imports and calls by
        scope.
        """
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qualname = f"{scope}.{child.name}" if scope else child.name
                out["defines"].append(qualname)
                child_doc = ast.get_docstring(child)
                if child_doc and len(child_doc.strip()) > 3:
                    out["concepts"].append((qualname, child_doc.strip()))
                walk(child, qualname)
                continue
            if isinstance(child, ast.Import):
                out["imports"].extend(_imported_modules(child))
                for alias in child.names:
                    local = alias.asname or alias.name
                    import_map[local] = ("module", alias.name)
            if isinstance(child, ast.ImportFrom):
                out["imports"].extend(_imported_modules(child))
                mod = child.module or ""
                if child.level:
                    mod = _resolve_relative_module(path, mod, child.level)
                for alias in child.names:
                    local = alias.asname or alias.name
                    import_map[local] = ("from", mod, alias.name)
            if isinstance(child, ast.Call):
                name = _called_name(child.func)
                if name:
                    out["calls"].append((scope, name))
            walk(child, scope)

    walk(tree, "")
    out["import_map"] = import_map
    return out


# Intention: the callee's name as written. Bare names are returned as-is;
# attribute calls with a simple identifier value return "prefix.attr" so the
# call linker can disambiguate imported module functions from same-named methods.
def _called_name(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        if isinstance(node.value, ast.Name):
            return f"{node.value.id}.{node.attr}"
        return node.attr
    return ""


# Intention: the module names an import statement brings in, as written. A
# relative import keeps its dots, because "from ..kg import client" and "from
# kg import client" are different facts and flattening them would state
# something false about where a file's dependencies live.
def _imported_modules(node) -> list:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    module = node.module or ""
    if node.level:
        # A relative import; the dots are kept so the reader can see the shape.
        module = "." * node.level + module
    return [module] if module else []


# Intention: resolve a relative import against the file's path within the tree,
# converting relative dot levels into a canonical dot-separated module path so
# calls can be linked to the defining module across packages.
def _resolve_relative_module(path: str, module: str, level: int) -> str:
    parts = list(Path(path).parts[:-1])
    if level <= len(parts):
        base_parts = parts[:len(parts) - (level - 1)] if level > 1 else parts
        base = ".".join(base_parts)
        return f"{base}.{module}" if module else base
    return module


# Intention: A FOLDER SET ASIDE IS NOT PART OF THE TREE'S WORK. One rule, the
# one Python already uses: a folder whose name starts with an underscore is
# private. That covers `__pycache__`, which was the only name written here
# before, and the seven `_retired_*` folders and one `_staging` folder that the
# 2026-09-07 vault recovery left under `projects/` — 7 retired phantom tests
# among them, files retired precisely BECAUSE they import names that have never
# existed. Indexing those states `imports` facts about ghosts, which is how
# sourcing comes to raise `revise` work on a file somebody already decided was
# dead, at a model call each.
def _set_aside(relative) -> bool:
    """Is this path, RELATIVE TO THE TREE, inside a folder set aside?

    Intention: relative, and the caller must keep it that way. Given an
    absolute path this would answer about the machine's own directory names,
    and a tree under `/_work/` would index nothing while reporting success.
    """
    return any(part.startswith("_") and part not in ("__init__.py",)
               for part in Path(relative).parts[:-1])


class Indexer:
    """States what a source tree contains, and keeps it current cheaply.

    Intention: one owner of the mapping from files to facts. It writes through
    the store's door like everything else — the index is not a second store, it
    is facts about code.
    """

    def __init__(self, store, root: Path) -> None:
        """Intention: keep the store the code facts go into and the root folder paths are taken from."""
        self.store = store
        self.root = Path(root)

    def index(self, pattern: str = "**/*.py", limit: int | None = None,
              force: bool = False) -> dict:
        """Read the tree and state what changed, every fact of the pass written in one batch.

        Intention: a changed file is many facts; written one lock and one disk
        sync at a time, 118 changed files took 1,092 s. The batch shares the
        lock, the view check and the sync (warp2/store/store.py `batch`).
        """
        from warp2.store.store import writing_many
        with writing_many(self.store):
            return self._index_now(pattern, limit, force)

    def _index_now(self, pattern: str = "**/*.py", limit: int | None = None,
                   force: bool = False) -> dict:
        """Read the tree and state what changed.

        Intention: returns a report of what it did, because an index that runs
        silently is an index nobody can tell has gone stale. `limit` exists so a
        first pass over an enormous tree can be taken in bites rather than in
        one action that will be cancelled.

        THE LIMIT BOUNDS WHAT IS CHANGED, NOT WHAT IS SEEN, and the difference
        is whether the tree ever finishes. Bounding on files SEEN meant every
        pass stopped at the same early file: the first N were unchanged the
        second time round, the count still filled up on them, and the rest of
        the tree was never reached at all — a tree larger than the limit could
        never be indexed, however many passes ran. Seeing is cheap and stays
        unbounded: reading and parsing all 416 files of this tree was measured
        at 4.4 s on 2026-09-04, against 1,092 s for the same pass when 118 files
        had changed. It is the writing that costs, so it is the writing that is
        taken in bites.
        """
        # Intention: "stated" counts assertions made, which is not the same as
        # rows added — the same claim stated twice is one fact — and saying
        # "facts" would have quietly overstated the work by a quarter.
        # "unresolved" and "ambiguous" are separated because they mean different
        # things: a call to `len` is not in the tree at all, while a call to
        # `run` may match four definitions. Merging them would have hidden how
        # well the resolution actually works.
        report = {"seen": 0, "changed": 0, "unchanged": 0, "unparsed": 0,
                  "stated": 0, "retired": 0, "unresolved_calls": 0,
                  "ambiguous_calls": 0, "more_to_index": False}
        defined: dict[str, list] = {}
        changed_files: list[tuple[str, dict]] = []

        for path in sorted(self.root.glob(pattern)):
            # Intention: JUDGED ON THE PATH INSIDE THE TREE, NOT THE WHOLE ONE.
            # Asked of the absolute path, a tree living anywhere under a folder
            # whose own name starts with an underscore — `/_work/...`, a home
            # directory called `_me` — would set aside EVERY file it contains
            # and index nothing at all, silently. The rule is about where a file
            # sits in the project, so it is asked about that.
            relative = path.relative_to(self.root)
            if _set_aside(relative) or not path.is_file():
                continue
            if limit is not None and report["changed"] >= limit:
                report["more_to_index"] = True
                break
            report["seen"] += 1
            relative = relative.as_posix()
            try:
                source = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            digest = sha256_hex(source.encode("utf-8"))
            known = self.store.current(subject=relative, attr=DIGEST_ATTR)
            structure = read_structure(source, relative)
            for qualname in structure["defines"]:
                defined.setdefault(qualname.split(".")[-1], []).append(
                    symbol_id(relative, qualname))
            if not force and known and known[0]["value"] == digest:
                report["unchanged"] += 1
                continue
            report["changed"] += 1
            if not structure["parsed"]:
                report["unparsed"] += 1
            changed_files.append((relative, structure))
            prev_digest = str(known[0]["value"]) if known else ""
            report["retired"] += self._retire(relative)
            report["stated"] += self._state(relative, digest, structure, prev_digest=prev_digest)

        report["stated"] += self._link_calls(changed_files, defined, report)
        return report

    # Intention: when a file changes, what it used to say stops being true. The
    # facts are INVALIDATED, not deleted — the store can still answer what the
    # file contained last week, which is the whole reason for a temporal store.
    def _retire(self, relative: str, why: str = "file changed") -> int:
        retired = 0
        for fact in self.store.current(subject=relative):
            if fact["relation"] in ("defines", "depends_on"):
                self.store.invalidate(fact["key"], reason=why)
                retired += 1
        return retired

    def forget_what_is_gone(self) -> dict:
        """Retire the facts about files that are no longer part of the tree.

        Intention: A RULE THAT ONLY LOOKS FORWARD LEAVES THE PAST IN THE GRAPH.
        Setting `_retired_*` and `_staging` aside stops NEW facts about them; it
        does nothing about the 67 such files already indexed on 2026-09-07, and
        sourcing can still raise `revise` work on every one of them. The same
        hole covers a file a person simply deleted — nothing here ever noticed.

        ASKED OF THE FILESYSTEM, NEVER OF "WAS IT SEEN THIS PASS". Indexing is
        bounded to 40 changed files a pass, so most known files are not visited
        on any given pass, and a sweep that retired everything it did not see
        would erase the index the first time it ran. It stats each known file
        instead: gone or set aside is the test, and nothing else is.
        """
        report = {"gone": [], "set_aside": [], "retired": 0}
        # Intention (2026-11-22, measured: the pass after the old archive was taken into WARP3's KG retired thousands
        # of files' facts in 1,801 s, each end taking the lane alone): the ends are written as one batch - the same
        # ends in the same order, only the lane's lock and disk sync shared (store.writing_many).
        from warp2.store.store import writing_many
        with writing_many(self.store):
            self._forget_gone(report)
        return report

    def _forget_gone(self, report: dict) -> None:
        """Intention: every known file that is gone or set aside has its facts ended, into `report`."""
        # Intention (2026-11-22): which files have a digest is read from the attribute's own columns
        # (store.said_now - every file's whole row was built each pass to read its name); a gone file's own statement
        # is read when it is ended. A stand-in store without it gives current() as before.
        from warp2.store.store import said_now_of
        for fact in said_now_of(self.store, DIGEST_ATTR):
            relative = str(fact["subject"])
            # Intention: a web page read by research has a digest too, but it
            # was never a file in the tree, so it cannot be "gone" from it.
            if "://" in relative:
                continue
            path = self.root / relative
            if _set_aside(Path(relative)):
                report["set_aside"].append(relative)
            elif path.is_file():
                continue
            else:
                report["gone"].append(relative)
            why = ("set aside: it lives in a folder whose name begins with _"
                   if _set_aside(Path(relative)) else "the file is gone")
            report["retired"] += self._retire(relative, why=why)
            for standing in self.store.current(subject=relative, attr=DIGEST_ATTR):
                self.store.invalidate(standing["key"], reason=why)
                report["retired"] += 1

    @grounding.spoken(grounding.PROVEN)
    def _state(self, relative: str, digest: str, structure: dict, prev_digest: str = "") -> int:
        """Intention: write one file's facts (folder, digest, alteration log, definitions, imports, notes) as proven,
        and count them.
        """
        from warp2.tags.apply import note_file_alteration
        count = 0
        parent = str(Path(relative).parent.as_posix())
        if parent and parent != ".":
            self.store.assert_fact(parent, "contains", relative)
            count += 1
        self.store.assert_fact(relative, "has", attr=DIGEST_ATTR, value=digest)
        count += 1
        count += note_file_alteration(
            self.store, relative,
            "indexed_change" if prev_digest else "indexed_new",
            before=prev_digest, after=digest, kind="index",
        )
        for qualname in structure["defines"]:
            self.store.assert_fact(relative, "defines", symbol_id(relative, qualname))
            count += 1
        for module in structure["imports"]:
            self.store.assert_fact(relative, "depends_on", module)
            count += 1
        for qualname, concept in structure.get("concepts", []):
            subj = symbol_id(relative, qualname) if qualname else relative
            self.store.assert_fact(subj, "has", attr="concept", value=concept)
            count += 1
        return count

    # Intention: a call edge is only stated when the name resolves to exactly
    # ONE definition in the tree. An ambiguous name is counted and skipped,
    # because a wrong edge is worse than a missing one — a missing edge makes
    # someone look, a wrong one makes them stop looking.
    def _link_calls(self, changed_files, defined, report) -> int:
        count = 0
        all_symbol_ids = {sym for syms in defined.values() for sym in syms}
        for f in self.store.current(relation="defines"):
            all_symbol_ids.add(f["object"])

        for relative, structure in changed_files:
            import_map = structure.get("import_map") or {}
            file_defs = set(structure.get("defines") or [])
            for caller, callee in structure["calls"]:
                # Intention: a module-level call belongs to the file, since there
                # is no enclosing symbol to blame it on.
                caller_id = symbol_id(relative, caller) if caller else relative
                target = None

                # 1. Qualified attribute call: e.g. "chain.verify" or "self.m"
                if "." in callee:
                    prefix, func_name = callee.split(".", 1)
                    if prefix in import_map:
                        info = import_map[prefix]
                        if info[0] == "module":
                            mod_path = info[1].replace(".", "/") + ".py"
                            cand = symbol_id(mod_path, func_name)
                            if cand in all_symbol_ids:
                                target = cand
                        elif info[0] == "from":
                            submod = f"{info[1]}.{info[2]}" if info[1] else info[2]
                            mod_path = submod.replace(".", "/") + ".py"
                            cand = symbol_id(mod_path, func_name)
                            if cand in all_symbol_ids:
                                target = cand
                    if not target and prefix in ("self", "cls") and caller:
                        class_scope = caller.split(".")[0]
                        cand = symbol_id(relative, f"{class_scope}.{func_name}")
                        if cand in all_symbol_ids:
                            target = cand

                # 2. Bare function or class call: e.g. "obligations", "helper", "read"
                else:
                    if callee in import_map:
                        info = import_map[callee]
                        if info[0] == "from":
                            mod, orig_name = info[1], info[2]
                            mod_path = mod.replace(".", "/") + ".py"
                            cand = symbol_id(mod_path, orig_name)
                            if cand in all_symbol_ids:
                                target = cand
                    if not target and callee in file_defs:
                        cand = symbol_id(relative, callee)
                        if cand in all_symbol_ids:
                            target = cand

                # 3. Fallback to global defined lookup
                if not target:
                    bare = callee.split(".")[-1] if "." in callee else callee
                    targets = defined.get(bare) or []
                    if not targets:
                        report["unresolved_calls"] += 1
                        continue
                    if len(targets) > 1:
                        report["ambiguous_calls"] += 1
                        continue
                    target = targets[0]

                self.store.assert_fact(caller_id, "depends_on", target)
                count += 1
        return count
