"""A hand-sized dataset: a USD parent and one EUR subsidiary over two months.

Every number below is chosen so the translated trial balance, CTA and consolidated result can
be worked out on paper; the expected values are written in the tests.
"""

from __future__ import annotations

import csv
from pathlib import Path

GROUP_ACCOUNTS = [
    ("CASH", "Cash", "asset", "Current assets", 1),
    ("INVESTMENT_IN_SUBS", "Investment in subsidiaries", "asset", "Non-current assets", 2),
    ("SHARE_CAPITAL", "Share capital", "equity", "Equity", 3),
    ("RETAINED_EARNINGS", "Retained earnings", "equity", "Equity", 4),
    ("DIVIDENDS", "Dividends declared", "equity", "Equity", 5),
    ("CTA", "Cumulative translation adjustment", "equity", "Equity", 6),
    ("REV_CONSULTING", "Consulting revenue", "revenue", "Revenue", 7),
    ("DIVIDEND_INCOME", "Dividend income", "revenue", "Revenue", 8),
    ("COST_OFFICE", "Office costs", "expense", "Operating expenses", 9),
]

LOCAL = {
    "US": [
        ("1010", "Bank", "balance", "", "CASH", "asset"),
        ("1431", "Investment in EU", "balance", "EU", "INVESTMENT_IN_SUBS", "asset"),
        ("3000", "Share capital", "balance", "", "SHARE_CAPITAL", "equity"),
        ("3100", "Retained earnings", "balance", "", "RETAINED_EARNINGS", "equity"),
        ("4000", "Revenue", "activity", "", "REV_CONSULTING", "revenue"),
        ("4601", "Dividend income EU", "activity", "EU", "DIVIDEND_INCOME", "revenue"),
        ("6000", "Costs", "activity", "", "COST_OFFICE", "expense"),
    ],
    "EU": [
        ("1010", "Bank", "balance", "", "CASH", "asset"),
        ("3000", "Share capital", "balance", "", "SHARE_CAPITAL", "equity"),
        ("3100", "Retained earnings", "balance", "", "RETAINED_EARNINGS", "equity"),
        ("3200", "Dividends", "activity", "", "DIVIDENDS", "equity"),
        ("4000", "Revenue", "activity", "", "REV_CONSULTING", "revenue"),
        ("6000", "Costs", "activity", "", "COST_OFFICE", "expense"),
    ],
}

FX = {
    # month: (closing, average)
    "2023-12": ("1.20", "1.20"),
    "2024-01": ("1.25", "1.22"),
    "2024-02": ("1.10", "1.18"),
}


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def write_fixture(out: Path, with_dividend: bool = False) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    _write(
        out / "entities.csv",
        ["entity", "functional_currency", "parent", "formation_date"],
        [["US", "USD", "", "2020-01-01"], ["EU", "EUR", "US", "2020-01-01"]],
    )
    _write(
        out / "group_accounts.csv",
        ["group_account", "name", "account_type", "section", "sort_order"],
        [list(map(str, g)) for g in GROUP_ACCOUNTS],
    )
    _write(
        out / "coa_local.csv",
        ["entity", "local_account", "name", "basis", "counterparty"],
        [
            [e, code, name, basis, cp]
            for e, accts in LOCAL.items()
            for code, name, basis, cp, _, _ in accts
        ],
    )
    _write(
        out / "mapping.csv",
        ["entity", "local_account", "group_account", "account_type"],
        [[e, code, g, t] for e, accts in LOCAL.items() for code, _, _, _, g, t in accts],
    )
    fx_rows = []
    for m, (c, a) in FX.items():
        fx_rows.append([m, "USD", "1.000000", "1.000000", "1.000000"])
        fx_rows.append([m, "EUR", c, a, "1.100000"])
    _write(out / "fx_rates.csv", ["month", "currency", "closing", "average", "historical"], fx_rows)
    tb = [
        # EUR subsidiary, month 1: cash 1,100, capital 600, retained earnings 400, result +100
        ["EU", "2024-01", "1010", "1100.00"],
        ["EU", "2024-01", "3000", "-600.00"],
        ["EU", "2024-01", "3100", "-400.00"],
        ["EU", "2024-01", "4000", "-300.00"],
        ["EU", "2024-01", "6000", "200.00"],
        # US parent, month 1
        ["US", "2024-01", "1010", "400.00"],
        ["US", "2024-01", "1431", "660.00"],
        ["US", "2024-01", "3000", "-500.00"],
        ["US", "2024-01", "3100", "-500.00"],
        ["US", "2024-01", "4000", "-100.00"],
        ["US", "2024-01", "6000", "40.00"],
    ]
    if with_dividend:
        # month 2: EU result -50 and a 50 EUR dividend (cash 1,000); parent gets 57.50 USD
        tb += [
            ["EU", "2024-02", "1010", "1000.00"],
            ["EU", "2024-02", "3000", "-600.00"],
            ["EU", "2024-02", "3100", "-500.00"],
            ["EU", "2024-02", "4000", "-200.00"],
            ["EU", "2024-02", "6000", "250.00"],
            ["EU", "2024-02", "3200", "50.00"],
            ["US", "2024-02", "1010", "517.50"],
            ["US", "2024-02", "1431", "660.00"],
            ["US", "2024-02", "3000", "-500.00"],
            ["US", "2024-02", "3100", "-560.00"],
            ["US", "2024-02", "4000", "-100.00"],
            ["US", "2024-02", "6000", "40.00"],
            ["US", "2024-02", "4601", "-57.50"],
        ]
    else:
        tb += [
            ["EU", "2024-02", "1010", "1050.00"],
            ["EU", "2024-02", "3000", "-600.00"],
            ["EU", "2024-02", "3100", "-500.00"],
            ["EU", "2024-02", "4000", "-200.00"],
            ["EU", "2024-02", "6000", "250.00"],
            ["US", "2024-02", "1010", "460.00"],
            ["US", "2024-02", "1431", "660.00"],
            ["US", "2024-02", "3000", "-500.00"],
            ["US", "2024-02", "3100", "-560.00"],
            ["US", "2024-02", "4000", "-100.00"],
            ["US", "2024-02", "6000", "40.00"],
        ]
    _write(out / "tb_monthly.csv", ["entity", "month", "local_account", "amount"], tb)
    _write(
        out / "opening_equity.csv",
        [
            "entity",
            "share_capital_lc",
            "share_capital_usd",
            "retained_earnings_lc",
            "retained_earnings_usd",
            "cta_usd",
        ],
        [
            ["US", "500.00", "500.00", "500.00", "500.00", "0.00"],
            ["EU", "600.00", "660.00", "400.00", "420.00", "120.00"],
        ],
    )
    _write(
        out / "dividends.csv",
        ["entity", "declaration_date", "lc_amount", "spot_rate"],
        [["EU", "2024-02-10", "50.00", "1.150000"]] if with_dividend else [],
    )
    _write(
        out / "ic_lines.csv",
        [
            "entity",
            "counterparty",
            "ic_doc_id",
            "group_account",
            "lc_amount",
            "tx_amount",
            "tx_currency",
            "tx_date",
            "spot_rate",
        ],
        [],
    )
    return out
