import shutil
from decimal import Decimal as D

from conftest import rows

from groupclose.runner import build, run_assertions


def test_analytic_cta_equals_balancing_cta_for_every_entity_month(con):
    got = rows(con, "SELECT COUNT(*), MAX(ABS(closing_usd - balancing_usd)) FROM cta_rollforward")
    assert got[0][0] == 5 * 24
    assert got[0][1] < D("0.01")


def test_rollforward_opening_plus_movements_equals_closing(con):
    bad = rows(
        con,
        "SELECT entity, month FROM cta_rollforward"
        " WHERE ABS(opening_usd + net_asset_effect + income_effect + dividend_effect"
        "           - closing_usd) > 0.000001",
    )
    assert bad == []


def test_each_months_closing_is_the_next_months_opening(con):
    bad = rows(
        con,
        "SELECT a.entity, a.month FROM cta_rollforward a JOIN cta_rollforward b"
        " ON a.entity = b.entity AND b.idx = a.idx + 1"
        " WHERE ABS(a.closing_usd - b.opening_usd) > 0.000001",
    )
    assert bad == []
    first = rows(
        con,
        "SELECT r.entity FROM cta_rollforward r JOIN opening_equity o USING (entity)"
        " WHERE r.idx = 2 AND r.opening_usd <> o.cta_usd",
    )
    assert first == []


def test_parent_has_no_translation_adjustment(con):
    assert (
        rows(con, "SELECT MAX(ABS(closing_usd)) FROM cta_rollforward WHERE entity = 'US'")[0][0]
        == 0
    )


def test_dividend_effect_appears_only_in_the_uk_dividend_month(con):
    got = rows(
        con,
        "SELECT entity, month FROM cta_rollforward WHERE dividend_effect <> 0",
    )
    assert got == [("UK", "2024-12")]


def test_movement_is_dominated_by_the_net_asset_effect(con):
    ratio = rows(
        con,
        "SELECT SUM(ABS(net_asset_effect)) > 10 * SUM(ABS(income_effect)) FROM cta_rollforward",
    )
    assert ratio[0][0] is True


def test_tampering_with_opening_cta_breaks_the_proof(base_dir, tmp_path):
    bad = tmp_path / "tampered"
    shutil.copytree(base_dir, bad)
    path = bad / "opening_equity.csv"
    lines = path.read_text().splitlines()
    cells = lines[2].split(",")  # UK row
    cells[-1] = str(D(cells[-1]) + D("50"))
    lines[2] = ",".join(cells)
    path.write_text("\n".join(lines) + "\n")
    results = {r.name: r for r in run_assertions(build(bad), stop_on_failure=False)}
    assert not results["opening_equity_balances"].passed
    assert not results["cta_analytic_equals_balancing"].passed
    assert {row[0] for row in results["cta_analytic_equals_balancing"].rows} == {"UK"}
