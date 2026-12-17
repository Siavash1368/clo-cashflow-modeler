"""Point-in-time, versioned snapshots of a transaction's data.

A snapshot captures what a trustee report (or an illustrative stand-in) says
about the transaction on a reporting date: loan-level balances, note balances,
deferred interest and account cash. :meth:`TransactionSnapshot.apply_to_state`
updates the *mutable* state from a snapshot without touching the immutable
contractual terms — the separation that lets a monthly data refresh update a
projection without rewriting the deal model.

Storage: one JSON file per snapshot (``<deal>__<date>.json``) containing the
payload and a SHA-256 content hash for change detection.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from clo_modeler.core.state import TransactionState
from clo_modeler.exceptions import ConfigurationError, StateIntegrityError


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))


@dataclass(slots=True)
class TransactionSnapshot:
    """A versioned record of a transaction's data as of a reporting date.

    Attributes:
        deal_id: Deal identifier.
        as_of_date: Reporting / determination date.
        source_ids: Source register ids the snapshot was built from.
        provenance: ``"verified"``, ``"proxy"`` or ``"synthetic"`` (illustrative).
        created_at: When the snapshot was created.
        payload: ``{"loans": {loan_id: {...}}, "tranches": {id: {...}},
            "accounts": {...}, "period": int}``.
        content_hash: SHA-256 of the canonical payload.
    """

    deal_id: str
    as_of_date: date
    source_ids: list[str] = field(default_factory=list)
    provenance: str = "synthetic"
    created_at: datetime | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    content_hash: str | None = None

    def __post_init__(self) -> None:
        if self.provenance not in {"verified", "proxy", "synthetic"}:
            raise ValueError("provenance must be verified, proxy or synthetic")
        if self.content_hash is None and self.payload:
            self.content_hash = self.compute_hash()

    def compute_hash(self) -> str:
        """SHA-256 of the canonical JSON payload."""
        return hashlib.sha256(_canonical(self.payload).encode("utf-8")).hexdigest()

    @classmethod
    def from_state(
        cls,
        deal_id: str,
        state: TransactionState,
        *,
        provenance: str = "synthetic",
        source_ids: list[str] | None = None,
    ) -> TransactionSnapshot:
        """Capture the balances of a simulated state (e.g. to create an
        illustrative 'trustee report')."""
        payload = {
            "period": state.period,
            "last_determination_date": (
                state.last_determination_date.isoformat() if state.last_determination_date else None
            ),
            "loans": {
                loan.loan_id: {
                    "current_par": loan.state.current_par,
                    "defaulted_par": loan.state.defaulted_par,
                    "rating_sp": loan.rating_sp,
                    "market_price": loan.state.market_price,
                }
                for loan in state.pool
            },
            "tranches": {
                t.tranche_id: {
                    "current_balance": t.state.current_balance,
                    "deferred_interest": t.state.deferred_interest,
                    "interest_shortfall": t.state.interest_shortfall,
                }
                for t in state.capital_structure
            },
            "accounts": dict(state.accounts.balances),
        }
        return cls(
            deal_id=deal_id,
            as_of_date=state.as_of_date,
            source_ids=list(source_ids or []),
            provenance=provenance,
            created_at=datetime.now(UTC),
            payload=payload,
        )

    def save(self, directory: Path) -> Path:
        """Persist as JSON in ``directory``; return the file path."""
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.deal_id}__{self.as_of_date.isoformat()}.json"
        record = {
            "deal_id": self.deal_id,
            "as_of_date": self.as_of_date.isoformat(),
            "source_ids": self.source_ids,
            "provenance": self.provenance,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "content_hash": self.compute_hash(),
            "payload": self.payload,
        }
        path.write_text(json.dumps(record, indent=2, sort_keys=True, default=str), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path) -> TransactionSnapshot:
        """Load a saved snapshot and verify its content hash."""
        record = json.loads(Path(path).read_text(encoding="utf-8"))
        snap = cls(
            deal_id=record["deal_id"],
            as_of_date=date.fromisoformat(record["as_of_date"]),
            source_ids=record.get("source_ids", []),
            provenance=record.get("provenance", "synthetic"),
            created_at=datetime.fromisoformat(record["created_at"]) if record.get("created_at") else None,
            payload=record["payload"],
        )
        if record.get("content_hash") and record["content_hash"] != snap.compute_hash():
            raise ConfigurationError(f"snapshot {path} content hash mismatch (file altered?)")
        return snap

    def diff(self, other: TransactionSnapshot, tolerance: float = 0.01) -> dict[str, Any]:
        """Field-level differences between two snapshots.

        Returns ``{"loans_added", "loans_removed", "changes": [(path, old, new)]}``.
        """
        changes: list[tuple[str, Any, Any]] = []
        for group in ("tranches", "accounts"):
            a, b = self.payload.get(group, {}), other.payload.get(group, {})
            for key in sorted(set(a) | set(b)):
                va, vb = a.get(key), b.get(key)
                if isinstance(va, dict) or isinstance(vb, dict):
                    for sub in sorted(set(va or {}) | set(vb or {})):
                        x, y = (va or {}).get(sub), (vb or {}).get(sub)
                        if _differs(x, y, tolerance):
                            changes.append((f"{group}.{key}.{sub}", x, y))
                elif _differs(va, vb, tolerance):
                    changes.append((f"{group}.{key}", va, vb))
        la, lb = self.payload.get("loans", {}), other.payload.get("loans", {})
        for loan_id in sorted(set(la) & set(lb)):
            for sub in sorted(set(la[loan_id]) | set(lb[loan_id])):
                x, y = la[loan_id].get(sub), lb[loan_id].get(sub)
                if _differs(x, y, tolerance):
                    changes.append((f"loans.{loan_id}.{sub}", x, y))
        return {
            "loans_added": sorted(set(lb) - set(la)),
            "loans_removed": sorted(set(la) - set(lb)),
            "changes": changes,
        }

    def apply_to_state(self, state: TransactionState) -> TransactionState:
        """Return a copy of ``state`` updated with the snapshot balances.

        Loans and tranches named in the snapshot are updated; loans absent
        from the snapshot are removed (sold / repaid); unknown loans raise
        :class:`StateIntegrityError` (new purchases need loan terms, which a
        balance snapshot does not carry). Contractual terms are untouched.
        """
        new = state.copy()
        loans = self.payload.get("loans", {})
        unknown = set(loans) - {loan.loan_id for loan in new.pool}
        if unknown:
            raise StateIntegrityError(f"snapshot contains loans without terms: {sorted(unknown)[:5]}")
        for loan in list(new.pool):
            data = loans.get(loan.loan_id)
            if data is None:
                new.pool.remove_loan(loan.loan_id)
                continue
            loan.state.current_par = float(data["current_par"])
            loan.state.defaulted_par = float(data.get("defaulted_par", 0.0))
            loan.state.is_defaulted = loan.state.current_par == 0 and loan.state.defaulted_par > 0
            if data.get("rating_sp"):
                loan.state.current_rating_sp = data["rating_sp"]
            if data.get("market_price") is not None:
                loan.state.market_price = float(data["market_price"])
        for tid, data in self.payload.get("tranches", {}).items():
            t = new.capital_structure.get(tid)
            t.state.current_balance = float(data["current_balance"])
            t.state.deferred_interest = float(data.get("deferred_interest", 0.0))
            t.state.interest_shortfall = float(data.get("interest_shortfall", 0.0))
        for account, balance in self.payload.get("accounts", {}).items():
            current = new.accounts.balances[account]
            if balance > current:
                new.accounts.deposit(account, balance - current, "snapshot")
            elif balance < current:
                new.accounts.withdraw(account, current - balance, "snapshot")
        new.as_of_date = self.as_of_date
        if "period" in self.payload:
            new.period = int(self.payload["period"])
        if self.payload.get("last_determination_date"):
            new.last_determination_date = date.fromisoformat(self.payload["last_determination_date"])
        return new


def _differs(a: Any, b: Any, tolerance: float) -> bool:
    if isinstance(a, int | float) and isinstance(b, int | float):
        return abs(float(a) - float(b)) > tolerance
    return a != b


__all__ = ["TransactionSnapshot"]
