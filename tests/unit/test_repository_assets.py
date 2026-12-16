"""Infrastructure: notebooks, VS Code config and labs are well-formed."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.infrastructure

EXPECTED_NOTEBOOKS = [
    "B01_Indenture_Reverse_Engineering",
    "B02_Document_Extraction",
    "B03_Collateral_and_Compliance",
    "B04_CLO_Cashflow_Engine",
    "B05_Validation_and_Reconciliation",
    "B06_Projections_and_Reporting",
]

LAB_SECTIONS = [
    "Financial intuition",
    "Contractual source provision",
    "Mathematical definition",
    "Import the relevant class",
    "Examine attributes and interfaces",
    "Worked numerical example",
    "Method implementation exercise",
    "Independent validation",
    "Interview questions",
    "Learning notes",
]


@pytest.mark.parametrize("name", EXPECTED_NOTEBOOKS)
def test_notebook_is_valid(repo_root: Path, name: str) -> None:
    nbformat = pytest.importorskip("nbformat")
    nb = nbformat.read(repo_root / "notebooks" / f"{name}.ipynb", as_version=4)
    nbformat.validate(nb)
    assert all(not c.get("outputs") for c in nb.cells if c.cell_type == "code")


@pytest.mark.parametrize("name", ["settings.json", "launch.json", "tasks.json", "extensions.json"])
def test_vscode_json_is_valid_and_portable(repo_root: Path, name: str) -> None:
    text = (repo_root / ".vscode" / name).read_text(encoding="utf-8")
    json.loads(text)
    assert "C:\\\\Users" not in text and "/Users/" not in text, "machine-specific path"


@pytest.mark.parametrize("lab", sorted((Path(__file__).parents[2] / "labs").glob("L*.py")))
def test_lab_structure(lab: Path) -> None:
    text = lab.read_text(encoding="utf-8")
    ast.parse(text)  # syntactically valid
    for section in LAB_SECTIONS:
        assert section in text, f"{lab.name} missing section {section!r}"
    assert not re.search(r"^\s*class\s+\w+", text, re.MULTILINE), (
        "labs must import classes, not redefine them"
    )


def test_ten_labs_exist(repo_root: Path) -> None:
    assert len(list((repo_root / "labs").glob("L*.py"))) == 10
