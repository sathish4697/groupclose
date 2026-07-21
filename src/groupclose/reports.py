"""Printable tables and the close deliverables built on the consolidated tables."""

from __future__ import annotations

from pathlib import Path

import duckdb

from .runner import AssertionResult, fetch, format_table

CTA_COLUMNS = [
    "entity",
    "opening",
    "net_asset_effect",
    "income_effect",
    "dividend_effect",
    "closing",
]


def latest_month(con: duckdb.DuckDBPyConnection) -> str:
    return fetch(con, "SELECT MAX(month) FROM consol_net_income")[1][0][0]


def cta_table(con: duckdb.DuckDBPyConnection, month: str) -> tuple[list[str], list[tuple]]:
    """CTA roll-forward per entity for one month, with a group total."""
    return fetch(
        con,
        """
        SELECT entity, ROUND(opening_usd, 2) AS opening,
               ROUND(net_asset_effect, 2) AS net_asset_effect,
               ROUND(income_effect, 2) AS income_effect,
               ROUND(dividend_effect, 2) AS dividend_effect,
               ROUND(closing_usd, 2) AS closing
        FROM cta_rollforward r JOIN entities e USING (entity)
        WHERE month = ? AND e.parent IS NOT NULL
        UNION ALL
        SELECT 'GROUP', ROUND(opening_usd, 2), ROUND(net_asset_effect, 2),
               ROUND(income_effect, 2), ROUND(dividend_effect, 2), ROUND(closing_usd, 2)
        FROM consol_cta_rollforward WHERE month = ?
        ORDER BY CASE WHEN entity = 'GROUP' THEN 1 ELSE 0 END, entity
        """,
        [month, month],
    )


def ic_table(con: duckdb.DuckDBPyConnection, month: str) -> tuple[list[str], list[tuple]]:
    """Intercompany reconciliation rows for one month."""
    return fetch(
        con,
        """
        SELECT entity, counterparty, ic_doc_id, classification,
               ROUND(seller_usd, 2) AS seller_usd, ROUND(buyer_usd, 2) AS buyer_usd,
               ROUND(difference_usd, 2) AS difference_usd, note
        FROM ic_reconciliation
        WHERE month = ?
        ORDER BY entity, CASE classification WHEN 'timing' THEN 0 WHEN 'amount' THEN 1 ELSE 2 END,
                 ic_doc_id
        """,
        [month],
    )


def ic_summary(con: duckdb.DuckDBPyConnection, month: str) -> tuple[list[str], list[tuple]]:
    return fetch(
        con,
        """
        SELECT classification, COUNT(*) AS rows, ROUND(SUM(difference_usd), 2) AS difference_usd
        FROM ic_reconciliation WHERE month = ?
        GROUP BY classification ORDER BY classification
        """,
        [month],
    )


def bs_summary(con: duckdb.DuckDBPyConnection, month: str) -> tuple[list[str], list[tuple]]:
    """Consolidated balance sheet by section, with the balance check."""
    return fetch(
        con,
        """
        SELECT section, ROUND(SUM(amount), 2) AS usd
        FROM consol_bs WHERE month = ?
        GROUP BY section, account_type
        ORDER BY MIN(CASE section WHEN 'Current assets' THEN 1 WHEN 'Non-current assets' THEN 2
                     WHEN 'Current liabilities' THEN 3 WHEN 'Non-current liabilities' THEN 4
                     ELSE 5 END)
        """,
        [month],
    )


def balance_check(con: duckdb.DuckDBPyConnection, month: str) -> tuple[list[str], list[tuple]]:
    return fetch(
        con,
        """
        SELECT ROUND(total_assets, 2) AS total_assets,
               ROUND(total_liabilities, 2) AS total_liabilities,
               ROUND(total_equity, 2) AS total_equity,
               ROUND(total_assets - total_liabilities - total_equity, 2) AS difference
        FROM consol_balance_check WHERE month = ?
        """,
        [month],
    )


def export_csv(con: duckdb.DuckDBPyConnection, sql: str, path: Path) -> None:
    target = str(path).replace("'", "''")
    con.execute(f"COPY ({sql}) TO '{target}' (HEADER, DELIMITER ',')")


def assertion_table(results: list[AssertionResult]) -> str:
    rows = [
        (
            r.name,
            "PASS" if r.passed and not r.report_only else "NOTE" if r.report_only else "FAIL",
            len(r.rows),
        )
        for r in results
    ]
    return format_table(["assertion", "result", "offending_rows"], rows)


def markdown_table(columns: list[str], rows: list[tuple]) -> str:
    from .runner import format_value

    head = "| " + " | ".join(columns) + " |"
    rule = "| " + " | ".join("---" for _ in columns) + " |"
    body = ["| " + " | ".join(format_value(v) for v in row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def write_reports(
    con: duckdb.DuckDBPyConnection, out: Path, month: str, results: list[AssertionResult]
) -> list[Path]:
    """Write consolidated BS and IS CSVs for every month and a Markdown close memo."""
    out.mkdir(parents=True, exist_ok=True)
    bs_path, is_path, memo_path = (
        out / "consolidated_bs.csv",
        out / "consolidated_is.csv",
        out / "close_memo.md",
    )
    export_csv(
        con,
        """
        SELECT month, account_type, section, group_account, name, ROUND(amount, 2) AS usd
        FROM consol_bs ORDER BY month, account_type, sort_order, group_account
        """,
        bs_path,
    )
    export_csv(
        con,
        """
        SELECT month, section, group_account, name, ROUND(amount, 2) AS usd
        FROM consol_is ORDER BY month, sort_order, group_account
        """,
        is_path,
    )
    memo_path.write_text(close_memo(con, month, results))
    return [bs_path, is_path, memo_path]


def close_memo(con: duckdb.DuckDBPyConnection, month: str, results: list[AssertionResult]) -> str:
    ni = fetch(con, "SELECT ROUND(net_income, 2) FROM consol_net_income WHERE month = ?", [month])
    ni_value = ni[1][0][0]
    lines = [f"# Group close memo, {month}", ""]
    lines += [f"Consolidated net income for the month: USD {ni_value:,.2f}.", ""]
    lines += [
        "## Assertions",
        "",
        markdown_table(
            ["assertion", "result", "offending rows"],
            [(r.name, "pass" if r.passed else "fail", len(r.rows)) for r in results],
        ),
        "",
    ]
    lines += ["## Consolidated balance sheet", "", markdown_table(*bs_summary(con, month)), ""]
    lines += ["", markdown_table(*balance_check(con, month)), ""]
    lines += ["## CTA roll-forward", "", markdown_table(*cta_table(con, month)), ""]
    issues = fetch(
        con,
        """
        SELECT month, entity, classification, ic_doc_id,
               ROUND(difference_usd, 2) AS difference_usd, note
        FROM ic_reconciliation
        WHERE classification IN ('timing', 'amount') AND month <= ?
        ORDER BY month, entity
        """,
        [month],
    )
    lines += ["## Intercompany close issues", ""]
    if issues[1]:
        lines += [markdown_table(*issues), ""]
        lines += [
            "Timing differences reverse when the buyer books the document; amount "
            "differences stay in IC_SUSPENSE until corrected.",
            "",
        ]
    else:
        lines += ["No timing or amount differences to month-end.", ""]
    lines += ["## Intercompany FX differences (explained, not close issues)", ""]
    lines += [markdown_table(*ic_summary(con, month)), ""]
    unmapped = fetch(
        con,
        "SELECT entity, local_account, first_month, ROUND(lc_amount, 2) "
        "FROM unmapped_accounts ORDER BY 1, 2",
    )
    if unmapped[1]:
        lines += [
            "## Unmapped accounts posted to SUSPENSE",
            "",
            markdown_table(["entity", "local_account", "first_month", "lc_amount"], unmapped[1]),
            "",
        ]
    return "\n".join(lines)
