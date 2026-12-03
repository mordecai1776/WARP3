# WARP3/warp2/tests/test_the_tree_keeps_its_discipline.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_the_tree_keeps_its_discipline.py
#  Used by   : pytest.
#  Uses      : every source file in warp2/, read as text and as an AST.
#  Description:
#    Two structural laws, enforced mechanically rather than remembered: every
#    file carries its pathway, header and intention notes; and nothing is built
#    that nothing calls.
#  User intention (Andrew):
#    The per-file discipline is a project standard, and a standard nobody checks
#    is a suggestion. The second law comes from the 2026-08-27 audit of WARP:
#    105 public symbols were referenced only by their own tests and 59 by
#    nothing at all — "correct machinery connected to nothing", which every
#    structural check of the day passed straight over.
# ============================================================================
from __future__ import annotations

import ast
import io
import tokenize
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "warp2"

# Intention: the per-file rules live in the running machine too, so the suite
# and the start-up check can never disagree about them.
from warp2.integrity.discipline import bare_parts, header_problems  # noqa: E402

# Doors: public names that exist to be called from OUTSIDE what is built so far.
# Each one names why, and the list may only shrink as the callers get built —
# an entry that outlives its reason is exactly the dead machinery this guards
# against.
DECLARED_DOORS = {
    "act": "the pathway itself — the one entry point; every later piece calls it",
    "raise_stop": "ALL_STOP — the human control surface, called by the launcher (piece 8)",
    "clear": "resuming after a halt — deliberately explicit, called by the launcher",
    "as_of": "time travel — the observer (piece 8) and any 'why did it decide that' question",
    "has": "does the evidence store already hold these bytes — the capture path, piece 7",
    "propose": "the soft pass — called where a model tags data (piece 5)",
    "overview": "the tag network read as a picture — the observer (piece 8) shows it",
    "configurations": "the readings on offer — the observer lists them with their weights",
    "best": "the highest-weighted reading — asked when a search must not explore",
    "restore": "take one captured file back out of the vault — a human verb",
    "Loop": "the loop — the launcher (piece 8) builds one and calls run()",
    "seed": "a decision point's first ledger from the record — reached by name "
            "through SEEDERS in warp2/decide/registry.py",
    "remove": "taking a file away, keeping its bytes — the `connect` answer that "
              "deletes an unused part, and a human verb",
    "Commands": "the command lane's sender side (warp2/control/commands.py, BUILD_LOG 1079) — called by any "
                "model or builder with no shell, from outside the warp's own code",
    "file_back": "a kept file given back from its small form (warp2/corpus/kinds/keep.py, BUILD_LOG 1652c) — the "
                 "door a reader takes once a file's original is in deep storage; until then its tests call it",
    # Carry doors reopened by Andrew's all-functions directive:
    "weighted": "aggregator method for weighted regime pooling",
    "AirLLMEngine": "low-VRAM layer-by-layer execution engine class",
    "load": "AirLLM engine loader function",
    "ensure_original_backup": "original-form weight backup manifest capture",
    "verify_original": "weight drift verification against original backup manifest",
    "discover_legacy_models": "direct weight model directory discovery",
    "launch_cockpit": "standalone desktop GUI cockpit launcher",
    "train_eye_until_pass": "retrain the Eye on one subject until it passes, by hand "
                            "(Andrew, 2026-09-22); the loop does the same through the "
                            "centering practice",
    "ObserverWindow": "Tkinter desktop GUI cockpit class",
    "ObserverSnapshot": "headless system state gatherer for UI",
    "surface": "theme panel naming helper",
    "project_title": "theme project title lookup helper",
    "direct_model": "direct in-process PyTorch/Transformers inference runner",
    "create_model_spec": "model candidate specification constructor",
    "register_candidate_model": "candidate model registry in models.json",
    "web_fetcher": "default stdlib public endpoint search and web fetcher",
    "BenchmarkEvaluator": "candidate model benchmark scorecard evaluator",
    "GroundTruthSynthesizer": "ground truth dataset extractor and synthesizer",
    "LoRATrainer": "PyTorch LoRA parameter-efficient fine-tuning runner",
    "train_epoch": "Experimental low-level trainer; future verified dataset runner calls it only after provenance binding",
    "BENCHMARK_TASKS": "standard model evaluation benchmark task specifications",
    # Intention (BUILD_LOG 941): doors with their callers coming, said plainly.
    "worst_rule": "each model's worst gate rule — the practice unit made from it is the caller coming (BUILD_LOG 931 'not yet')",
    "record_completed_cascade": "a completed cascade's observation kept beside its trial — written by the picture child's "
                                "hand tooling (Codex 529); its loop caller is coming",
    "vote": "one wise man's vote on a ballot — the rounds call vote_read; a plain vote is the door a person or a test "
            "uses (warp2/wise_men/ballot.py)",
    "ProjectHand": "the project-side door to the pathway — made by "
                   "projects/centering_image/experiment.py, outside this package",
    "above_floor": "the machine's memory floor, checked inside the picture work by "
                   "projects/behemoth_eye/eye/painter.py, outside this package (2026-10-17)",
    "starting": "pids of starts still in their regression gate — called dynamically via "
                "getattr(hands, 'starting', None) in restart.py and supervisor.py (BUILD_LOG 593)",
    "proof_share": "the share of a builder's changes the gate proves before the tree takes them — "
                   "(1 - score) / 2 (BUILD_LOG 1005; callers in preflight gate coming)",
    # The MCP tool surface (warp2/external.py). These six are registered by
    # `@server.tool` inside `create_server` and called by the HOST, over stdio —
    # so nothing in this tree names them, and nothing should. Andrew: "larger
    # models can enter Warp as workers or advisers through their hosts."
    "graph_info": "MCP tool — the host asks what the graph holds",
    "graph_query": "MCP tool — the host reads the graph",
    "work_poll": "MCP tool — an outside worker announces itself and takes a job",
    "work_submit": "MCP tool — an outside worker hands an answer back to the gates",
    "guidance_submit": "MCP tool — an outside adviser offers source material",
    "component_reset": "MCP tool — the host asks for a component to be reset",
    # The Logic Web and Web Formation system (warp2/store/{logic,webs}.py):
    "known_types": "discovery of all registered logic tag types for UI, observer and models",
    "contrapositive": "higher inverse logic contrapositive inference for reasoning and verification",
    "dual": "higher inverse logic dual/complement mapping for search and verification",
    "WebFormer": "the web formation system — forms named lenses over the knowledge graph",
    # Model Analysis & Causal Attribution (warp2/models/analysis.py):
    "ModelAnalyzer": "empirical model competence fingerprinting and causal analysis",
    "prescribe_remediation": "generating targeted remediation training batches for model flaws",
    # Empirical concept space mapping (warp2/train/concept_space.py):
    "make_training_block": "constructs minimal weighted training blocks from empirical saved-state mapping (Andrew, 2026-09-26)",
    # Run metrics comparator (warp2/work/metrics.py):
    "compare": "adaptive against baseline run metrics comparator",
    # The one window (warp2/app/): Qt calls these itself.
    "wheelEvent": "Qt calls it when the wheel turns over a view (warp2/app/parts/{flow,graph}.py)",
    "get_thumbnail": "cached thumbnail helper in app gallery (warp2/app/parts/thumbs.py)",
    # Visual discovery, 3D spatial ingestion, and HF Hub (warp2/ask/{visual,hub_pictures}.py, warp2/train/):
    "discover_new_subjects": "discovers and enrolls random candidate concepts from online/tags (warp2/ask/visual.py)",
    "datasets_for": "HF dataset search for picture training by subject (warp2/ask/hub_pictures.py)",
    "class_of": "HF dataset class lookup for picture training (warp2/ask/hub_pictures.py)",
    "fetch": "HF image fetcher for picture training (warp2/ask/hub_pictures.py)",
    "ingest_spatial_3d": "3D spatial block ingestion doorway from blender pipeline (warp2/train/training_blocks.py)",
    "read_pair_table": "deserializes combo_gain pair table as numpy array (warp2/train/concept_space.py)",
    "enforce_warp_task_stringency": "enforces until_it_passes and requested_by for warp tasks (warp2/work/warp_tasks.py)",
    # Book 2 reality-pairing and Behemoth Eye internal bridge (2026-10-18, BUILD_LOG 338-339):
    "reality_judge_rows": "Book 2 reality-paired judge error table rows for UI cockpit (warp2/app/parts/judge_rows.py)",
    "compare_internal_model": "bridge comparing WarpEye internal model and task adapter decisions (warp2/decide/model.py)",
    # Receipt-to-run join (warp2/work/side/picture_device.py, BUILD_LOG 449, 458):
    # Intention: the audit reader that goes from a journal receipt's child_pid to
    # the picture child's own run on the ledger; called by hand when a cut-off or
    # crash is checked (handoffs, relay answers). The coming caller is the cockpit's
    # history view of a picture step; when that is built this entry goes.
    "run_of_receipt": "audit join from a journal receipt to its picture child's run, called by hand for now",
    # The model house's request handler (warp2/house/server.py, BUILD_LOG 1484): Python's http.server calls these by
    # name for every request; nothing in the tree calls them directly.
    "do_GET": "http.server's GET door of the model house (warp2/house/server.py)",
    "do_POST": "http.server's POST door of the model house (warp2/house/server.py)",
    "log_message": "http.server's logging door, kept quiet in the model house (warp2/house/server.py)",
    # Coins between machines (warp2/nexus/coins.py, BUILD_LOG 1159): a work receipt's words and its two signatures.
    # The coming caller is the work lane between machines (one machine asking another to do work); when that is
    # built these entries go.
    "receipt": "the words of one piece of work done for another machine — the coming work lane writes them",
    "sign_as": "the doer's and the asker's signatures on a work receipt — the coming work lane signs with them",
    "internal": "a machine's internal coins inside its family — read by the coming work lane and the window",
    "external": "a family's external coins with other families — read by the coming work lane and the window",
    "between": "what two families owe each other, the only place external coins are paid back — read by the coming "
               "work lane before it serves a family, and by the window",
    # The equation book's doors (warp2/equation_book/keep.py, BUILD_LOG 1647c). keep_values and values_back are
    # wired (the corpus's fourth way, warp2/corpus/levels.py, BUILD_LOG 1650c). The coming callers of these two:
    # files kept as one number, for the books of held things; when they are wired these entries go.
    "keep_bytes": "a file's binary kept as the recipe for the one number it is — the coming callers are the books "
                  "of held things",
    "bytes_back": "a file back from the equation book — read by whatever kept it with keep_bytes",
}


def _sources() -> list[Path]:
    return [p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts]


def test_every_file_declares_its_pathway_and_its_links():
    missing = []
    for path in _sources():
        missing += header_problems(path, ROOT)
    assert not missing, "\n".join(missing)


def test_every_part_carries_an_intention_note():
    """Each function and class says what it does and why it is here.

    Intention: this is the project standard that makes the tree self-describing.
    A docstring counts, and so does a comment above the definition — the point
    is that the reason exists in the file, not the form it takes.

    Scope: production files. A test states its intention in its NAME — the
    names in this tree are written as sentences for exactly that reason — and
    demanding a second statement above it would produce ceremony, not clarity.
    """
    bare = []
    for path in _sources():
        bare += bare_parts(path, ROOT)
    assert not bare, "no intention note on: " + ", ".join(bare)


def _code_only(text: str) -> str:
    """The file with its comments and its strings taken out.

    Intention: a name mentioned in a docstring is not a caller. Counting raw
    text let a part pass this rule because an unrelated sentence happened to
    use the word, which is exactly the ornament the rule exists to catch.
    """
    out = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type in (tokenize.COMMENT, tokenize.STRING):
                continue
            out.append(token.string)
    except tokenize.TokenError:
        return text
    return "\n".join(out)


def test_nothing_is_built_that_nothing_calls():
    """THE AUDIT'S FIRST RULE, MADE MECHANICAL.

    Intention: a public name that only its own tests ever mention is not a
    working part, it is a well-tested ornament. WARP accumulated 164 of them
    before anyone measured. Here the count starts at zero and the only way to
    add one is to declare it a door and say who will call it.
    """
    production = {}
    tests = []
    for path in _sources():
        text = path.read_text(encoding="utf-8")
        if "tests" in path.parts:
            tests.append(text)
        else:
            production[path] = text
    body = "\n".join(_code_only(text) for text in production.values())
    from collections import Counter
    word_counts = Counter(re.findall(r"\b[A-Za-z_]\w*\b", body))

    # Intention: HOW MANY TIMES THE NAME IS DEFINED, not once. A module
    # function and a method of the same name mask each other — two definitions
    # give two occurrences and the rule reads that as a caller. `obligations`
    # passed this way, defined twice and called by nothing but its tests.
    defined_times = {}
    for text in production.values():
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defined_times[node.name] = defined_times.get(node.name, 0) + 1

    orphans = []
    for path, text in production.items():
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if node.name.startswith("_") or node.name in DECLARED_DOORS:
                continue
            mentions = word_counts.get(node.name, 0)
            if mentions - defined_times[node.name] <= 0:
                orphans.append(f"{path.relative_to(ROOT)}::{node.name}")
    assert not orphans, (
        "built but never called in production: " + ", ".join(orphans) +
        " — wire it, delete it, or declare it a door with the caller that is coming"
    )


def test_the_eye_s_mirror_of_the_store_vocabulary_has_not_drifted():
    """A COPY NOBODY CHECKS IS DRIFT; A COPY SOMETHING CHECKS IS A BOUNDARY.

    Intention: the eye must be verifiable on its own — the gate's proof runner
    puts only one folder on the path — so it cannot import the store to learn
    the relation vocabulary and states it instead. That copy is only honest
    while something fails when it falls behind, and this is that something.
    Written on 2026-08-31, the day the eye stopped reaching into the old WARP
    package and became importable in this tree for the first time.
    """
    import ast as _ast

    bridge = (ROOT / "projects" / "behemoth_eye" / "apex" / "core" / "tag_bridge.py")
    if not bridge.is_file():
        return

    mirrored = None
    for node in _ast.parse(bridge.read_text(encoding="utf-8")).body:
        if isinstance(node, _ast.Assign) and any(
                getattr(t, "id", "") == "STORE_RELATIONS" for t in node.targets):
            mirrored = tuple(_ast.literal_eval(node.value))
    assert mirrored is not None, "the eye's bridge no longer states STORE_RELATIONS"

    from warp2.store.schema import RELATIONS as actual
    assert set(mirrored) == set(actual), (
        "the eye's mirror of the store's relations has drifted; "
        f"only in the mirror: {sorted(set(mirrored) - set(actual))}; "
        f"only in the store: {sorted(set(actual) - set(mirrored))}")


def _module_of(path: Path) -> str:
    """Intention: the dotted name a file is imported by."""
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def test_a_module_function_is_called_through_its_own_module():
    """THE SAME RULE, WITHOUT THE NAME COLLISIONS.

    Intention: found 2026-09-18. `overview.write`, `overview.model_text` and
    `runtime_audit.write` were called by nothing, and passed the rule above
    because other things in the tree are also called `write`. A top-level
    function counts as called only if its own module calls it, or a file
    that imports it from that module, or reaches it as `module.name`.
    """
    production = {p: p.read_text(encoding="utf-8") for p in _sources() if "tests" not in p.parts}
    trees = {p: ast.parse(t) for p, t in production.items()}

    # Pre-index all other files once instead of repeatedly walking 1.8M ASTs
    file_imports_from: dict[Path, dict[str, set[tuple[str, str]]]] = {}
    file_imports: dict[Path, set[tuple[str, str]]] = {}
    file_attrs: dict[Path, set[tuple[str, str]]] = {}

    for p, tree in trees.items():
        imp_from: dict[str, set[tuple[str, str]]] = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module:
                if n.module not in imp_from:
                    imp_from[n.module] = set()
                for a in n.names:
                    imp_from[n.module].add((a.name, a.asname or a.name))
        file_imports_from[p] = imp_from

        imp: set[tuple[str, str]] = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    imp.add((a.name, a.asname or a.name))
        file_imports[p] = imp

        attrs: set[tuple[str, str]] = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                attrs.add((n.value.id, n.attr))
        file_attrs[p] = attrs

    orphans = []
    for path, tree in trees.items():
        module = _module_of(path)
        short = module.rsplit(".", 1)[-1]
        own_code = _code_only(production[path])
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            name = node.name
            if name.startswith("_") or name in DECLARED_DOORS:
                continue
            if len(re.findall(r"\b%s\b" % re.escape(name), own_code)) > 1:
                continue
            reached = False
            parent = module.rsplit(".", 1)[0]
            for other in trees:
                if other == path:
                    continue
                # Intention: every name this file knows the module by,
                # including `import ... as M` and `from pkg import mod as m`.
                known = {short}
                if parent in file_imports_from[other]:
                    for mod_name, asname in file_imports_from[other][parent]:
                        if mod_name == short:
                            known.add(asname)
                for mod_name, asname in file_imports[other]:
                    if mod_name == module:
                        known.add(asname)
                if module in file_imports_from[other]:
                    if any(orig == name for orig, _asname in file_imports_from[other][module]):
                        reached = True
                if not reached:
                    if any((k, name) in file_attrs[other] for k in known):
                        reached = True
                if reached:
                    break
            if not reached:
                orphans.append(f"{path.relative_to(ROOT)}::{name}")
    assert not orphans, ("never called through its own module: " + ", ".join(orphans)
                         + " — wire it, delete it, or declare it a door")


def test_no_part_keeps_its_state_in_whatever_folder_it_was_started_in():
    """A STATE FOLDER IS NAMED, NEVER FOUND FROM THE CURRENT FOLDER.

    Intention: found 2026-09-18. `play_with_eye(state_dir="state")` and
    `from_name_or_canonical(state_dir="state")` meant "the folder the caller
    is in", so tests run from WARP3/ wrote their games into the LIVE state,
    and a fallback to `os.getcwd()/warp_state` did the same in the inflator.
    A parameter whose name says state may not default to a folder name, and
    nothing in warp2/ may build a path from the current folder.
    """
    found = []
    roots = [PACKAGE, ROOT / "projects"]
    for base in roots:
        for path in base.rglob("*.py"):
            if any(part.startswith(("_retired", "__pycache__", ".")) for part in path.parts):
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = node.args.args + node.args.kwonlyargs
                    defaults = ([None] * (len(node.args.args) - len(node.args.defaults))
                                + list(node.args.defaults) + list(node.args.kw_defaults))
                    for arg, default in zip(args, defaults):
                        if ("state" in arg.arg and isinstance(default, ast.Constant)
                                and isinstance(default.value, str) and default.value):
                            found.append(f"{path.relative_to(ROOT)}::{node.name}({arg.arg}={default.value!r})")
                if (base == PACKAGE and "tests" not in path.parts and isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute) and node.func.attr == "getcwd"):
                    found.append(f"{path.relative_to(ROOT)}: builds a path from os.getcwd()")
    assert not found, "state kept relative to the current folder: " + ", ".join(found)
