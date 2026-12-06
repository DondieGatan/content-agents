"""Static checks on the code itself (no linter is installed): a name that nothing defines fails only when its line runs, so it is looked for
here, and a handler that swallows every error without a word is not allowed (use trace.note so the log shows it)."""
import ast
import builtins
import glob
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the Blender files are put together with exec() (the engine, the toys, a part's own file), so their names only exist at run time
FILES = sorted(p for p in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)
               if not any(part in p.replace(ROOT, "").split(os.sep) for part in ("blender", "stories", "data", ".git", "__pycache__", "node_modules")))
KNOWN = set(dir(builtins)) | {"__file__", "__name__"}


def _tree(path):
    return ast.parse(open(path, encoding="utf-8").read(), path)


def undefined_names(tree):
    bound = set(KNOWN)
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            bound.add(n.name)
        elif isinstance(n, ast.arg):
            bound.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            bound.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            bound.update((a.asname or a.name).split(".")[0] for a in n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound.add(n.name)
    return sorted({(n.id, n.lineno) for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in bound})


@pytest.mark.parametrize("path", FILES, ids=lambda p: os.path.relpath(p, ROOT))
def test_no_name_is_used_that_nothing_defines(path):
    assert undefined_names(_tree(path)) == []


def test_the_checker_finds_a_missing_name():
    assert undefined_names(ast.parse("def f():\n    return missing_name + 1\n")) == [("missing_name", 2)]


def test_no_handler_swallows_every_error_in_silence():
    bad = []
    for path in FILES:
        if os.sep + "tests" + os.sep in path:
            continue
        for n in ast.walk(_tree(path)):
            if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
                caught = ast.unparse(n.type) if n.type else ""
                if caught in ("", "Exception", "BaseException"):
                    bad.append(f"{os.path.relpath(path, ROOT)}:{n.lineno}")
    assert bad == [], "use trace.note(...) in these: " + ", ".join(bad)
