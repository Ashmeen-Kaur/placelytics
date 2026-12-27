"""Run the framework-free tests (ml/tests + backend/tests/test_logic.py) when pytest is not installed.

    python -m scripts.run_tests_lite
Prefer `python -m pytest`; this exists only for restricted environments.
"""
import importlib
import inspect
import pathlib
import sys
import tempfile
import types

sys.path[:0] = [".", "backend"]


def install_shim():
    pt = types.ModuleType("pytest")

    class Skip(Exception):
        pass

    def skip(m):
        raise Skip(m)

    def importorskip(n):
        if importlib.util.find_spec(n) is None:
            raise Skip(n)
        return importlib.import_module(n)

    class raises:
        def __init__(self, e): self.e = e
        def __enter__(self): return self
        def __exit__(self, t, v, tb):
            assert t is not None and issubclass(t, self.e), "did not raise"
            return True

    class approx:
        def __init__(self, v, abs=1e-6): self.v, self.a = v, abs
        def __eq__(self, o): return __builtins__["abs"](o - self.v) <= self.a if isinstance(__builtins__, dict) else abs_(o - self.v) <= self.a

    import builtins
    global abs_
    abs_ = builtins.abs
    pt.skip, pt.importorskip, pt.raises, pt.approx = skip, importorskip, raises, approx
    pt.fixture = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
    sys.modules["pytest"] = pt
    return Skip


def main():
    skip_exc = install_shim()
    passed = failed = skipped = 0
    for modname in ("ml.tests.test_ml", "ml.tests.test_governance", "tests.test_logic"):
        try:
            mod = importlib.import_module(modname if not modname.startswith("tests.") else "backend." + modname)
        except Exception:
            mod = importlib.import_module(modname)
        fixtures = {n: f for n, f in inspect.getmembers(mod, inspect.isfunction) if n in ("dataset", "bundle", "candidate")}
        cache = {}

        def get(n):
            if n == "tmp_path":
                return pathlib.Path(tempfile.mkdtemp())
            if n == "tmp_path_factory":
                return types.SimpleNamespace(mktemp=lambda x: pathlib.Path(tempfile.mkdtemp()))
            if n not in cache:
                f = fixtures[n]
                cache[n] = f(*[get(p) for p in inspect.signature(f).parameters])
            return cache[n]
        for n, f in inspect.getmembers(mod, inspect.isfunction):
            if not n.startswith("test_"):
                continue
            try:
                f(*[get(p) for p in inspect.signature(f).parameters])
                passed += 1
                print("PASS", modname, n)
            except skip_exc as e:
                skipped += 1
                print("SKIP", modname, n, e)
            except Exception as e:
                failed += 1
                print("FAIL", modname, n, repr(e))
    print(f"\n{passed} passed, {failed} failed, {skipped} skipped")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
