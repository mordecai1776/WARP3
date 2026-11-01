# WARP2/warp2/work/patch.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/patch.py
#  Used by   : warp2/models/worker.py (targeted single-function revisions),
#              warp2/work/loop.py.
#  Uses      : stdlib ast, re.
#  Description:
#    Surgical AST Patching: repair a single failing function or method instead
#    of rewriting the entire file. Solves local LLM context/output token limits,
#    preserves all unaffected code and comments, and refuses any patch that
#    breaks file compilation or drops existing top-level definitions.
#  User intention (Andrew):
#    The models that do the work here are local and small, and their answers
#    get truncated — the 08-29..09-04 run wrote truncated model answers to disk
#    as if they were files. Repairing ONE function instead of rewriting a whole
#    file keeps the answer inside what the model can actually produce, and
#    leaves every line nobody asked about exactly as it was.
# ============================================================================
from __future__ import annotations

import ast
import re

__all__ = [
    "failing_function",
    "extract_function",
    "splice_function",
    "merged_into",
    "is_patchable",
]

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def _spans(source: str) -> dict[str, tuple[int, int, ast.AST]]:
    """Top-level function name -> (first line, last line, node), 1-indexed.

    Decorators count as part of the function span so decorators are preserved
    unless explicitly modified.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, MemoryError):
        return {}
    out: dict[str, tuple[int, int, ast.AST]] = {}
    for node in tree.body:
        if isinstance(node, _FUNC):
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            out[node.name] = (start, node.end_lineno or node.lineno, node)
        elif isinstance(node, ast.ClassDef):
            # Also index class methods as ClassName.method_name
            for item in node.body:
                if isinstance(item, _FUNC):
                    start = min([item.lineno] + [d.lineno for d in item.decorator_list])
                    key = f"{node.name}.{item.name}"
                    out[key] = (start, item.end_lineno or item.lineno, item)
    return out


def failing_function(source: str, failure_output: str,
                     artifact_filename: str = "") -> str | None:
    """Identify the specific function or method a pytest failure indicts.

    Read from the traceback's line numbers against the artifact's AST spans.
    If the failure implicates more than one function or is ambiguous, returns None.
    """
    spans = _spans(source)
    if not spans:
        return None
    stem = re.escape(artifact_filename.replace("\\", "/").rsplit("/", 1)[-1]) if artifact_filename else ""
    frame = (rf"(?<![\w.]){stem}[\"']?[:,]\s*(?:line\s*)?(\d+)" if stem
             else r"\.py[\"']?[:,]\s*(?:line\s*)?(\d+)")
    hit: set[str] = set()
    for raw in re.findall(frame, failure_output):
        try:
            line = int(raw)
        except ValueError:
            continue
        for name, (start, end, _node) in spans.items():
            if start <= line <= end:
                hit.add(name)
    if len(hit) == 1:
        return hit.pop()
    if not hit:
        # Check if the traceback explicitly names the function
        named = {n for n in spans if re.search(rf"\b{re.escape(n.split('.')[-1])}\b", failure_output)}
        if len(named) == 1:
            return named.pop()
    return None


def _is_empty(node) -> bool:
    """Intention: a definition whose body is only a docstring, `...` or `pass` — nothing it does."""
    body = list(getattr(node, "body", []) or [])
    for statement in body:
        if isinstance(statement, ast.Pass):
            continue
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and (
                statement.value.value is Ellipsis or isinstance(statement.value.value, str)):
            continue
        return False
    return True


def extract_function(source: str, target_name: str) -> str | None:
    """Extract the exact lines of code for the named function or method."""
    spans = _spans(source)
    if target_name not in spans:
        return None
    start, end, _ = spans[target_name]
    lines = source.splitlines(keepends=True)
    return "".join(lines[start - 1:end])


def splice_function(source: str, target_name: str, replacement_code: str) -> str:
    """Splice replacement code into source in place of target_name.

    Refuses the splice if the replacement does not parse or if the resulting
    spliced file fails compilation.
    """
    spans = _spans(source)
    if target_name not in spans:
        raise KeyError(f"function {target_name!r} not found in source")
    
    rep_clean = replacement_code.strip()
    if not rep_clean:
        raise ValueError("replacement code cannot be empty")

    start, end, _ = spans[target_name]
    lines = source.splitlines(keepends=True)

    # Check indentation of original function
    orig_first_line = lines[start - 1]
    leading_indent = len(orig_first_line) - len(orig_first_line.lstrip())
    
    # Adjust replacement lines indentation if it's a class method
    rep_lines = rep_clean.splitlines(keepends=True)
    rep_first_indent = len(rep_lines[0]) - len(rep_lines[0].lstrip())
    if leading_indent > rep_first_indent:
        pad = " " * (leading_indent - rep_first_indent)
        rep_lines = [pad + l if l.strip() else l for l in rep_lines]
    elif rep_first_indent > leading_indent:
        strip_count = rep_first_indent - leading_indent
        rep_lines = [l[strip_count:] if l.startswith(" " * strip_count) else l for l in rep_lines]

    spliced_body = "".join(rep_lines)
    if not spliced_body.endswith("\n"):
        spliced_body += "\n"

    new_source = "".join(lines[:start - 1]) + spliced_body + "".join(lines[end:])
    
    # Validation: resulting source must parse
    try:
        ast.parse(new_source)
    except SyntaxError as exc:
        raise ValueError(f"spliced source failed compilation: {exc.msg} line {exc.lineno}") from exc

    return new_source


def is_patchable(source: str, failure_output: str, artifact_filename: str = "") -> bool:
    """Can this failure be repaired by surgical AST patching?"""
    target = failing_function(source, failure_output, artifact_filename=artifact_filename)
    return target is not None


def merged_into(previous: str, candidate: str, part: bool = False) -> str | None:
    """A partial answer folded into the file it was meant to change.

    Intention: WHAT THE CONNECT LANE KEEPS BEING REFUSED FOR (#127). A unit
    asks for one function in a 436-line file to be given a caller; a model
    answers with a short file holding that function and drops the other five
    public names, and the gate — rightly — refuses it for dropping them.
    Measured 2026-09-20: the same complaint on the same file three times in
    one sitting, and twelve such units open for a week.

    So a candidate that is a PART of the file is treated as a part: each
    definition it carries replaces the one of that name, definitions it adds
    are appended, and its imports are added if they are new. Everything it
    does not mention is left exactly as it was.

    Returns None when the candidate is not a part — when it defines
    everything the previous file did, or names nothing the previous file has —
    because then it is a rewrite and replacing the file is what was meant.

    `part` is True when the answer was ASKED for as parts (Andrew,
    2026-09-23 — a file bigger than the model has ever reliably written is
    not asked for whole; see warp2/parts/reliable_size.py). Then it is a part
    whatever it holds: nothing it leaves out is lost, and a new caller, a new
    class or a new method it adds is folded in beside what was there.
    """
    previous, candidate = str(previous or ""), str(candidate or "")
    if not previous.strip() or not candidate.strip():
        return None
    was, now = _spans(previous), _spans(candidate)
    if not was or (not now and not part):
        return None
    # Intention: a rewrite keeps every name it had; that is not a part.
    if set(was) <= set(now) and not part:
        return None
    shared = [name for name in now if name in was]
    if not shared and not part:
        return None
    merged = previous
    for name in shared:
        # Intention (2026-09-25): A PART SENT BACK EMPTY IS A POINTER, NOT A
        # CHANGE. Models asked for parts restate a function they did not
        # change with its body left out ("..." or "pass"), to show where their
        # new code goes; swapping that in over the real body is what the gate
        # refused on 2026-09-24 and 09-25 ("empty function bodies"). An empty
        # part keeps the body the file already had.
        if _is_empty(now[name][2]) and not _is_empty(was[name][2]):
            continue
        piece = extract_function(candidate, name)
        if not piece:
            continue
        try:
            merged = splice_function(merged, name, piece)
        except (KeyError, ValueError):
            return None
    # Intention: what the answer ADDS goes on the end, in the order it wrote
    # them, so a new helper it wrote for the caller is not lost.
    added = [name for name in now if name not in was and "." not in name]
    for name in added:
        piece = extract_function(candidate, name)
        if piece:
            merged = merged.rstrip("\n") + "\n\n\n" + piece.strip("\n") + "\n"
    if part:
        merged = _with_classes(merged, candidate)
    merged = _with_imports(merged, candidate)
    try:
        ast.parse(merged)
    except SyntaxError:
        return None
    return merged


def _with_classes(merged: str, candidate: str) -> str:
    """Intention: a class the answer adds goes on the end; a method it adds to a class goes into that class."""
    try:
        tree = ast.parse(candidate)
    except (SyntaxError, ValueError):
        return merged
    wrote = candidate.splitlines(keepends=True)
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        try:
            have = {n.name: n for n in ast.parse(merged).body if isinstance(n, ast.ClassDef)}
        except (SyntaxError, ValueError):
            return merged
        if node.name not in have:
            merged = merged.rstrip("\n") + "\n\n\n" + _lines_of(wrote, node).strip("\n") + "\n"
            continue
        known = {item.name for item in have[node.name].body if isinstance(item, _FUNC)}
        for item in node.body:
            if isinstance(item, _FUNC) and item.name not in known:
                merged = _into_class(merged, node.name, _lines_of(wrote, item))
    return merged


def _lines_of(lines: list, node) -> str:
    """Intention: a definition's own lines, its decorators included."""
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return "".join(lines[start - 1:(node.end_lineno or node.lineno)])


def _into_class(source: str, name: str, method: str) -> str:
    """Intention: a new method at the end of the class it belongs to, at that class's indent."""
    tree = ast.parse(source)
    home = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    indent = " " * (home.body[0].col_offset if home.body else home.col_offset + 4)
    body = [line for line in method.strip("\n").splitlines()]
    least = min((len(line) - len(line.lstrip()) for line in body if line.strip()), default=0)
    moved = "\n".join((indent + line[least:]) if line.strip() else "" for line in body)
    lines = source.splitlines(keepends=True)
    end = home.end_lineno or home.lineno
    tail = lines[end - 1]
    lines[end - 1] = tail if tail.endswith("\n") else tail + "\n"
    return "".join(lines[:end]) + "\n" + moved + "\n" + "".join(lines[end:])


def _with_imports(merged: str, candidate: str) -> str:
    """Intention: an import the answer needs and the file does not have yet, put at the top."""
    try:
        tree = ast.parse(candidate)
        had = ast.parse(merged)
    except (SyntaxError, ValueError):
        return merged
    lines = merged.splitlines(keepends=True)
    known = {ast.dump(node) for node in had.body
             if isinstance(node, (ast.Import, ast.ImportFrom))}
    fresh = [node for node in tree.body
             if isinstance(node, (ast.Import, ast.ImportFrom)) and ast.dump(node) not in known]
    if not fresh:
        return merged
    text = "".join(
        "".join(candidate.splitlines(keepends=True)[node.lineno - 1:(node.end_lineno or node.lineno)])
        for node in fresh)
    # Intention: after the file's own first line when that is a header or a
    # future import, so a pathway comment stays at the top where it belongs.
    at = 0
    for number, line in enumerate(lines[:40]):
        if line.startswith("#") or line.startswith("from __future__") or not line.strip():
            at = number + 1
        else:
            break
    return "".join(lines[:at]) + text + "".join(lines[at:])
