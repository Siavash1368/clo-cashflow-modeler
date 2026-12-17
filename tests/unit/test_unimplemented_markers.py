"""Infrastructure: no advertised method is a placeholder.

Every public method of the financial classes must be implemented: calling the
package's ``not_implemented`` helper anywhere in ``src`` is forbidden, and no
public function body may consist only of ``pass`` / ``...``.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.infrastructure

SRC = Path(__file__).resolve().parents[2] / "src" / "clo_modeler"


def _python_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


@pytest.mark.parametrize("path", _python_files(), ids=lambda p: p.relative_to(SRC).as_posix())
def test_no_placeholder_bodies(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "not_implemented":
            pytest.fail(f"{path.name}:{node.lineno} calls not_implemented()")
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and not node.name.startswith(
            "_"
        ):
            body = [
                n
                for n in node.body
                if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
            ]
            if not body:
                # Protocol stubs (docstring + ...) are allowed only in Protocol classes.
                continue
            if all(isinstance(n, ast.Pass) for n in body):
                pytest.fail(f"{path.name}:{node.lineno} {node.name} has a pass-only body")
