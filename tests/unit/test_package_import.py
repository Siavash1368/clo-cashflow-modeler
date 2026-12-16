"""Infrastructure: the package and every module import cleanly."""

from __future__ import annotations

import importlib
import pkgutil

import pytest

import clo_modeler

pytestmark = pytest.mark.infrastructure

EXPECTED_CLASSES = {
    "core": [
        "DealTerms",
        "TransactionState",
        "ScenarioAssumptions",
        "PeriodCashflows",
        "SimulationResult",
    ],
    "collateral": ["LoanTerms", "LoanState", "Loan", "CollateralPool", "CollateralCashflowEngine"],
    "liabilities": [
        "TrancheTerms",
        "TrancheState",
        "Tranche",
        "CapitalStructure",
        "TransactionAccounts",
    ],
    "compliance": [
        "PortfolioMetrics",
        "ConcentrationTests",
        "EligibilityTests",
        "CollateralQualityTests",
    ],
    "coverage": ["CollateralAdjustments", "OCTest", "ICTest"],
    "waterfall": ["PaymentRule", "InterestWaterfall", "PrincipalWaterfall", "EnforcementWaterfall"],
    "lifecycle": ["ReinvestmentManager", "TransactionEvent"],
    "engine": ["CLOEngine", "SimulationRunner"],
    "extraction": ["HTMLDocumentParser", "RegexExtractor", "AIExtractor"],
    "data": ["CollateralDataLoader", "TransactionSnapshot"],
    "validation": ["FinancialValidator", "ContractualValidator", "ReconciliationEngine"],
    "analytics": ["TrancheAnalytics", "ScenarioRunner", "ReportGenerator"],
}


def _all_modules() -> list[str]:
    return sorted(
        m.name for m in pkgutil.walk_packages(clo_modeler.__path__, prefix="clo_modeler.")
    )


def test_package_has_version() -> None:
    assert isinstance(clo_modeler.__version__, str)
    assert clo_modeler.__version__


def test_subpackage_list_matches_expected() -> None:
    assert set(clo_modeler.SUBPACKAGES) == set(EXPECTED_CLASSES)


@pytest.mark.parametrize("module_name", _all_modules())
def test_every_module_imports(module_name: str) -> None:
    importlib.import_module(module_name)


@pytest.mark.parametrize(
    ("subpackage", "class_name"),
    [(sp, c) for sp, classes in EXPECTED_CLASSES.items() for c in classes],
)
def test_planned_class_is_exported(subpackage: str, class_name: str) -> None:
    module = importlib.import_module(f"clo_modeler.{subpackage}")
    assert hasattr(module, class_name), f"clo_modeler.{subpackage} does not export {class_name}"
    assert class_name in module.__all__
