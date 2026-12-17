"""Loading loan-level collateral data into domain objects.

Column schema: docs/DATA_DICTIONARY.md §Loan tape. Required columns are listed
in :data:`REQUIRED_COLUMNS`; optional ones default to ``None``.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from clo_modeler.collateral.loan import CCC_RATINGS, Loan, LoanState, LoanTerms
from clo_modeler.collateral.pool import CollateralPool
from clo_modeler.compliance.metrics import ILLUSTRATIVE_RATING_FACTORS
from clo_modeler.core.conventions import DayCountConvention, RateType, add_months
from clo_modeler.core.provenance import VerificationStatus
from clo_modeler.exceptions import DataExtractionError

REQUIRED_COLUMNS = (
    "loan_id",
    "obligor",
    "rate_type",
    "maturity_date",
    "original_par",
    "current_par",
    "day_count",
)
OPTIONAL_COLUMNS = (
    "industry",
    "country",
    "lien",
    "spread_bps",
    "fixed_coupon",
    "reference_rate_floor",
    "payment_frequency_months",
    "purchase_price",
    "rating_sp",
    "rating_fitch",
    "agency_recovery_rate",
    "is_cov_lite",
    "acquisition_date",
    "amortization_rate_annual",
    "data_status",
)


def _none(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def _to_date(value: Any) -> date | None:
    value = _none(value)
    if value is None or isinstance(value, date):
        return value
    return pd.Timestamp(value).date()


class CollateralDataLoader:
    """Reads a collateral schedule (loan tape) and builds a ``CollateralPool``.

    No authentic loan-level schedule for MFIC Bethesda CLO 2 has been obtained.
    The loader therefore requires the caller to declare the provenance of the
    file; a file whose rows are labelled synthetic can never be loaded as
    VERIFIED transaction data.

    Attributes:
        path: CSV / Parquet / XLSX file.
        provenance: VERIFIED, PROXY or SYNTHETIC.
    """

    def __init__(self, path: Path, provenance: VerificationStatus) -> None:
        self.path = Path(path)
        self.provenance = VerificationStatus(provenance)

    def read(self) -> pd.DataFrame:
        """Read the raw file into a DataFrame with standardised column names."""
        if not self.path.is_file():
            raise DataExtractionError(f"collateral file not found: {self.path}")
        suffix = self.path.suffix.lower()
        if suffix == ".csv":
            frame = pd.read_csv(self.path)
        elif suffix == ".parquet":
            frame = pd.read_parquet(self.path)
        elif suffix in {".xlsx", ".xls"}:
            frame = pd.read_excel(self.path)
        else:
            raise DataExtractionError(f"unsupported collateral file type: {suffix}")
        frame.columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
        for column in OPTIONAL_COLUMNS:
            if column not in frame.columns:
                frame[column] = None
        return frame

    def validate(self, frame: pd.DataFrame) -> list[str]:
        """Return data-quality issues (missing fields, bad ranges, duplicates)."""
        issues: list[str] = []
        missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
        if missing:
            return [f"missing required columns: {missing}"]
        dupes = frame["loan_id"][frame["loan_id"].duplicated()].tolist()
        if dupes:
            issues.append(f"duplicate loan_id values: {dupes[:5]}")
        for idx, row in frame.iterrows():
            lid = row["loan_id"]
            if float(row["original_par"]) < 0 or float(row["current_par"]) < 0:
                issues.append(f"{lid}: negative par")
            if float(row["current_par"]) > float(row["original_par"]) + 1e-6:
                issues.append(f"{lid}: current_par exceeds original_par")
            rate_type = str(row["rate_type"]).lower()
            if rate_type not in {"fixed", "floating"}:
                issues.append(f"{lid}: unknown rate_type {row['rate_type']!r}")
            if rate_type == "floating" and _none(row.get("spread_bps")) is None:
                issues.append(f"{lid}: floating loan without spread_bps")
            if rate_type == "fixed" and _none(row.get("fixed_coupon")) is None:
                issues.append(f"{lid}: fixed loan without fixed_coupon")
            try:
                DayCountConvention(str(row["day_count"]))
            except ValueError:
                issues.append(f"{lid}: unknown day_count {row['day_count']!r}")
            rating = _none(row.get("rating_sp"))
            if rating is not None and rating not in ILLUSTRATIVE_RATING_FACTORS:
                issues.append(f"{lid}: unknown rating {rating!r}")
            price = _none(row.get("purchase_price"))
            if price is not None and not 0 < float(price) <= 2:
                issues.append(f"{lid}: purchase_price {price} not a fraction of par")
            rr = _none(row.get("agency_recovery_rate"))
            if rr is not None and not 0 <= float(rr) <= 1:
                issues.append(f"{lid}: agency_recovery_rate out of range")
            if _to_date(row["maturity_date"]) is None:
                issues.append(f"{lid}: missing maturity_date")
            del idx
        statuses = set(frame["data_status"].dropna().astype(str))
        if self.provenance is VerificationStatus.VERIFIED and "synthetic" in statuses:
            issues.append("file rows are labelled synthetic but provenance VERIFIED was declared")
        return issues

    @staticmethod
    def _amortization(
        original_par: float, rate: float | None, start: date | None, maturity: date, freq: int
    ) -> tuple[tuple[date, float], ...]:
        if not rate or start is None:
            return ()
        schedule = []
        k = 1
        instalment = original_par * rate * freq / 12.0
        total = 0.0
        while True:
            d = add_months(start, k * freq)
            if d >= maturity or total + instalment > original_par:
                break
            schedule.append((d, instalment))
            total += instalment
            k += 1
        return tuple(schedule)

    def to_pool(self, frame: pd.DataFrame) -> CollateralPool:
        """Build ``Loan`` objects and a ``CollateralPool`` from a validated frame."""
        issues = self.validate(frame)
        if issues:
            raise DataExtractionError("collateral data failed validation:\n- " + "\n- ".join(issues))
        loans = []
        for row in frame.to_dict(orient="records"):
            rate_type = RateType(str(row["rate_type"]).lower())
            maturity = _to_date(row["maturity_date"])
            assert maturity is not None
            freq = int(_none(row.get("payment_frequency_months")) or 3)
            acquisition = _to_date(row.get("acquisition_date"))
            original = float(row["original_par"])
            terms = LoanTerms(
                loan_id=str(row["loan_id"]),
                obligor=str(row["obligor"]),
                original_par=original,
                maturity_date=maturity,
                rate_type=rate_type,
                spread_bps=(
                    float(row["spread_bps"]) if rate_type is RateType.FLOATING else None
                ),
                fixed_coupon=(
                    float(row["fixed_coupon"]) if rate_type is RateType.FIXED else None
                ),
                reference_rate_floor=(
                    float(row["reference_rate_floor"])
                    if _none(row.get("reference_rate_floor")) is not None
                    else None
                ),
                day_count=DayCountConvention(str(row["day_count"])),
                payment_frequency_months=freq,
                industry=_none(row.get("industry")),
                rating_sp=_none(row.get("rating_sp")),
                rating_fitch=_none(row.get("rating_fitch")),
                is_senior_secured=(_none(row.get("lien")) or "first_lien") == "first_lien",
                lien=_none(row.get("lien")),
                is_cov_lite=bool(_none(row.get("is_cov_lite")) or False),
                country=_none(row.get("country")),
                purchase_price=float(_none(row.get("purchase_price")) or 1.0),
                acquisition_date=acquisition,
                agency_recovery_rate=(
                    float(row["agency_recovery_rate"])
                    if _none(row.get("agency_recovery_rate")) is not None
                    else None
                ),
                amortization=self._amortization(
                    original,
                    _none(row.get("amortization_rate_annual")),
                    acquisition,
                    maturity,
                    freq,
                ),
                data_status=self.provenance,
            )
            rating = terms.rating_sp
            state = LoanState(
                current_par=float(row["current_par"]),
                market_price=0.75 if rating in CCC_RATINGS else 1.0,
            )
            loans.append(Loan(terms, state))
        return CollateralPool(loans)

    def load(self) -> CollateralPool:
        """``read`` -> ``validate`` -> ``to_pool`` in one call."""
        return self.to_pool(self.read())


__all__ = ["OPTIONAL_COLUMNS", "REQUIRED_COLUMNS", "CollateralDataLoader"]
