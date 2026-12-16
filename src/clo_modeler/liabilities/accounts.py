"""Transaction accounts held by the trustee (collection, payment, reserve, ...)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from clo_modeler.core.conventions import Money
from clo_modeler.exceptions import not_implemented


class TransactionAccounts:
    """Cash ledger of the issuer's accounts.

    The list of accounts (e.g. interest collection, principal collection,
    payment, expense reserve) is a contractual term — TBD until read from the
    indenture's accounts article. Account names are therefore supplied by the
    caller rather than hard-coded.

    State ownership: owns the account balances.
    """

    __slots__ = ("_balances",)

    def __init__(self, account_names: Iterable[str] = ()) -> None:
        self._balances: dict[str, Money] = {}
        for name in account_names:
            if not name.strip():
                raise ValueError("account names must be non-empty")
            if name in self._balances:
                raise ValueError(f"duplicate account name {name!r}")
            self._balances[name] = 0.0

    def __repr__(self) -> str:
        return f"TransactionAccounts({list(self._balances)})"

    @property
    def balances(self) -> Mapping[str, Money]:
        """Read-only view of current balances."""
        return MappingProxyType(self._balances)

    def deposit(self, account: str, amount: Money) -> None:
        """Credit ``amount`` to ``account``. State mutation: yes. Phase 3."""
        raise not_implemented("TransactionAccounts.deposit", phase=3, dependency="Accounts article")

    def withdraw(self, account: str, amount: Money) -> Money:
        """Debit up to ``amount``; return the amount actually withdrawn. Phase 3.

        Dependency: whether accounts may be overdrawn (expected: never).
        """
        raise not_implemented(
            "TransactionAccounts.withdraw", phase=3, dependency="Accounts article"
        )

    def transfer(self, source: str, destination: str, amount: Money) -> Money:
        """Move cash between accounts; return amount moved. Phase 3.

        Dependency: permitted transfers in the indenture.
        """
        raise not_implemented(
            "TransactionAccounts.transfer", phase=3, dependency="Permitted account transfers"
        )

    def total(self) -> Money:
        """Sum of all account balances (cash-conservation input). Phase 3."""
        raise not_implemented("TransactionAccounts.total", phase=3, dependency="Accounts article")


__all__ = ["TransactionAccounts"]
