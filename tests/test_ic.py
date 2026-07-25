from decimal import Decimal as D

from conftest import rows


def test_exactly_one_timing_difference_uk_october_reversing_in_november(con):
    got = rows(
        con,
        "SELECT month, entity, ic_doc_id, difference_usd, note FROM ic_reconciliation"
        " WHERE classification = 'timing'",
    )
    assert got == [("2025-10", "UK", "FEE-2025-10-UK", D("55000"), "booked by buyer in 2025-11")]
    flow = dict(
        rows(
            con,
            "SELECT month, flow_usd FROM ic_booking_flow WHERE buyer = 'UK' AND flow_usd <> 0",
        )
    )
    assert flow == {"2025-10": D("55000"), "2025-11": D("-55000")}


def test_exactly_one_amount_difference_de_march_45000(con):
    got = rows(
        con,
        "SELECT month, entity, difference_usd, seller_usd, buyer_usd FROM ic_reconciliation"
        " WHERE classification = 'amount'",
    )
    assert got == [("2025-03", "DE", D("45000"), D("50000"), D("5000"))]


def test_every_other_difference_is_fx_and_matches_truth_within_one_dollar(con, truth):
    classes = {r[0] for r in rows(con, "SELECT DISTINCT classification FROM ic_reconciliation")}
    assert classes == {"fx", "timing", "amount"}
    sql = dict(
        ((e, m), v)
        for e, m, v in rows(con, "SELECT entity, month, fx_usd FROM ic_fx_by_entity_month")
    )
    checked = 0
    for entity, by_month in truth["fx_difference"].items():
        for month, expected in by_month.items():
            assert abs(sql.get((entity, month), D(0)) - D(expected)) < 1, (entity, month)
            checked += 1
    assert checked == 4 * 24


def test_fx_differences_are_material_not_rounding_noise(con):
    big = rows(con, "SELECT COUNT(*) FROM ic_fx_by_entity_month WHERE ABS(fx_usd) > 100")[0][0]
    assert big > 60


def test_late_booked_document_carries_its_fx_part_in_the_booking_month(con):
    got = rows(
        con,
        "SELECT month FROM ic_reconciliation WHERE ic_doc_id = 'FEE-2025-10-UK'"
        " AND classification = 'fx'",
    )
    assert got == [("2025-11",)]


def test_amount_error_split_into_booking_and_fx_parts(con):
    parts = rows(
        con,
        "SELECT classification, difference_usd, seller_usd, buyer_usd FROM ic_reconciliation"
        " WHERE ic_doc_id = 'FEE-2025-03-DE' ORDER BY classification",
    )
    assert [p[0] for p in parts] == ["amount", "fx"]
    fx = parts[1]
    # booked 5,000 USD at spot, translated at the average rate: fx part = 5,000 - translated
    assert fx[1] == D("5000") - fx[3] + (fx[2] - D("50000"))


def test_eliminations_net_to_zero_and_ic_balances_vanish(con):
    assert (
        rows(
            con,
            "SELECT COUNT(*) FROM (SELECT month, elim_type, SUM(usd_amount) s"
            " FROM eliminations GROUP BY ALL HAVING ABS(SUM(usd_amount)) > 0.005)",
        )[0][0]
        == 0
    )
    left = rows(
        con,
        "SELECT month, group_account FROM consol_tb WHERE group_account IN ('IC_RECEIVABLE',"
        " 'IC_PAYABLE', 'IC_LOAN_RECEIVABLE', 'IC_LOAN_PAYABLE', 'IC_REVENUE', 'IC_EXPENSE',"
        " 'IC_INTEREST_INCOME', 'IC_INTEREST_EXPENSE', 'IC_REMEAS_FX') AND ABS(usd_amount) > 0",
    )
    assert left == []


def test_ic_suspense_holds_only_the_reported_booking_differences(con):
    got = dict(
        rows(
            con,
            "SELECT month, ROUND(usd_amount, 0) FROM consol_tb WHERE group_account = 'IC_SUSPENSE'",
        )
    )
    assert got["2025-02"] == 0 and got["2025-03"] == 45_000  # DE amount error from March
    assert got["2025-09"] == 45_000
    assert got["2025-10"] == 100_000  # plus the UK timing difference
    assert got["2025-11"] == 45_000  # UK reversed, DE amount error remains
    assert got["2025-12"] == 45_000


def test_suspense_matches_document_reconciliation_to_the_cent(con):
    worst = rows(
        con,
        "SELECT MAX(ABS(s.suspense - b.booking_usd)) FROM"
        " (SELECT month, pair_entity, SUM(usd_amount) suspense FROM eliminations"
        "  WHERE group_account = 'IC_SUSPENSE' GROUP BY ALL) s"
        " JOIN ic_booking_balance b ON b.buyer = s.pair_entity AND b.month = s.month",
    )[0][0]
    assert worst < D("0.05")


def test_ic_fx_diff_in_consolidated_pnl_equals_the_truth_file(con, truth):
    per_month = dict(
        rows(con, "SELECT month, usd_amount FROM consol_tb WHERE group_account = 'IC_FX_DIFF'")
    )
    for month in ("2024-03", "2025-10", "2025-11"):
        expected = -sum(D(truth["fx_difference"][e][month]) for e in truth["fx_difference"])
        assert abs(per_month[month] - expected) < 4


def test_loan_and_interest_documents_pair_cleanly(con):
    got = rows(
        con,
        "SELECT kind, classification, COUNT(*) FROM ic_docs WHERE buyer = 'IN'"
        " AND kind IN ('interest', 'loan') GROUP BY ALL ORDER BY kind",
    )
    assert got == [("interest", "fx", 24), ("loan", "fx", 1)]
