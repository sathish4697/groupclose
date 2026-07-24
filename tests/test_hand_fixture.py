from decimal import Decimal as D

import pytest
from conftest import rows
from fixture_data import write_fixture

from groupclose.runner import build, run_assertions


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    return build(write_fixture(tmp_path_factory.mktemp("hand")))


@pytest.fixture(scope="module")
def with_dividend(tmp_path_factory):
    return build(write_fixture(tmp_path_factory.mktemp("hand_div"), with_dividend=True))


def translated(con, entity, month, account):
    return rows(
        con,
        "SELECT usd_amount FROM tb_translated WHERE entity=? AND month=? AND local_account=?",
        [entity, month, account],
    )[0][0]


def test_translated_trial_balance_month_one(plain):
    # closing 1.25, average 1.22, historical 1.10, retained earnings rolled in USD
    assert translated(plain, "EU", "2024-01", "1010") == D("1375")
    assert translated(plain, "EU", "2024-01", "3000") == D("-660")
    assert translated(plain, "EU", "2024-01", "3100") == D("-420")
    assert translated(plain, "EU", "2024-01", "4000") == D("-366")
    assert translated(plain, "EU", "2024-01", "6000") == D("244")


def test_retained_earnings_rolls_forward_in_usd(plain):
    # 420 opening + (366 - 244) result of month one
    assert translated(plain, "EU", "2024-02", "3100") == D("-542")


def test_balancing_cta_by_hand(plain):
    got = dict(rows(plain, "SELECT month, cta_usd FROM cta_balancing WHERE entity='EU'"))
    assert got == {"2024-01": D("173"), "2024-02": D("12")}


def test_analytic_cta_components_by_hand(plain):
    got = rows(
        plain,
        "SELECT month, opening_usd, net_asset_effect, income_effect, dividend_effect, closing_usd"
        " FROM cta_rollforward WHERE entity='EU' ORDER BY month",
    )
    # month 1: 1000 x (1.25-1.20) = 50; 100 x (1.25-1.22) = 3
    assert got[0] == ("2024-01", D("120"), D("50"), D("3"), D("0"), D("173"))
    # month 2: 1100 x (1.10-1.25) = -165; -50 x (1.10-1.18) = 4
    assert got[1] == ("2024-02", D("173"), D("-165"), D("4"), D("0"), D("12"))


def test_consolidated_net_income_by_hand(plain):
    got = dict(rows(plain, "SELECT month, net_income FROM consol_net_income"))
    assert got == {"2024-01": D("182"), "2024-02": D("1")}


def test_consolidated_balance_sheet_by_hand(plain):
    row = rows(
        plain,
        "SELECT total_assets, total_liabilities, total_equity FROM consol_balance_check"
        " WHERE month='2024-01'",
    )[0]
    # cash 400 + 1375; equity: capital 500 + retained 560 + 542 + CTA 173
    assert row == (D("1775"), D("0"), D("1775"))


def test_investment_eliminated_against_share_capital(plain):
    got = dict(
        rows(
            plain,
            "SELECT group_account, usd_amount FROM consol_tb WHERE month='2024-01'"
            " AND group_account IN ('INVESTMENT_IN_SUBS', 'SHARE_CAPITAL')",
        )
    )
    assert got["INVESTMENT_IN_SUBS"] == 0
    assert got["SHARE_CAPITAL"] == D("-500")


def test_fixture_passes_every_assertion(plain):
    results = run_assertions(plain, stop_on_failure=False)
    assert [r.name for r in results if not r.passed] == []


def test_dividend_translated_at_declaration_spot(with_dividend):
    # 50 EUR at 1.15 = 57.50 USD; month-end closing 1.10 gives 55.00, so a 2.50 CTA effect
    assert translated(with_dividend, "EU", "2024-02", "3200") == D("57.5")
    cta = rows(
        with_dividend,
        "SELECT closing_usd, dividend_effect FROM cta_rollforward"
        " WHERE entity='EU' AND month='2024-02'",
    )[0]
    assert cta == (D("14.5"), D("2.5"))
    assert rows(
        with_dividend, "SELECT cta_usd FROM cta_balancing WHERE entity='EU' AND month='2024-02'"
    )[0][0] == D("14.5")


def test_dividend_income_eliminated_and_net_income_unchanged(with_dividend):
    got = dict(
        rows(
            with_dividend,
            "SELECT group_account, usd_amount FROM consol_tb"
            " WHERE month='2024-02' AND group_account IN ('DIVIDENDS', 'DIVIDEND_INCOME')",
        )
    )
    assert got == {"DIVIDENDS": D("0"), "DIVIDEND_INCOME": D("0")}
    # parent 60 + 57.50 dividend income, subsidiary -59, dividend income eliminated
    ni = rows(with_dividend, "SELECT net_income FROM consol_net_income WHERE month='2024-02'")
    assert ni[0][0] == D("1")
    assert [
        r.name for r in run_assertions(with_dividend, stop_on_failure=False) if not r.passed
    ] == []
