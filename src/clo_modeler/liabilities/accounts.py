"""Transaction accounts held by the trustee (collection, payment, reserve, ...)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from clo_modeler.core.conventions import Money
from clo_modeler.exceptions import StateIntegrityError

INTEREST_COLLECTION = "interest_collection"
PRINCIPAL_COLLECTION = "principal_collection"
SUPPLEMENTAL_RESERVE = "supplemental_reserve"
DEFAULT_ACCOUNTS = (INTEREST_COLLECTION, PRINCIPAL_COLLECTION, SUPPLEMENTAL_RESERVE)
"""Accounts modeled for MFIC: the Interest and Principal Collection Subaccounts
of the Collection Account (Indenture §10.2) and the Supplemental Reserve
Account (§10.3). The Payment Account is a pass-through on each Payment Date
and is not held as a balance; the Revolver Funding and Expense Reserve
Accounts are not modeled (no revolvers in the synthetic pool, A-017)."""


class TransactionAccounts:
    """Cash ledger of the issuer's accounts.

    Account names are supplied by the caller rather than hard-coded. Accounts
    can never be overdrawn: :meth:`withdraw` raises if more than the balance is
    requested (silent truncation would hide waterfall errors).

    State ownership: owns the account balances and a ledger of movements.
    """

    __slots__ = ("_balances", "_ledger")

    def __init__(self, account_names: Iterable[str] = DEFAULT_ACCOUNTS) -> None:
        self._balances: dict[str, Money] = {}
        self._ledger: list[tuple[str, Money, str]] = []
        for name in account_names:
            if not name.strip():
                raise ValueError("account names must be non-empty")
            if name in self._balances:
                raise ValueError(f"duplicate account name {name!r}")
            self._balances[name] = 0.0

    def __repr__(self) -> str:
        return f"TransactionAccounts({dict(self._balances)})"

    @property
    def balances(self) -> Mapping[str, Money]:
        """Read-only view of current balances."""
        return MappingProxyType(self._balances)

    @property
    def ledger(self) -> tuple[tuple[str, Money, str], ...]:
        """Movements ``(account, signed amount, memo)`` since creation / last clear."""
        return tuple(self._ledger)

    def clear_ledger(self) -> None:
        """Forget recorded movements (balances are unaffected)."""
        self._ledger.clear()

    def copy(self) -> TransactionAccounts:
        """Independent copy (balances copied, ledger reset)."""
        new = TransactionAccounts(self._balances)
        new._balances.update(self._balances)
        return new

    def _check(self, account: str, amount: Money) -> None:
        if account not in self._balances:
            raise KeyError(f"unknown account {account!r}")
        if amount < 0:
            raise ValueError("amount must be non-negative")

    def deposit(self, account: str, amount: Money, memo: str = "") -> None:
        """Credit ``amount`` to ``account``. State mutation: yes."""
        self._check(account, amount)
        self._balances[account] += amount
        self._ledger.append((account, amount, memo))

    def withdraw(self, account: str, amount: Money, memo: str = "") -> Money:
        """Debit ``amount``; return the amount withdrawn.

        Raises :class:`StateIntegrityError` if ``amount`` exceeds the balance by
        more than one cent (accounts are never overdrawn); sub-cent float
        residue is absorbed.
        """
        self._check(account, amount)
        balance = self._balances[account]
        if amount > balance + 0.01:
            raise StateIntegrityError(
                f"withdrawal of {amount:,.2f} exceeds {account} balance {balance:,.2f}"
            )
        amount = min(amount, balance)
        self._balances[account] = balance - amount
        if self._balances[account] < 1e-9:
            self._balances[account] = 0.0
        self._ledger.append((account, -amount, memo))
        return amount

    def withdraw_all(self, account: str, memo: str = "") -> Money:
        """Withdraw the full balance of ``account``."""
        return self.withdraw(account, self._balances[account], memo)

    def transfer(self, source: str, destination: str, amount: Money, memo: str = "") -> Money:
        """Move cash between accounts; return amount moved."""
        moved = self.withdraw(source, amount, memo)
        self.deposit(destination, moved, memo)
        return moved

    def total(self) -> Money:
        """Sum of all account balances (cash-conservation input)."""
        return float(sum(self._balances.values()))


__all__ = [
    "DEFAULT_ACCOUNTS",
    "INTEREST_COLLECTION",
    "PRINCIPAL_COLLECTION",
    "SUPPLEMENTAL_RESERVE",
    "TransactionAccounts",
]
