import csv
from decimal import Decimal as D

from conftest import rows


def test_consolidated_balance_sheet_balances_every_month(con):
    got = rows(
        con,
        "SELECT COUNT(*), MAX(ABS(total_assets - total_liabilities - total_equity))"
        " FROM consol_balance_check",
    )[0]
    assert got[0] == 24
    assert got[1] < D("0.005")


def test_only_the_dividend_elimination_changes_net_income(con):
    consolidated = dict(rows(con, "SELECT month, net_income FROM consol_net_income"))
    entities = dict(
        rows(
            con,
            "SELECT month, -SUM(usd_amount) FROM tb_translated"
            " WHERE account_type IN ('revenue', 'expense')"
            " AND group_account <> 'DIVIDEND_INCOME' GROUP BY month",
        )
    )
    assert all(abs(consolidated[m] - entities[m]) < D("0.005") for m in consolidated)


def test_consolidated_cta_is_the_sum_of_entity_analytic_cta(con):
    bad = rows(
        con,
        "SELECT c.month FROM consol_bs c JOIN consol_cta_rollforward r USING (month)"
        " WHERE c.group_account = 'CTA' AND ABS(c.amount - r.closing_usd) > 0.000001",
    )
    assert bad == []


def test_investment_and_subsidiary_capital_are_eliminated(con):
    got = rows(
        con,
        "SELECT usd_amount FROM consol_tb WHERE month = '2025-12'"
        " AND group_account = 'INVESTMENT_IN_SUBS'",
    )
    assert got in ([], [(D(0),)])
    capital = rows(
        con,
        "SELECT -usd_amount FROM consol_tb WHERE month = '2025-12'"
        " AND group_account = 'SHARE_CAPITAL'",
    )[0][0]
    assert capital == D("5000000")


def test_uk_dividend_is_eliminated_in_december_2024(con):
    got = rows(
        con,
        "SELECT group_account, usd_amount FROM consol_tb WHERE month = '2024-12'"
        " AND group_account IN ('DIVIDENDS', 'DIVIDEND_INCOME')",
    )
    assert all(v == 0 for _, v in got)
    raw = rows(
        con,
        "SELECT usd_amount FROM tb_translated WHERE entity = 'UK'"
        " AND month = '2024-12' AND group_account = 'DIVIDENDS'",
    )[0][0]
    assert raw > D("1900000")  # about 1.5m GBP at roughly 1.27


def test_retained_earnings_rolls_forward_by_the_month_result(con):
    re_close = dict(
        rows(con, "SELECT month, amount FROM consol_bs WHERE group_account = 'RETAINED_EARNINGS'")
    )
    ni = dict(rows(con, "SELECT month, net_income FROM consol_net_income"))
    for prev, cur in (("2024-05", "2024-06"), ("2025-10", "2025-11")):
        assert abs(re_close[cur] - re_close[prev] - ni[cur]) < D("0.01")


def test_every_entity_translated_trial_balance_balances_with_analytic_cta(con):
    worst = rows(
        con,
        "SELECT MAX(ABS(t.s - r.closing_usd)) FROM"
        " (SELECT entity, month, SUM(usd_amount) s FROM tb_translated GROUP BY ALL) t"
        " JOIN cta_rollforward r USING (entity, month)",
    )[0][0]
    assert worst < D("0.01")


def test_income_statement_lines_sum_to_net_income(con):
    got = rows(
        con,
        "SELECT i.month FROM consol_is i JOIN consol_net_income n USING (month)"
        " GROUP BY i.month, n.net_income HAVING ABS(SUM(i.amount) - n.net_income) > 0.000001",
    )
    assert got == []


def test_report_files_have_every_month_and_the_memo_lists_issues(base_dir, tmp_path):
    from typer.testing import CliRunner

    from groupclose.cli import app

    out = tmp_path / "out"
    result = CliRunner().invoke(
        app, ["report", "--data", str(base_dir), "--out", str(out), "--month", "2025-10"]
    )
    assert result.exit_code == 0, result.output
    with (out / "consolidated_bs.csv").open() as fh:
        bs = list(csv.DictReader(fh))
    with (out / "consolidated_is.csv").open() as fh:
        is_rows = list(csv.DictReader(fh))
    assert {r["month"] for r in bs} == {r["month"] for r in is_rows}
    assert len({r["month"] for r in bs}) == 24
    memo = (out / "close_memo.md").read_text()
    assert "# Group close memo, 2025-10" in memo
    assert "FEE-2025-03-DE" in memo and "FEE-2025-10-UK" in memo
    assert "| tb_balances_lc | pass | 0 |" in memo
