"""Seeded synthetic group books: five entities, 24 months, balanced journals.

Properties of the data (all synthetic):

* Every entity ledger is built from balanced journals in integer cents, so each local
  trial balance sums to zero in every month.
* Opening balances are multiples of 10,000 local units, which keeps the opening
  translated equity exact to the cent.
* The parent invoices each subsidiary a monthly management fee in USD, left unsettled.
  Subsidiaries book at the transaction-date spot rate and remeasure the USD payable at
  each month-end, so the translated payable equals the parent's USD receivable.
* Injected patterns: UK books the October 2025 fee in November 2025 (timing), DE books
  the March 2025 fee of 50,000 as 5,000 (amount), and the ``unmapped`` scenario posts
  IN's June 2025 spend to local account 6199, which has no mapping.
"""

from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .chart import (
    CURRENCY,
    ENTITIES,
    FORMATION,
    GROUP_ACCOUNTS,
    PARENT,
    PROFILES,
    SUBSIDIARIES,
    UNMAPPED_ACCOUNT,
    LocalAccount,
    counterparty_of,
    local_chart_for,
)
from .fx import MONTHS, OPENING_MONTH, RateTable
from .ledger import Ledger

CENT = Decimal("0.01")
FEES_USD = {
    "UK": (52_000, 55_000),
    "DE": (48_000, 50_000),
    "IN": (38_000, 40_000),
    "CA": (33_000, 35_000),
}
LOAN_USD = 3_000_000
LOAN_RATE_MONTHLY = Decimal("0.005")
DIVIDEND = {"entity": "UK", "date": date(2024, 12, 18), "lc_units": 1_500_000}
TIMING_CASE = {"entity": "UK", "month": "2025-10", "booked": "2025-11-03"}
AMOUNT_CASE = {"entity": "DE", "month": "2025-03", "booked_usd": 5_000}

FEE_INCOME = {"UK": "4501", "DE": "4502", "IN": "4503", "CA": "4504"}
RECEIVABLE = {"UK": "1411", "DE": "1412", "IN": "1413", "CA": "1414"}
INVESTMENT = {"UK": "1431", "DE": "1432", "IN": "1433", "CA": "1434"}
DIVIDEND_INCOME = {"UK": "4601", "DE": "4602", "IN": "4603", "CA": "4604"}

SEASON = {
    1: 0.97,
    2: 1.0,
    3: 1.03,
    4: 1.0,
    5: 1.01,
    6: 1.02,
    7: 0.99,
    8: 0.95,
    9: 1.03,
    10: 1.04,
    11: 1.02,
    12: 0.92,
}
REVENUE_SPLIT = (("4000", 0.40), ("4010", 0.20), ("4100", 0.25), ("4200", 0.10))
SUPPLIER_COSTS = (
    ("5000", 0.17),
    ("6000", 0.035),
    ("6010", 0.005),
    ("6100", 0.028),
    ("6110", 0.004),
    ("6200", 0.005),
    ("6210", 0.006),
    ("6300", 0.013),
    ("6310", 0.004),
    ("6400", 0.022),
    ("6410", 0.003),
    ("6500", 0.007),
    ("6600", 0.006),
    ("6700", 0.006),
    ("6800", 0.001),
)


def to_cents(x: Decimal) -> int:
    return int((x * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def money(cents: int) -> str:
    return str((Decimal(cents) / 100).quantize(CENT))


def frac(cents: int, factor: float) -> int:
    return int(round(cents * factor))


def lc_from_usd(usd_cents: int, rate: Decimal) -> int:
    return to_cents((Decimal(usd_cents) / 100 / rate).quantize(CENT, rounding=ROUND_HALF_UP))


def month_of(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


@dataclass
class IcDoc:
    doc_id: str
    kind: str  # fee, interest, loan
    buyer: str
    seller_date: date
    buyer_date: date
    seller_usd: int  # cents
    buyer_usd: int  # cents


def build_ic_docs() -> list[IcDoc]:
    docs: list[IcDoc] = []
    for m in MONTHS:
        y, mo = int(m[:4]), int(m[5:])
        for sub in SUBSIDIARIES:
            usd = FEES_USD[sub][0 if y == 2024 else 1] * 100
            d = date(y, mo, 15)
            doc = IcDoc(f"FEE-{m}-{sub}", "fee", sub, d, d, usd, usd)
            if sub == TIMING_CASE["entity"] and m == TIMING_CASE["month"]:
                doc.buyer_date = date.fromisoformat(TIMING_CASE["booked"])
            if sub == AMOUNT_CASE["entity"] and m == AMOUNT_CASE["month"]:
                doc.buyer_usd = AMOUNT_CASE["booked_usd"] * 100
            docs.append(doc)
        interest = to_cents(Decimal(LOAN_USD) * LOAN_RATE_MONTHLY)
        d = date(y, mo, 28)
        docs.append(IcDoc(f"INT-{m}-IN", "interest", "IN", d, d, interest, interest))
    loan_day = date(2024, 1, 10)
    docs.append(
        IcDoc("LOAN-2024-01-IN", "loan", "IN", loan_day, loan_day, LOAN_USD * 100, LOAN_USD * 100)
    )
    return sorted(docs, key=lambda x: (x.seller_date, x.doc_id))


def r10k(units: Decimal) -> int:
    return int((units / 10_000).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) * 10_000


@dataclass
class Opening:
    balances: dict[str, int]  # cents, debit positive, includes 3000 and 3100
    share_capital_lc: int
    retained_earnings_lc: int


def opening_balances(entity: str, rates: RateTable) -> Opening:
    p = PROFILES[entity]
    c0 = rates.closing[CURRENCY[entity]][OPENING_MONTH]
    scale = Decimal(p.monthly_revenue_usd) / c0  # local units per month
    items = {
        "1010": 1.2,
        "1020": 0.1,
        "1100": 1.1,
        "1200": 0.15,
        "1210": 0.03,
        "1300": 0.08,
        "1500": 0.45,
        "1510": 0.2,
        "1520": 0.15,
        "1550": -0.25,
        "1560": -0.1,
        "1570": -0.05,
        "2010": -0.2,
        "2020": -0.06,
        "2040": -0.46,
        "2200": -0.12,
        "2210": -0.04,
        "2400": -0.12,
        "2600": -0.3,
    }
    if p.indirect_tax > 0:
        items["2300"] = -0.08
    bal = {code: r10k(scale * Decimal(str(w))) * 100 for code, w in items.items()}
    if entity == PARENT:
        for sub in SUBSIDIARIES:
            bal[INVESTMENT[sub]] = to_cents(
                Decimal(PROFILES[sub].share_capital_lc) * PROFILES[sub].hist_share_rate
            )
    na = sum(bal.values())
    sc = p.share_capital_lc * 100
    re_cents = na - sc
    if re_cents <= 0:
        raise ValueError(f"{entity}: opening retained earnings must be positive")
    bal["3000"] = -sc
    bal["3100"] = -re_cents
    return Opening(bal, sc, re_cents)


class GroupBooks:
    def __init__(self, seed: int, scenario: str) -> None:
        if scenario not in {"base", "unmapped"}:
            raise ValueError("scenario must be 'base' or 'unmapped'")
        self.seed = seed
        self.scenario = scenario
        self.rates = RateTable(seed)
        self.docs = build_ic_docs()
        self.tb_rows: list[dict[str, str]] = []
        self.ic_rows: list[dict[str, str]] = []
        self.dividend_rows: list[dict[str, str]] = []
        self.opening_rows: list[dict[str, str]] = []
        self.remeasure_lc: dict[tuple[str, str], int] = {}
        self.seller_usd: dict[tuple[str, str], int] = {}
        self.buyer_lc: dict[tuple[str, str], int] = {}
        self.min_cash: dict[str, int] = {}

    # ---- intercompany ---------------------------------------------------
    def _seller_side(self, ledger: Ledger, doc: IcDoc) -> None:
        usd = doc.seller_usd
        d = doc.seller_date
        if doc.kind == "fee":
            ledger.post((RECEIVABLE[doc.buyer], usd), (FEE_INCOME[doc.buyer], -usd))
            lines = [("IC_RECEIVABLE", usd), ("IC_REVENUE", -usd)]
        elif doc.kind == "interest":
            ledger.post((RECEIVABLE[doc.buyer], usd), ("4513", -usd))
            lines = [("IC_RECEIVABLE", usd), ("IC_INTEREST_INCOME", -usd)]
        else:
            ledger.post(("1420", usd), ("1010", -usd))
            lines = [("IC_LOAN_RECEIVABLE", usd)]
        key = (doc.buyer, month_of(d))
        if doc.kind != "loan":
            self.seller_usd[key] = self.seller_usd.get(key, 0) + usd
        for group, cents in lines:
            self._ic_line(PARENT, doc.buyer, doc.doc_id, group, cents, usd, d, Decimal("1"))

    def _buyer_side(self, ledger: Ledger, doc: IcDoc, usd_booked: dict[str, int]) -> None:
        sub = doc.buyer
        d = doc.buyer_date
        spot = self.rates.spot(CURRENCY[sub], d)
        lc = lc_from_usd(doc.buyer_usd, spot)
        if doc.kind == "fee":
            ledger.post(("5500", lc), ("2510", -lc))
            lines = [("IC_EXPENSE", lc), ("IC_PAYABLE", -lc)]
            usd_booked["2510"] += doc.buyer_usd
        elif doc.kind == "interest":
            ledger.post(("5510", lc), ("2510", -lc))
            lines = [("IC_INTEREST_EXPENSE", lc), ("IC_PAYABLE", -lc)]
            usd_booked["2510"] += doc.buyer_usd
        else:
            ledger.post(("1010", lc), ("2610", -lc))
            lines = [("IC_LOAN_PAYABLE", -lc)]
            usd_booked["2610"] += doc.buyer_usd
        if doc.kind != "loan":
            key = (sub, month_of(d))
            self.buyer_lc[key] = self.buyer_lc.get(key, 0) + lc
        for group, cents in lines:
            self._ic_line(sub, PARENT, doc.doc_id, group, cents, doc.buyer_usd, d, spot)

    def _ic_line(self, entity, counterparty, doc_id, group, lc_cents, tx_cents, d, spot) -> None:
        self.ic_rows.append(
            {
                "entity": entity,
                "counterparty": counterparty,
                "ic_doc_id": doc_id,
                "group_account": group,
                "lc_amount": money(lc_cents),
                "tx_amount": money(tx_cents),
                "tx_currency": "USD",
                "tx_date": d.isoformat(),
                "spot_rate": str(spot),
            }
        )

    def _remeasure(self, ledger: Ledger, sub: str, month: str, usd_booked: dict[str, int]) -> None:
        closing = self.rates.closing[CURRENCY[sub]][month]
        total = 0
        for acct in ("2510", "2610"):
            target = lc_from_usd(usd_booked[acct], closing)
            adj = target - (-ledger.balance[acct])
            if adj:
                ledger.post(("5520", adj), (acct, -adj))
                total += adj
        self.remeasure_lc[(sub, month)] = total

    # ---- one entity, one month -------------------------------------------
    def _book_month(
        self, ledger: Ledger, entity: str, month: str, idx: int, rng: random.Random, state: dict
    ) -> None:
        p = PROFILES[entity]
        c0 = self.rates.closing[CURRENCY[entity]][OPENING_MONTH]
        base = int(Decimal(p.monthly_revenue_usd) * 100 / c0)
        mo = int(month[5:])
        rev = frac(base, (1.008**idx) * SEASON[mo] * (1 + rng.uniform(-0.03, 0.03)))
        t = float(p.indirect_tax)
        bal = ledger.balance

        # settle last month's payroll liabilities and indirect tax
        for acct in ("2200", "2210"):
            if bal[acct]:
                ledger.post((acct, -bal[acct]), ("1010", bal[acct]))
        if t and bal["2300"] < 0:
            paid = -bal["2300"]
            ledger.post(("2300", paid), ("1010", -paid))
        if mo == 2:
            pool = state.pop("bonus_pool", 0)
            if pool:
                ledger.post(("2040", pool), ("1010", -pool))

        # invoicing and collections
        tax = frac(rev, t)
        split = [(a, frac(rev, w)) for a, w in REVENUE_SPLIT]
        split.append(("4300", rev - sum(c for _, c in split)))
        ledger.post(("1100", rev + tax), *[(a, -c) for a, c in split], ("2300", -tax))
        coll = min(bal["1100"], frac(bal["1100"] - rev - tax, 0.62) + frac(rev + tax, 0.30))
        ledger.post(("1010", coll), ("1100", -coll))

        # payroll
        sal = frac(rev, 0.30)
        ot = frac(rev, 0.03)
        gross = sal + ot
        emp = frac(gross, float(p.employer_tax))
        ben = frac(rev, 0.03)
        bonus = frac(rev, 0.04)
        net_pay = frac(gross, 0.72)
        ledger.post(
            ("5100", sal),
            ("5110", ot),
            ("5200", emp),
            ("5210", ben),
            ("5300", bonus),
            ("1010", -net_pay),
            ("2200", -(gross - net_pay + emp)),
            ("2210", -ben),
            ("2040", -bonus),
        )

        # supplier invoices, accrual settlement and payments
        costs = [(a, frac(rev, w)) for a, w in SUPPLIER_COSTS]
        net = sum(c for _, c in costs)
        input_tax = frac(net, 0.5 * t)
        invoice = net + input_tax
        accrue = frac(invoice, 0.08)
        if bal["2020"]:
            old = -bal["2020"]
            ledger.post(("2020", old), ("2010", -old))
        ledger.post(*costs, ("2300", input_tax), ("2010", -(invoice - accrue)), ("2020", -accrue))
        pay = min(
            -bal["2010"],
            frac(-bal["2010"] - (invoice - accrue), 0.8) + frac(invoice - accrue, 0.35),
        )
        ledger.post(("2010", pay), ("1010", -pay))

        # capex and depreciation
        capex = frac(rev, 0.01)
        c1, c2 = frac(capex, 0.5), frac(capex, 0.3)
        ledger.post(("1500", c1), ("1510", c2), ("1520", capex - c1 - c2), ("1010", -capex))
        d1, d2, d3 = (frac(bal[a], 1 / 48) for a in ("1500", "1510", "1520"))
        ledger.post(("6900", d1 + d2 + d3), ("1550", -d1), ("1560", -d2), ("1570", -d3))

        # interest
        earned = frac(bal["1010"], 0.0017)
        loan_int = frac(-bal["2600"], 0.006)
        ledger.post(("1010", earned), ("4900", -earned))
        ledger.post(("6950", loan_int), ("1010", -loan_int))

        # intercompany bookings
        if entity == PARENT:
            for doc in self.docs:
                if month_of(doc.seller_date) == month:
                    self._seller_side(ledger, doc)
        else:
            usd_booked = state["usd_booked"]
            for doc in self.docs:
                if doc.buyer == entity and month_of(doc.buyer_date) == month:
                    self._buyer_side(ledger, doc, usd_booked)
            self._remeasure(ledger, entity, month, usd_booked)

        # dividend
        if entity == DIVIDEND["entity"] and month_of(DIVIDEND["date"]) == month:
            lc = DIVIDEND["lc_units"] * 100
            ledger.post(("3200", lc), ("1010", -lc))
        if entity == PARENT and month_of(DIVIDEND["date"]) == month:
            spot = self.rates.spot(CURRENCY[DIVIDEND["entity"]], DIVIDEND["date"])
            usd = to_cents(Decimal(DIVIDEND["lc_units"]) * spot)
            ledger.post(("1010", usd), (DIVIDEND_INCOME[DIVIDEND["entity"]], -usd))

        # unmapped scenario: IN books new tooling spend to an account without a mapping
        if self.scenario == "unmapped" and entity == "IN" and month == "2025-06":
            spend = 45_000_000
            ledger.post((UNMAPPED_ACCOUNT[0], spend), ("1010", -spend))

        # income tax
        pbt = -sum(v for a, v in ledger.activity.items() if a not in {"3200", "7000"})
        due = frac(max(pbt, 0), float(p.income_tax))
        if mo in (3, 6, 9, 12) and bal["2400"]:
            owed = -bal["2400"]
            ledger.post(("2400", owed), ("1010", -owed))
        ledger.post(("7000", due), ("2400", -due))
        if mo == 12:
            state["bonus_pool"] = -bal["2040"]

    def _emit(self, ledger: Ledger, entity: str, month: str) -> None:
        for code, cents in ledger.trial_balance():
            self.tb_rows.append(
                {"entity": entity, "month": month, "local_account": code, "amount": money(cents)}
            )

    def run(self) -> None:
        openings = {e: opening_balances(e, self.rates) for e in ENTITIES}
        ledgers: dict[str, Ledger] = {}
        states: dict[str, dict] = {}
        for e in ENTITIES:
            accounts = local_chart_for(e)
            ledger = Ledger(e, accounts, openings[e].balances)
            if self.scenario == "unmapped" and e == "IN":
                ledger.add_account(
                    LocalAccount(UNMAPPED_ACCOUNT[0], UNMAPPED_ACCOUNT[1], "", "activity")
                )
            ledgers[e] = ledger
            states[e] = {
                "usd_booked": {"2510": 0, "2610": 0},
                "bonus_pool": -openings[e].balances.get("2040", 0),
            }
        rngs = {e: random.Random(f"{self.seed}:books:{e}") for e in ENTITIES}
        for idx, month in enumerate(MONTHS, start=1):
            for e in ENTITIES:
                led = ledgers[e]
                self._book_month(led, e, month, idx, rngs[e], states[e])
                self.min_cash[e] = min(
                    self.min_cash.get(e, led.balance["1010"]), led.balance["1010"]
                )
                self._emit(led, e, month)
                led.close_month()
        self._opening_equity(openings)
        self._dividends()

    def _opening_equity(self, openings: dict[str, Opening]) -> None:
        for e in ENTITIES:
            p, o = PROFILES[e], openings[e]
            c0 = self.rates.closing[CURRENCY[e]][OPENING_MONTH]
            na = Decimal(o.share_capital_lc + o.retained_earnings_lc) / 100
            sc_usd = (Decimal(o.share_capital_lc) / 100 * p.hist_share_rate).quantize(CENT)
            re_usd = (Decimal(o.retained_earnings_lc) / 100 * p.hist_re_rate).quantize(CENT)
            cta = (na * c0).quantize(CENT) - sc_usd - re_usd
            self.opening_rows.append(
                {
                    "entity": e,
                    "share_capital_lc": money(o.share_capital_lc),
                    "share_capital_usd": str(sc_usd),
                    "retained_earnings_lc": money(o.retained_earnings_lc),
                    "retained_earnings_usd": str(re_usd),
                    "cta_usd": str(cta),
                }
            )

    def _dividends(self) -> None:
        spot = self.rates.spot(CURRENCY[DIVIDEND["entity"]], DIVIDEND["date"])
        self.dividend_rows.append(
            {
                "entity": DIVIDEND["entity"],
                "declaration_date": DIVIDEND["date"].isoformat(),
                "lc_amount": money(DIVIDEND["lc_units"] * 100),
                "spot_rate": str(spot),
            }
        )

    # ---- truth -----------------------------------------------------------
    def truth(self) -> dict:
        """Expected IC FX difference per subsidiary and month, from the generator's own flows."""
        booking_flow: dict[tuple[str, str], Decimal] = {}
        t = TIMING_CASE
        fee = next(d for d in self.docs if d.doc_id == f"FEE-{t['month']}-{t['entity']}")
        amount = Decimal(fee.seller_usd) / 100
        booking_flow[(t["entity"], t["month"])] = amount
        booking_flow[(t["entity"], month_of(date.fromisoformat(t["booked"])))] = -amount
        a = AMOUNT_CASE
        afee = next(d for d in self.docs if d.doc_id == f"FEE-{a['month']}-{a['entity']}")
        booking_flow[(a["entity"], a["month"])] = Decimal(afee.seller_usd - afee.buyer_usd) / 100
        out: dict[str, dict[str, str]] = {}
        for sub in SUBSIDIARIES:
            ccy = CURRENCY[sub]
            out[sub] = {}
            for m in MONTHS:
                avg = self.rates.average[ccy][m]
                f_usd = Decimal(self.seller_usd.get((sub, m), 0)) / 100
                e_usd = Decimal(self.buyer_lc.get((sub, m), 0)) / 100 * avg
                r_usd = Decimal(self.remeasure_lc.get((sub, m), 0)) / 100 * avg
                diff = f_usd - e_usd - r_usd - booking_flow.get((sub, m), Decimal(0))
                out[sub][m] = str(diff.quantize(CENT, rounding=ROUND_HALF_UP))
        return {
            "seed": self.seed,
            "scenario": self.scenario,
            "fx_difference": out,
            "injected": {
                "timing": {
                    "entity": t["entity"],
                    "month": t["month"],
                    "booked_by_buyer_in": month_of(date.fromisoformat(t["booked"])),
                    "ic_doc_id": fee.doc_id,
                    "usd": str(amount),
                },
                "amount": {
                    "entity": a["entity"],
                    "month": a["month"],
                    "ic_doc_id": afee.doc_id,
                    "usd": str(Decimal(afee.seller_usd - afee.buyer_usd) / 100),
                },
                "unmapped": (
                    {"entity": "IN", "local_account": UNMAPPED_ACCOUNT[0], "month": "2025-06"}
                    if self.scenario == "unmapped"
                    else None
                ),
            },
        }

    # ---- master data ------------------------------------------------------
    def entity_rows(self) -> list[dict[str, str]]:
        return [
            {
                "entity": e,
                "functional_currency": CURRENCY[e],
                "parent": "" if e == PARENT else PARENT,
                "formation_date": FORMATION[e],
            }
            for e in ENTITIES
        ]

    def coa_rows(self) -> list[dict[str, str]]:
        rows = []
        for e in ENTITIES:
            for a in local_chart_for(e):
                rows.append(
                    {
                        "entity": e,
                        "local_account": a.code,
                        "name": a.name,
                        "basis": a.basis,
                        "counterparty": counterparty_of(e, a),
                    }
                )
            if self.scenario == "unmapped" and e == "IN":
                rows.append(
                    {
                        "entity": e,
                        "local_account": UNMAPPED_ACCOUNT[0],
                        "name": UNMAPPED_ACCOUNT[1],
                        "basis": "activity",
                        "counterparty": "",
                    }
                )
        return rows

    def mapping_rows(self) -> list[dict[str, str]]:
        types = {g.code: g.account_type for g in GROUP_ACCOUNTS}
        return [
            {
                "entity": e,
                "local_account": a.code,
                "group_account": a.group,
                "account_type": types[a.group],
            }
            for e in ENTITIES
            for a in local_chart_for(e)
        ]


def write_csv(path: Path, rows: list[dict[str, str]], fields: list[str]) -> None:
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate(out: Path, seed: int = 7, scenario: str = "base") -> dict:
    """Write the eight input files plus group_accounts.csv and truth.json into ``out``."""
    books = GroupBooks(seed, scenario)
    books.run()
    out.mkdir(parents=True, exist_ok=True)
    write_csv(
        out / "entities.csv",
        books.entity_rows(),
        ["entity", "functional_currency", "parent", "formation_date"],
    )
    write_csv(
        out / "coa_local.csv",
        books.coa_rows(),
        ["entity", "local_account", "name", "basis", "counterparty"],
    )
    write_csv(
        out / "mapping.csv",
        books.mapping_rows(),
        ["entity", "local_account", "group_account", "account_type"],
    )
    write_csv(
        out / "group_accounts.csv",
        [
            {
                "group_account": g.code,
                "name": g.name,
                "account_type": g.account_type,
                "section": g.section,
                "sort_order": str(i),
            }
            for i, g in enumerate(GROUP_ACCOUNTS, 1)
        ],
        ["group_account", "name", "account_type", "section", "sort_order"],
    )
    write_csv(out / "tb_monthly.csv", books.tb_rows, ["entity", "month", "local_account", "amount"])
    write_csv(
        out / "fx_rates.csv",
        books.rates.rows(),
        ["month", "currency", "closing", "average", "historical"],
    )
    write_csv(
        out / "ic_lines.csv",
        books.ic_rows,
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
    )
    write_csv(
        out / "dividends.csv",
        books.dividend_rows,
        ["entity", "declaration_date", "lc_amount", "spot_rate"],
    )
    write_csv(
        out / "opening_equity.csv",
        books.opening_rows,
        [
            "entity",
            "share_capital_lc",
            "share_capital_usd",
            "retained_earnings_lc",
            "retained_earnings_usd",
            "cta_usd",
        ],
    )
    truth = books.truth()
    (out / "truth.json").write_text(json.dumps(truth, indent=2, sort_keys=True) + "\n")
    return truth
