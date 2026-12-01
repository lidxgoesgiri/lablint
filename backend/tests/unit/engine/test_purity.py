"""engine/ and explain/ stay pure (ADR-2, ADR-7).

No eval, no file, network, database or LLM access.
"""

import ast
from pathlib import Path

import pytest

import lablint.engine
import lablint.explain

FORBIDDEN_CALLS = {
    "eval",
    "exec",
    "compile",
    "open",
    "__import__",
    "sympify",
    "parse_expr",
    "lambdify",
    "input",
}
FORBIDDEN_ATTRS = {"eval", "exec", "sympify", "parse_expr", "lambdify", "urlopen"}
FORBIDDEN_IMPORTS = {
    "os",
    "io",
    "socket",
    "subprocess",
    "shutil",
    "pathlib",
    "urllib",
    "http",
    "requests",
    "httpx",
    "sqlalchemy",
    "openai",
    "pickle",
    "tempfile",
    "lablint.api",
    "lablint.db",
    "lablint.services",
    "lablint.jobs",
    "lablint.extraction",
    "lablint.storage",
    "sympy.parsing",
}
SOURCES = sorted(
    p
    for pkg in (lablint.engine, lablint.explain)
    for p in Path(pkg.__file__ or "").parent.rglob("*.py")
)


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_no_eval_or_io(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in FORBIDDEN_CALLS, (
                    f"{path.name}:{node.lineno} calls {node.func.id}"
                )
            elif isinstance(node.func, ast.Attribute):  # re.compile is fine, sympy.sympify is not
                assert node.func.attr not in FORBIDDEN_ATTRS, (
                    f"{path.name}:{node.lineno} calls {node.func.attr}"
                )
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
            )
            for module in modules:
                assert not any(
                    module == f or module.startswith(f + ".") for f in FORBIDDEN_IMPORTS
                ), f"{path.name}:{node.lineno} imports {module}"
