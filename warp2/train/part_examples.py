# WARP2/warp2/train/part_examples.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/part_examples.py
#  Used by   : warp2/train/dataset.py (GroundTruthSynthesizer._verified_examples
#              — every proven artifact gives its parts as examples beside the
#              test that proves it).
#  Uses      : warp2/parts/atoms.py (atoms — the file's parts and their
#              places), warp2/parts/web.py (PartWeb — what each part connects
#              to), warp2/gate/contracts.py (contract_for — the build rules a
#              part can meet, in the lines the worker is shown); stdlib ast, textwrap.
#  Description:
#    Training examples made from CODE a test has proven, one per part: asked
#    the way the worker asks for one part of a file — its place, what it is
#    for, its connections, its first line — and answered with that part.
#  User intention (Andrew, 2026-09-23): the models were trained only to write
#    tests, never code — "that is wrong". Measured that day: 55 proven
#    examples, all 55 test files; the 55 files of code they prove were never
#    trained on, while most refused work is code. Broken to its smallest parts
#    because "we have to start with the smallest parts of everything".
# ============================================================================
from __future__ import annotations

import ast
import textwrap

_FUNCTIONS = ("FunctionDef", "AsyncFunctionDef")

# Intention: THE RULES A PART CAN MEET. The file's rules — that it parses as a
# whole, carries its header, is not a copy of another file — belong to the
# file; a part is asked only what a part can answer.
PART_RULES = ("no_empty_bodies", "returns_more_than_input", "names_come_from_somewhere",
              "no_placeholders", "no_todo_markers", "no_not_implemented", "uses_every_parameter",
              "realizes_the_intention")


def part_obligations(context: dict) -> str:
    """Intention: the build contract's own lines for those rules, numbered as the worker numbers them."""
    from warp2.gate.contracts import contract_for
    contract = contract_for("build")
    lines = [clause.line(context) for clause in contract.clauses if clause.name in PART_RULES]
    return "\n".join(f"{index}. {line}" for index, line in enumerate([l for l in lines if l], start=1))


def purpose_of(node) -> str:
    """Intention: what the part is for, in its own intention note — the first paragraph of its docstring."""
    doc = ast.get_docstring(node) or ""
    said = " ".join(doc.split("\n\n", 1)[0].split())
    return said[len("Intention:"):].strip() if said.startswith("Intention:") else said


def first_line(text: str) -> str:
    """Intention: the line that names the part and its inputs — how it is called by where it is."""
    for line in text.splitlines():
        if line.strip().startswith(("def ", "async def ")):
            return line.strip()
    return text.splitlines()[0].strip() if text.strip() else ""


class PartExamples:
    """The proven parts of one proven file, each as one example."""

    def __init__(self, web=None) -> None:
        """Intention: keep the part web used to describe each part, making one if none is given."""
        from warp2.parts.web import PartWeb
        self.web = web or PartWeb()

    def nodes(self, source: str) -> dict:
        """Intention: {place: the def node} for every function and method, keyed the way atoms name them."""
        found = {}

        def walk(body, prefix):
            """Intention: record every function and class in this body under its dotted place, going inside each one."""
            for node in body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    place = f"{prefix}.{node.name}" if prefix else node.name
                    found[place] = node
                    walk(node.body, place)

        try:
            walk(ast.parse(source).body, "")
        except SyntaxError:
            return {}
        return found

    def instruction(self, artifact: str, place: str, text: str, purpose: str, web: dict) -> str:
        """The ask for one part, in the worker's own shape (warp2/models/worker.py)."""
        from warp2.parts.web import PartWeb
        told = part_obligations({"target": artifact, "proves_intention": purpose} if purpose else {"target": artifact})
        lines = [f"write the part `{place}` of: {artifact}", "", f"target file: {artifact}", ""]
        if told:
            lines += ["obligations:", told, ""]
        if purpose:
            lines += [f"what it is for: {purpose}", ""]
        said = PartWeb.says(web)
        if said:
            lines += [said, ""]
        opening = first_line(text)
        lines += [f"its first line: {opening}", "",
                  "answer with only this part, complete, in one fenced block, with the file's path on the first line as a comment:",
                  f"# path: {artifact}"]
        return "\n".join(lines)

    def of(self, artifact: str, source: str, proved: dict) -> list:
        """One example per function and method of a proven file.

        Intention: `proved` carries the proof the test examples carry — the
        test that passes, the bound hashes, when — so each part is exactly as
        verified as the file it came from, and is held out with it.
        """
        from warp2.parts.atoms import atoms
        # Intention: a file saved on Windows has \r\n; an example is the same
        # part whichever machine saved it, so lines end one way.
        source = source.replace("\r\n", "\n")
        lines = source.splitlines(keepends=True)
        nodes = self.nodes(source)
        out = []
        for atom in atoms(source, artifact):
            if atom.kind not in _FUNCTIONS or atom.place not in nodes:
                continue
            node = nodes[atom.place]
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            # Intention: the part as it stands on its own, at no indent — where
            # it goes is its place, and splicing puts it back at its depth.
            text = textwrap.dedent("".join(lines[start - 1:(node.end_lineno or node.lineno)]))
            web = self.web.of(source, artifact, atom.place)
            out.append({"instruction": self.instruction(artifact, atom.place, text, purpose_of(node), web),
                        "response": f"# path: {artifact}\n" + text.strip("\n") + "\n",
                        "kind": "part", "part": atom.place, "artifact": artifact,
                        "proved_by": proved.get("test", ""), "verification": proved.get("verification", ""),
                        "verified_bytes": proved.get("verified_bytes", ""),
                        "verified_at": proved.get("verified_at", "")})
        return out
