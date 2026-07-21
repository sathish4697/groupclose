"""A small double-entry ledger in integer cents (debit positive)."""

from __future__ import annotations

from collections import defaultdict

from .chart import LocalAccount

RE_ACCOUNT = "3100"


class Ledger:
    def __init__(self, entity: str, accounts: list[LocalAccount], opening: dict[str, int]) -> None:
        self.entity = entity
        self.accounts = {a.code: a for a in accounts}
        self.balance: dict[str, int] = defaultdict(int)
        self.activity: dict[str, int] = defaultdict(int)
        for code, cents in opening.items():
            self.require(code)
            self.balance[code] += cents
        if sum(self.balance.values()) != 0:
            raise ValueError(f"{entity}: opening balances do not balance")

    def require(self, code: str) -> LocalAccount:
        if code not in self.accounts:
            raise KeyError(f"{self.entity}: unknown local account {code}")
        return self.accounts[code]

    def add_account(self, account: LocalAccount) -> None:
        self.accounts[account.code] = account

    def post(self, *lines: tuple[str, int]) -> None:
        """Post one balanced journal."""
        if sum(c for _, c in lines) != 0:
            raise ValueError(f"{self.entity}: unbalanced journal {lines}")
        for code, cents in lines:
            if self.require(code).basis == "balance":
                self.balance[code] += cents
            else:
                self.activity[code] += cents

    def trial_balance(self) -> list[tuple[str, int]]:
        """Month-end TB: closing balances and the month's activity (zero rows omitted)."""
        rows = [(c, v) for c, v in self.balance.items() if v != 0]
        rows += [(c, v) for c, v in self.activity.items() if v != 0]
        total = sum(v for _, v in rows)
        if total != 0:
            raise ValueError(f"{self.entity}: trial balance off by {total} cents")
        return sorted(rows)

    def close_month(self) -> None:
        """Roll the month's result and dividends into retained earnings."""
        self.balance[RE_ACCOUNT] += sum(self.activity.values())
        self.activity.clear()
