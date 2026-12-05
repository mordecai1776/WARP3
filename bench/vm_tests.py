# WARP3/bench/vm_tests.py
#
# ============================================================================
#  Pathway   : WARP3/bench/vm_tests.py
#  Used by   : run by hand, on a machine without pytest:
#              python bench/vm_tests.py <test file> [<test file> ...]
#  Uses      : nothing of the warp - it stands in for pytest, and the tests
#              themselves import whatever they need.
#  Description:
#    A STAND-IN FOR PYTEST, FOR A MACHINE THAT HAS NONE. Claude's own Linux
#    machine (which reads this tree over a mount) has no pytest and no torch,
#    so a test file could not be run there at all without writing this again
#    every time. It gives a test function what it asks for: `tmp_path` (a new
#    folder), `monkeypatch` (setattr/setitem/setenv/delenv, undone after), a
#    `pytest` module with `fixture`, `raises`, `skip` and `mark.parametrize`,
#    and any fixture the file itself defines. It prints each test and how long
#    it took, then how many passed and failed.
#    IT IS NOT PYTEST AND PROVES NOTHING ON ITS OWN: the PC runs the real
#    suite (CHECK_FIXES.bat, run_tests.py). This is for finding what is broken
#    early, on the machine that is free.
#  User intention (Andrew's standing rule): every change gets tests, and they
#    are run before it is reported. This is how they get run on the machine
#    that has no pytest.
# ============================================================================
"""A small stand-in for pytest, for running a test file on a machine without it."""
from __future__ import annotations

import inspect
import os
import sys
import tempfile
import time
import traceback
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for where in (ROOT, ROOT / "projects", ROOT / "projects" / "behemoth_eye"):
    sys.path.insert(0, str(where))


class Skipped(Exception):
    """Intention: a test that said it cannot run here."""


def _pytest_module() -> types.ModuleType:
    """Intention: the pieces of pytest the warp's tests actually ask for."""
    made = types.ModuleType("pytest")

    def fixture(*args, **_kinds):
        """Intention: `@pytest.fixture`, with or without () - the function is only marked, so the runner below
        knows to call it and hand its answer to the tests that name it."""
        def mark(f):
            """Intention: the mark itself, put on the function and the function handed back unchanged."""
            f._is_fixture = True
            return f
        return mark(args[0]) if args and callable(args[0]) else mark

    class Raises:
        """Intention: `with pytest.raises(...)`."""

        def __init__(self, expected) -> None:
            """Intention: the kind of error the block is meant to raise."""
            self.expected = expected

        def __enter__(self):
            """Intention: the object the `as` names, which the test then reads `.value` off."""
            self.value = None
            return self

        def __exit__(self, kind, value, trace):
            """Intention (2026-12-01): the error itself kept on `.value`, as pytest does. Without it every test
            that reads the message of what it caught - `assert "..." in str(caught.value)` - failed here with an
            AttributeError and read as a real failure (measured on test_agreement.py)."""
            if kind is None:
                raise AssertionError("did not raise")
            self.value = value
            return issubclass(kind, self.expected)

    def skipif(condition, reason="", **_kinds):
        """Intention: `@pytest.mark.skipif(...)` - the test is skipped when the condition holds, and the stand-in
        says why, the way pytest would. Met 2026-11-30: a file the stand-in could not even read because it asks
        for this at import time."""
        def mark(f):
            """Intention: the test as it was when the condition does not hold; else one that only says it was skipped."""
            if condition:
                def skipped(*_a, **_k):
                    """Intention: stands in for the test and raises the skip, with the reason given."""
                    raise Skipped(reason or "skipif")
                skipped.__name__ = getattr(f, "__name__", "skipped")
                skipped.__doc__ = getattr(f, "__doc__", None)
                return skipped
            return f
        return mark

    class Approx:
        """Intention: `== pytest.approx(x)` - near enough, by the same relative nearness pytest uses."""

        def __init__(self, about, rel=None, abs=None) -> None:
            """Intention: the value to be near, and how near counts (relative and absolute), as pytest takes them."""
            self.about, self.rel, self.near = about, rel, abs

        def _close(self, mine, theirs) -> bool:
            """Intention: whether two numbers are near enough - pytest's own rule and its own two nearnesses when
            none is given."""
            near = self.near if self.near is not None else 1e-12
            rel = self.rel if self.rel is not None else 1e-6
            return abs(float(mine) - float(theirs)) <= max(near, rel * abs(float(theirs)))

        def __eq__(self, other) -> bool:
            """Intention: `==` against a number, a list or a dict of numbers - each one near its own."""
            if isinstance(self.about, (list, tuple)):
                return (len(other) == len(self.about)
                        and all(self._close(a, b) for a, b in zip(other, self.about)))
            if isinstance(self.about, dict):
                return (set(other) == set(self.about)
                        and all(self._close(other[k], self.about[k]) for k in self.about))
            return self._close(other, self.about)

        def __repr__(self) -> str:
            """Intention: how it reads in a failed assert, so the failure says what was expected."""
            return f"approx({self.about!r})"

    made.fixture = fixture
    made.raises = lambda expected, **_kinds: Raises(expected)
    made.skip = lambda why="": (_ for _ in ()).throw(Skipped(why))
    made.approx = lambda about, rel=None, abs=None: Approx(about, rel, abs)
    made.importorskip = _import_or_skip
    # Intention (2026-11-30): a mark the tests use must be here or the FILE will not import, which reads as a
    # broken test file when nothing is wrong with it. parametrize runs the first set of values; skipif is honoured;
    # anything else is a mark that only labels a test, so it passes the test through untouched.
    made.mark = _Marks(skipif)
    return made


def _outside_the_tree(name) -> bool:
    """Intention: whether a missing module's top name belongs to the warp's own tree (then it is a real fault) or
    comes from outside it (then this machine simply has not got it)."""
    top = str(name or "").split(".")[0]
    if not top:
        return False
    here = Path(__file__).resolve().parent.parent
    return not ((here / top).is_dir() or (here / f"{top}.py").is_file()
                or (here / "projects" / top).is_dir())


def _parametrize(names, values, **_kinds):
    """Intention: `@pytest.mark.parametrize` - the names and every set of values kept ON the test, so the runner
    below runs the test once for each set, as pytest does. Met 2026-11-30: a parametrized test the stand-in could
    only call with no arguments at all, which read as a failure when nothing was wrong with it."""
    wanted = [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)

    def mark(f):
        """Intention: every set of values kept on the test, each as {name: value}; sets from a mark put on
        before this one stay after them."""
        sets = [v if isinstance(v, (list, tuple)) else (v,) for v in values]
        f._sets = [dict(zip(wanted, one)) for one in sets] + list(getattr(f, "_sets", []))
        return f
    return mark


def _import_or_skip(name: str, reason: str = ""):
    """Intention: `pytest.importorskip` - the module, or the test skipped when this machine has not got it."""
    import importlib
    try:
        return importlib.import_module(name)
    except ImportError:
        raise Skipped(reason or f"no {name} here")


class _Marks:
    """Intention: `pytest.mark` - the marks the warp's tests use, and a pass-through for every other mark, so a
    mark nobody taught the stand-in cannot stop a file from being read."""

    def __init__(self, skipif) -> None:
        """Intention: the two marks that change how a test runs - skipif and parametrize; every other mark is
        answered by __getattr__."""
        self.skipif = skipif
        self.parametrize = _parametrize

    def __getattr__(self, name):
        """Intention: any other mark labels a test and changes nothing - with or without ()."""
        passes = lambda f: f  # noqa: E731 - a mark that only labels
        made = lambda *_a, **_k: passes  # noqa: E731
        made.__call__ = made
        return _PassingMark()


class _PassingMark:
    """Intention: a mark that does nothing, used bare (@pytest.mark.slow) or called (@pytest.mark.slow(...))."""

    def __call__(self, *args, **_kinds):
        """Intention: bare on a test gives the test back; called gives back a mark that does."""
        if args and callable(args[0]) and not _kinds:
            return args[0]
        return lambda f: f


sys.modules["pytest"] = _pytest_module()


class Patch:
    """Intention: `monkeypatch` - every change kept so it can be undone after the test."""

    def __init__(self) -> None:
        """Intention: nothing changed yet."""
        self.undo_list: list = []

    def setattr(self, target, name, value=None, raising=True) -> None:
        """Intention: one attribute set, by object or by its dotted name."""
        if isinstance(target, str):
            import importlib
            where, _, last = target.rpartition(".")
            try:
                found = importlib.import_module(where)
            except ModuleNotFoundError:
                head, _, tail = where.rpartition(".")
                found = getattr(importlib.import_module(head), tail)
            target, name, value = found, last, name
        self.undo_list.append((target, name, getattr(target, name, None), hasattr(target, name)))
        setattr(target, name, value)

    def setitem(self, table, key, value) -> None:
        """Intention: one key of a table set."""
        self.undo_list.append((table, key, table.get(key), key in table, True))
        table[key] = value

    def setenv(self, name, value) -> None:
        """Intention: one setting of the environment set."""
        self.setitem(os.environ, name, str(value))

    def delenv(self, name, raising=False) -> None:
        """Intention: one setting of the environment taken away."""
        if name in os.environ:
            self.undo_list.append((os.environ, name, os.environ[name], True, True))
            del os.environ[name]

    def undo(self) -> None:
        """Intention: everything put back as it was, newest first."""
        for row in reversed(self.undo_list):
            if len(row) == 5:
                table, key, old, had, _ = row
                if had:
                    table[key] = old
                elif key in table:
                    del table[key]
            else:
                target, name, old, had = row
                if had:
                    setattr(target, name, old)
                else:
                    try:
                        delattr(target, name)
                    except Exception:  # fault: ok - nothing to take away is nothing to put back
                        pass
        self.undo_list = []


_MADE: list = []   # Intention: every temp folder this run made, so all are taken away when the run ends.


def _temp_home() -> Path:
    """Intention (BUILD_LOG 2547; Andrew, 2026-12-02 20:33: "why is the code bloated with temp files"): WHERE TEST
    FOLDERS GO, AND NEVER THE TREE. tempfile falls back to the folder it is run from when the machine's own temp
    folders cannot be written, and this VM's disk is full - so on 2026-12-01 a run from the tree's root left 188
    test folders (511 files, 22 of them .py) in the root. The home is TMPDIR when set, else the memory disk; a home
    inside the tree is refused, said, and the run stops."""
    import os
    home = Path(os.environ.get("TMPDIR") or ("/dev/shm" if Path("/dev/shm").is_dir() else tempfile.gettempdir()))
    tree = Path(__file__).resolve().parents[1]
    if home.resolve() == tree or tree in home.resolve().parents:
        raise SystemExit(f"test folders would be made inside the tree ({home}); set TMPDIR to a folder outside it")
    return home


def _clear_made() -> None:
    """Intention: the temp folders of this run taken away (they are not in the tree, so this is the VM's own disk)."""
    import shutil
    while _MADE:
        shutil.rmtree(_MADE.pop(), ignore_errors=True)


def _folder() -> Path:
    """Intention: a new folder for a test that asks for `tmp_path`, outside the tree, taken away at the end."""
    import atexit
    if not _MADE:
        atexit.register(_clear_made)
    made = Path(tempfile.mkdtemp(dir=str(_temp_home())))
    _MADE.append(made)
    return made


def run(path, only: str = "") -> int:
    """Intention: one test file run; how many failed."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[Path(path).stem] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        print(f"COULD NOT READ {Path(path).name}", flush=True)
        traceback.print_exc(limit=3)
        return 1
    fixtures = {name: f for name, f in vars(module).items() if getattr(f, "_is_fixture", False)}
    passed = failed = skipped = 0
    for name in sorted(vars(module)):
        test = vars(module)[name]
        if not (name.startswith("test_") and callable(test)) or (only and only not in name):
            continue
        # Intention (2026-11-30): a parametrized test is run once for each set of values, named by its set, the
        # way pytest reports it; a plain test has one empty set.
        for given in (getattr(test, "_sets", None) or [{}]):
            passed, failed, skipped = _one(test, name, given, fixtures, passed, failed, skipped)
    print(f"== {Path(path).name}: {passed} passed, {failed} failed, {skipped} skipped", flush=True)
    return failed


def _one(test, name: str, given: dict, fixtures: dict, passed: int, failed: int, skipped: int) -> tuple:
    """Intention: one run of one test with one set of values - what it asks for made, the run timed and said, and
    the three counts handed back."""
    if True:
        said = name if not given else f"{name}[{','.join(str(v) for v in given.values())}]"
        asked, patch, ready = dict(given), None, True
        for wanted in inspect.signature(test).parameters:
            if wanted in asked:
                continue
            if wanted == "monkeypatch":
                patch = Patch()
                asked[wanted] = patch
            elif wanted == "tmp_path":
                asked[wanted] = _folder()
            elif wanted in fixtures:
                maker, gives = fixtures[wanted], {}
                for needs in inspect.signature(maker).parameters:
                    if needs == "tmp_path":
                        gives[needs] = _folder()
                    elif needs == "monkeypatch":
                        patch = Patch()
                        gives[needs] = patch
                    elif needs in fixtures:
                        gives[needs] = fixtures[needs]()
                try:
                    asked[wanted] = maker(**gives)
                except Skipped as why:
                    print(f"  skipped {said}: {why}", flush=True)
                    skipped += 1
                    ready = False
                    break
        if not ready:
            return passed, failed, skipped
        began = time.monotonic()
        try:
            test(**asked)
            passed += 1
            print(f"  ok {said} ({time.monotonic() - began:.1f}s)", flush=True)
        except Skipped as why:
            skipped += 1
            print(f"  skipped {said}: {why}", flush=True)
        except ModuleNotFoundError as missing:
            # Intention (2026-11-30): a module from OUTSIDE the tree that this machine has not got (torch here) is
            # not a broken test - it is work this machine cannot check, which is what this stand-in exists to tell
            # apart. A missing module whose top name IS in the tree is a real fault and still fails, so a mistyped
            # import inside the warp cannot hide here.
            if _outside_the_tree(missing.name):
                skipped += 1
                print(f"  skipped {said}: no {missing.name} on this machine", flush=True)
            else:
                failed += 1
                print(f"FAILED {said}", flush=True)
                traceback.print_exc(limit=4)
        except Exception:
            failed += 1
            print(f"FAILED {said}", flush=True)
            traceback.print_exc(limit=4)
        finally:
            if patch is not None:
                patch.undo()
        return passed, failed, skipped


def main(paths: list) -> int:
    """Intention: every file given, then the whole count; what comes back is how many failed."""
    failed = sum(run(path) for path in paths)
    print(f"TOTAL FAILED {failed}", flush=True)
    return failed


if __name__ == "__main__":
    raise SystemExit(1 if main(sys.argv[1:]) else 0)
