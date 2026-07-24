import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal as D

from groupclose.chart import ENTITIES, GROUP_ACCOUNTS, local_chart_for
from groupclose.fx import MONTHS, RateTable, prev_month
from groupclose.generate import GroupBooks, generate


def read(path):
    with path.open() as fh:
        return list(csv.DictReader(fh))


def test_every_entity_trial_balance_sums_to_zero_in_local_currency(base_dir):
    sums = defaultdict(D)
    for r in read(base_dir / "tb_monthly.csv"):
        sums[(r["entity"], r["month"])] += D(r["amount"])
    assert len(sums) == 5 * 24
    assert all(v == 0 for v in sums.values())


def test_chart_sizes_match_the_brief(base_dir):
    assert 50 <= len(GROUP_ACCOUNTS) <= 62
    for e in ENTITIES:
        assert 75 <= len(local_chart_for(e)) <= 95
    mapped = {(r["entity"], r["local_account"]) for r in read(base_dir / "mapping.csv")}
    ledger = {(r["entity"], r["local_account"]) for r in read(base_dir / "tb_monthly.csv")}
    assert ledger <= mapped


def test_generation_is_deterministic_and_seed_sensitive(tmp_path):
    generate(tmp_path / "a", seed=11)
    generate(tmp_path / "b", seed=11)
    generate(tmp_path / "c", seed=12)
    names = sorted(p.name for p in (tmp_path / "a").iterdir())
    assert all(
        (tmp_path / "a" / n).read_bytes() == (tmp_path / "b" / n).read_bytes() for n in names
    )
    assert (tmp_path / "a" / "fx_rates.csv").read_bytes() != (
        tmp_path / "c" / "fx_rates.csv"
    ).read_bytes()


def test_inputs_stay_small(base_dir):
    assert sum(p.stat().st_size for p in base_dir.iterdir()) < 1_000_000


def test_average_rates_lie_between_consecutive_closings():
    rates = RateTable(7)
    for ccy in ("GBP", "EUR", "INR", "CAD"):
        for m in MONTHS:
            lo, hi = sorted((rates.closing[ccy][prev_month(m)], rates.closing[ccy][m]))
            assert lo <= rates.average[ccy][m] <= hi


def test_spot_rate_runs_between_month_ends():
    rates = RateTable(7)
    spot = rates.spot("GBP", date(2024, 12, 18))
    lo, hi = sorted((rates.closing["GBP"]["2024-11"], rates.closing["GBP"]["2024-12"]))
    assert lo <= spot <= hi
    assert rates.spot("GBP", date(2024, 12, 31)) == rates.closing["GBP"]["2024-12"]
    assert rates.spot("USD", date(2024, 12, 18)) == 1


def test_opening_equity_is_exact_to_the_cent(base_dir):
    rates = RateTable(7)
    ccy = {"US": "USD", "UK": "GBP", "DE": "EUR", "IN": "INR", "CA": "CAD"}
    for r in read(base_dir / "opening_equity.csv"):
        na = D(r["share_capital_lc"]) + D(r["retained_earnings_lc"])
        usd = na * rates.closing[ccy[r["entity"]]]["2023-12"]
        total = D(r["share_capital_usd"]) + D(r["retained_earnings_usd"]) + D(r["cta_usd"])
        assert usd == total


def test_cash_stays_positive_and_data_matches_the_documented_shape():
    books = GroupBooks(7, "base")
    books.run()
    assert all(v > 0 for v in books.min_cash.values())
    fees = [d for d in books.docs if d.kind == "fee"]
    assert len(fees) == 4 * 24
    assert sum(1 for d in books.docs if d.kind == "loan") == 1


def test_truth_records_the_injected_patterns(truth):
    inj = truth["injected"]
    assert (inj["timing"]["entity"], inj["timing"]["month"]) == ("UK", "2025-10")
    assert (inj["amount"]["entity"], inj["amount"]["usd"]) == ("DE", "45000")
    assert inj["unmapped"] is None
    assert set(truth["fx_difference"]) == {"UK", "DE", "IN", "CA"}
    assert len(truth["fx_difference"]["UK"]) == 24


def test_unmapped_scenario_adds_account_6199_to_in_only(unmapped_dir, base_dir):
    base = {(r["entity"], r["local_account"]) for r in read(base_dir / "tb_monthly.csv")}
    scen = read(unmapped_dir / "tb_monthly.csv")
    new = {(r["entity"], r["local_account"]) for r in scen} - base
    assert new == {("IN", "6199")}
    mapped = {(r["entity"], r["local_account"]) for r in read(unmapped_dir / "mapping.csv")}
    assert ("IN", "6199") not in mapped
    assert json.loads((unmapped_dir / "truth.json").read_text())["injected"]["unmapped"]
