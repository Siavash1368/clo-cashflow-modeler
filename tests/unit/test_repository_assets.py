"""Infrastructure: notebooks, labs and editor configuration are well-formed and portable."""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.infrastructure

REPO = Path(__file__).resolve().parents[2]
EXPECTED_NOTEBOOKS = [
    "B01_Indenture_Reverse_Engineering",
    "B02_Document_Extraction",
    "B03_Collateral_and_Compliance",
    "B04_CLO_Cashflow_Engine",
    "B05_Validation_and_Reconciliation",
    "B06_Projections_and_Reporting",
]
LAB_SECTIONS = [
    "## 1. Concept",
    "## 2. Class under study",
    "## 3. Attributes and methods",
    "## 4. Formulas",
    "5. Numerical example",
    "6. Demonstration",
    "7. Expected output",
    "## 8. Explanation",
    "## 9. Source code",
    "## 10. Exercises",
]
PRIVATE_PATTERNS = [r"C:\\\\Users\\\\", r"C:/Users/", r"/home/\w+/", r"@yahoo\.", r"OneDrive"]


@pytest.mark.parametrize("name", EXPECTED_NOTEBOOKS)
def test_notebook_executed_cleanly_and_portable(name: str) -> None:
    nbformat = pytest.importorskip("nbformat")
    path = REPO / "notebooks" / f"{name}.ipynb"
    nb = nbformat.read(path, as_version=4)
    nbformat.validate(nb)
    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    assert code_cells, "notebook has no code"
    assert all(c.get("execution_count") for c in code_cells), "notebook not fully executed"
    for cell in code_cells:
        for out in cell.get("outputs", []):
            assert out.get("output_type") != "error", f"error output in {name}"
    text = path.read_text(encoding="utf-8")
    for pattern in PRIVATE_PATTERNS:
        assert not re.search(pattern, text), f"{name} contains a private/local path ({pattern})"


@pytest.mark.parametrize("name", ["settings.json", "launch.json", "tasks.json", "extensions.json"])
def test_vscode_json_is_valid_and_portable(name: str) -> None:
    text = (REPO / ".vscode" / name).read_text(encoding="utf-8")
    json.loads(text)
    assert "C:\\\\Users" not in text and "/Users/" not in text, "machine-specific path"


@pytest.mark.parametrize("lab", sorted((REPO / "labs").glob("L*.py")), ids=lambda p: p.name)
def test_lab_structure_and_execution(lab: Path) -> None:
    text = lab.read_text(encoding="utf-8")
    ast.parse(text)
    for section in LAB_SECTIONS:
        assert section in text, f"{lab.name} missing section {section!r}"
    assert not re.search(r"^\s*class\s+\w+", text, re.MULTILINE), "labs import classes"
    run = subprocess.run(
        [sys.executable, str(lab)], cwd=REPO, capture_output=True, text=True, timeout=300
    )
    assert run.returncode == 0, run.stderr[-800:]
    assert "all checks passed" in run.stdout


def test_ten_labs_exist() -> None:
    assert len(list((REPO / "labs").glob("L*.py"))) == 10
