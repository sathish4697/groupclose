"""Group chart of accounts, entity-level local charts and entity master data.

Amounts everywhere use the debit-positive convention: assets, expenses and
dividends are positive; liabilities, equity and revenue are negative.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

PARENT = "US"
SUBSIDIARIES = ("UK", "DE", "IN", "CA")
ENTITIES = (PARENT, *SUBSIDIARIES)

CURRENCY = {"US": "USD", "UK": "GBP", "DE": "EUR", "IN": "INR", "CA": "CAD"}
FORMATION = {
    "US": "2012-03-01",
    "UK": "2016-09-01",
    "DE": "2018-04-01",
    "IN": "2019-07-01",
    "CA": "2020-02-01",
}

CA_ASSET, CA_LIAB, NCA, NCL, EQ = (
    "Current assets",
    "Current liabilities",
    "Non-current assets",
    "Non-current liabilities",
    "Equity",
)
REV, COST, OPEX, FIN, ICX = (
    "Revenue",
    "Cost of delivery",
    "Operating expenses",
    "Finance and tax",
    "Intercompany and consolidation",
)


@dataclass(frozen=True)
class GroupAccount:
    code: str
    name: str
    account_type: str
    section: str


GROUP_ACCOUNTS: tuple[GroupAccount, ...] = (
    GroupAccount("CASH", "Cash and bank", "asset", CA_ASSET),
    GroupAccount("AR_TRADE", "Trade receivables", "asset", CA_ASSET),
    GroupAccount("PREPAYMENTS", "Prepayments", "asset", CA_ASSET),
    GroupAccount("OTHER_RECEIVABLES", "Other receivables", "asset", CA_ASSET),
    GroupAccount("IC_RECEIVABLE", "Intercompany receivable", "asset", CA_ASSET),
    GroupAccount("IC_SUSPENSE", "Intercompany suspense (booking differences)", "asset", CA_ASSET),
    GroupAccount("SUSPENSE", "Unmapped local accounts", "asset", CA_ASSET),
    GroupAccount("IC_LOAN_RECEIVABLE", "Intercompany loan receivable", "asset", NCA),
    GroupAccount("INVESTMENT_IN_SUBS", "Investment in subsidiaries", "asset", NCA),
    GroupAccount("PPE_COST", "Property and equipment at cost", "asset", NCA),
    GroupAccount("PPE_ACCUM_DEPN", "Accumulated depreciation", "asset", NCA),
    GroupAccount("ROU_ASSET", "Right-of-use assets", "asset", NCA),
    GroupAccount("INTANGIBLES", "Software and intangibles", "asset", NCA),
    GroupAccount("AP_TRADE", "Trade payables", "liability", CA_LIAB),
    GroupAccount("ACCRUED_EXPENSES", "Accrued expenses", "liability", CA_LIAB),
    GroupAccount("ACCRUED_PAYROLL", "Accrued payroll and bonus", "liability", CA_LIAB),
    GroupAccount("DEFERRED_REVENUE", "Deferred revenue", "liability", CA_LIAB),
    GroupAccount("INDIRECT_TAX_PAYABLE", "VAT, GST and sales tax payable", "liability", CA_LIAB),
    GroupAccount("INCOME_TAX_PAYABLE", "Income tax payable", "liability", CA_LIAB),
    GroupAccount("PAYROLL_TAXES_PAYABLE", "Payroll taxes and pensions", "liability", CA_LIAB),
    GroupAccount("OTHER_PAYABLES", "Other payables", "liability", CA_LIAB),
    GroupAccount("IC_PAYABLE", "Intercompany payable", "liability", CA_LIAB),
    GroupAccount("LEASE_LIABILITY", "Lease liabilities", "liability", NCL),
    GroupAccount("BANK_LOANS", "Bank loans", "liability", NCL),
    GroupAccount("IC_LOAN_PAYABLE", "Intercompany loan payable", "liability", NCL),
    GroupAccount("SHARE_CAPITAL", "Share capital", "equity", EQ),
    GroupAccount("RETAINED_EARNINGS", "Retained earnings", "equity", EQ),
    GroupAccount("DIVIDENDS", "Dividends declared", "equity", EQ),
    GroupAccount("CTA", "Cumulative translation adjustment", "equity", EQ),
    GroupAccount("REV_CONSULTING", "Consulting revenue", "revenue", REV),
    GroupAccount("REV_MANAGED_SERVICES", "Managed services revenue", "revenue", REV),
    GroupAccount("REV_LICENSES", "Licence and maintenance revenue", "revenue", REV),
    GroupAccount("REV_OTHER", "Other revenue", "revenue", REV),
    GroupAccount("COST_SUBCONTRACTORS", "Subcontractors", "expense", COST),
    GroupAccount("COST_SALARIES", "Salaries and wages", "expense", COST),
    GroupAccount("COST_PAYROLL_TAX", "Employer payroll taxes", "expense", COST),
    GroupAccount("COST_BENEFITS", "Benefits and pensions", "expense", COST),
    GroupAccount("COST_BONUS", "Bonus", "expense", COST),
    GroupAccount("COST_RENT", "Rent and utilities", "expense", OPEX),
    GroupAccount("COST_SOFTWARE", "Software and IT", "expense", OPEX),
    GroupAccount("COST_PROFESSIONAL_FEES", "Professional fees", "expense", OPEX),
    GroupAccount("COST_MARKETING", "Marketing and events", "expense", OPEX),
    GroupAccount("COST_TRAVEL", "Travel and entertainment", "expense", OPEX),
    GroupAccount("COST_OFFICE", "Office, telecoms, training and insurance", "expense", OPEX),
    GroupAccount("COST_BANK_CHARGES", "Bank charges", "expense", OPEX),
    GroupAccount("COST_DEPRECIATION", "Depreciation and amortisation", "expense", OPEX),
    GroupAccount("INTEREST_INCOME", "Bank interest income", "revenue", FIN),
    GroupAccount("INTEREST_EXPENSE", "Interest expense", "expense", FIN),
    GroupAccount("FX_GAIN_LOSS", "Foreign exchange gain or loss", "expense", FIN),
    GroupAccount("INCOME_TAX_EXPENSE", "Income tax expense", "expense", FIN),
    GroupAccount("IC_REVENUE", "Intercompany management fee income", "revenue", ICX),
    GroupAccount("IC_INTEREST_INCOME", "Intercompany interest income", "revenue", ICX),
    GroupAccount("DIVIDEND_INCOME", "Intercompany dividend income", "revenue", ICX),
    GroupAccount("IC_EXPENSE", "Intercompany management fee expense", "expense", ICX),
    GroupAccount("IC_INTEREST_EXPENSE", "Intercompany interest expense", "expense", ICX),
    GroupAccount("IC_REMEAS_FX", "Intercompany balance remeasurement", "expense", ICX),
    GroupAccount("IC_FX_DIFF", "Intercompany FX differences", "expense", ICX),
    GroupAccount("IC_BOOKING_DIFF", "Intercompany booking differences", "expense", ICX),
)


@dataclass(frozen=True)
class LocalAccount:
    code: str
    name: str
    group: str
    basis: str  # "balance" (month-end balance) or "activity" (movement in the month)
    scope: str = "all"  # "all", "parent" or "sub"


def _b(code: str, name: str, group: str, scope: str = "all") -> LocalAccount:
    return LocalAccount(code, name, group, "balance", scope)


def _a(code: str, name: str, group: str, scope: str = "all") -> LocalAccount:
    return LocalAccount(code, name, group, "activity", scope)


LOCAL_CHART: tuple[LocalAccount, ...] = (
    _b("1010", "Operating bank account", "CASH"),
    _b("1020", "Payroll bank account", "CASH"),
    _b("1030", "Petty cash", "CASH"),
    _b("1100", "Trade receivables", "AR_TRADE"),
    _b("1200", "Prepaid expenses", "PREPAYMENTS"),
    _b("1210", "Prepaid insurance", "PREPAYMENTS"),
    _b("1220", "Prepaid software", "PREPAYMENTS"),
    _b("1300", "Security deposits", "OTHER_RECEIVABLES"),
    _b("1310", "Employee advances", "OTHER_RECEIVABLES"),
    _b("1320", "Other receivables", "OTHER_RECEIVABLES"),
    _b("1411", "Intercompany receivable UK", "IC_RECEIVABLE", "parent"),
    _b("1412", "Intercompany receivable DE", "IC_RECEIVABLE", "parent"),
    _b("1413", "Intercompany receivable IN", "IC_RECEIVABLE", "parent"),
    _b("1414", "Intercompany receivable CA", "IC_RECEIVABLE", "parent"),
    _b("1420", "Intercompany loan receivable IN", "IC_LOAN_RECEIVABLE", "parent"),
    _b("1431", "Investment in UK", "INVESTMENT_IN_SUBS", "parent"),
    _b("1432", "Investment in DE", "INVESTMENT_IN_SUBS", "parent"),
    _b("1433", "Investment in IN", "INVESTMENT_IN_SUBS", "parent"),
    _b("1434", "Investment in CA", "INVESTMENT_IN_SUBS", "parent"),
    _b("1500", "Computers at cost", "PPE_COST"),
    _b("1510", "Furniture at cost", "PPE_COST"),
    _b("1520", "Leasehold improvements at cost", "PPE_COST"),
    _b("1550", "Accumulated depreciation computers", "PPE_ACCUM_DEPN"),
    _b("1560", "Accumulated depreciation furniture", "PPE_ACCUM_DEPN"),
    _b("1570", "Accumulated depreciation leasehold", "PPE_ACCUM_DEPN"),
    _b("1600", "Right-of-use asset property", "ROU_ASSET"),
    _b("1700", "Capitalised software", "INTANGIBLES"),
    _b("1710", "Accumulated amortisation software", "INTANGIBLES"),
    _b("2010", "Trade payables", "AP_TRADE"),
    _b("2015", "Trade payables foreign suppliers", "AP_TRADE"),
    _b("2020", "Accrued expenses", "ACCRUED_EXPENSES"),
    _b("2030", "Accrued salaries", "ACCRUED_PAYROLL"),
    _b("2040", "Accrued bonus", "ACCRUED_PAYROLL"),
    _b("2050", "Accrued leave", "ACCRUED_PAYROLL"),
    _b("2100", "Deferred revenue", "DEFERRED_REVENUE"),
    _b("2200", "Payroll taxes payable", "PAYROLL_TAXES_PAYABLE"),
    _b("2210", "Pension and benefits payable", "PAYROLL_TAXES_PAYABLE"),
    _b("2300", "VAT, GST and sales tax payable", "INDIRECT_TAX_PAYABLE"),
    _b("2400", "Income tax payable", "INCOME_TAX_PAYABLE"),
    _b("2500", "Lease liability property", "LEASE_LIABILITY"),
    _b("2510", "Intercompany payable US", "IC_PAYABLE", "sub"),
    _b("2600", "Bank term loan", "BANK_LOANS"),
    _b("2610", "Intercompany loan payable US", "IC_LOAN_PAYABLE", "sub"),
    _b("2900", "Other payables", "OTHER_PAYABLES"),
    _b("3000", "Share capital", "SHARE_CAPITAL"),
    _b("3100", "Retained earnings brought forward", "RETAINED_EARNINGS"),
    _a("3200", "Dividends declared", "DIVIDENDS"),
    _a("4000", "Consulting time and materials", "REV_CONSULTING"),
    _a("4010", "Consulting fixed fee", "REV_CONSULTING"),
    _a("4020", "Consulting expenses recharged", "REV_CONSULTING"),
    _a("4100", "Managed services", "REV_MANAGED_SERVICES"),
    _a("4110", "Support retainers", "REV_MANAGED_SERVICES"),
    _a("4200", "Licence resale", "REV_LICENSES"),
    _a("4210", "Software maintenance", "REV_LICENSES"),
    _a("4300", "Other revenue", "REV_OTHER"),
    _a("4501", "Management fee income UK", "IC_REVENUE", "parent"),
    _a("4502", "Management fee income DE", "IC_REVENUE", "parent"),
    _a("4503", "Management fee income IN", "IC_REVENUE", "parent"),
    _a("4504", "Management fee income CA", "IC_REVENUE", "parent"),
    _a("4513", "Intercompany interest income IN", "IC_INTEREST_INCOME", "parent"),
    _a("4601", "Dividend income UK", "DIVIDEND_INCOME", "parent"),
    _a("4602", "Dividend income DE", "DIVIDEND_INCOME", "parent"),
    _a("4603", "Dividend income IN", "DIVIDEND_INCOME", "parent"),
    _a("4604", "Dividend income CA", "DIVIDEND_INCOME", "parent"),
    _a("4900", "Bank interest income", "INTEREST_INCOME"),
    _a("5000", "Subcontractors", "COST_SUBCONTRACTORS"),
    _a("5100", "Base salaries", "COST_SALARIES"),
    _a("5110", "Overtime", "COST_SALARIES"),
    _a("5200", "Employer payroll taxes", "COST_PAYROLL_TAX"),
    _a("5210", "Pension contributions", "COST_BENEFITS"),
    _a("5220", "Health insurance", "COST_BENEFITS"),
    _a("5300", "Bonus", "COST_BONUS"),
    _a("5500", "Intercompany management fee expense", "IC_EXPENSE", "sub"),
    _a("5510", "Intercompany interest expense", "IC_INTEREST_EXPENSE", "sub"),
    _a("5520", "Intercompany remeasurement gain or loss", "IC_REMEAS_FX", "sub"),
    _a("6000", "Office rent", "COST_RENT"),
    _a("6010", "Utilities", "COST_RENT"),
    _a("6100", "Software subscriptions", "COST_SOFTWARE"),
    _a("6110", "IT hardware expensed", "COST_SOFTWARE"),
    _a("6120", "Cloud hosting", "COST_SOFTWARE"),
    _a("6200", "Legal fees", "COST_PROFESSIONAL_FEES"),
    _a("6210", "Audit and accounting", "COST_PROFESSIONAL_FEES"),
    _a("6300", "Marketing", "COST_MARKETING"),
    _a("6310", "Events", "COST_MARKETING"),
    _a("6400", "Travel", "COST_TRAVEL"),
    _a("6410", "Meals and entertainment", "COST_TRAVEL"),
    _a("6500", "Training", "COST_OFFICE"),
    _a("6600", "Insurance", "COST_OFFICE"),
    _a("6700", "Office supplies", "COST_OFFICE"),
    _a("6710", "Telecoms", "COST_OFFICE"),
    _a("6800", "Bank charges", "COST_BANK_CHARGES"),
    _a("6810", "Foreign exchange gain or loss", "FX_GAIN_LOSS"),
    _a("6900", "Depreciation", "COST_DEPRECIATION"),
    _a("6910", "Amortisation", "COST_DEPRECIATION"),
    _a("6950", "Interest expense", "INTEREST_EXPENSE"),
    _a("7000", "Income tax expense", "INCOME_TAX_EXPENSE"),
)

UNMAPPED_ACCOUNT = ("6199", "Cloud tooling (new account, not yet mapped)")

GROUP_TYPE = {g.code: g.account_type for g in GROUP_ACCOUNTS}
LOCAL_BY_CODE = {a.code: a for a in LOCAL_CHART}


def local_chart_for(entity: str) -> list[LocalAccount]:
    """Local accounts that exist in the given entity's ledger."""
    keep = {"all", "parent" if entity == PARENT else "sub"}
    return [a for a in LOCAL_CHART if a.scope in keep]


def counterparty_of(entity: str, account: LocalAccount) -> str:
    """Intercompany partner of a local account, or an empty string."""
    if account.scope == "parent" and account.group != "IC_LOAN_RECEIVABLE":
        return account.name.rsplit(" ", 1)[1]
    if account.group == "IC_LOAN_RECEIVABLE":
        return "IN"
    if account.scope == "sub":
        return PARENT
    return ""


@dataclass(frozen=True)
class Profile:
    """Scale and tax parameters for one entity."""

    entity: str
    monthly_revenue_usd: int
    indirect_tax: Decimal
    income_tax: Decimal
    employer_tax: Decimal
    share_capital_lc: int  # whole currency units, a multiple of 10,000
    hist_share_rate: Decimal  # USD per unit at formation
    hist_re_rate: Decimal  # USD per unit, average of past earnings


PROFILES = {
    "US": Profile(
        "US",
        5_000_000,
        Decimal("0"),
        Decimal("0.25"),
        Decimal("0.075"),
        5_000_000,
        Decimal("1"),
        Decimal("1"),
    ),
    "UK": Profile(
        "UK",
        1_800_000,
        Decimal("0.20"),
        Decimal("0.25"),
        Decimal("0.130"),
        1_000_000,
        Decimal("1.305000"),
        Decimal("1.262000"),
    ),
    "DE": Profile(
        "DE",
        1_500_000,
        Decimal("0.19"),
        Decimal("0.30"),
        Decimal("0.200"),
        800_000,
        Decimal("1.118000"),
        Decimal("1.087000"),
    ),
    "IN": Profile(
        "IN",
        1_200_000,
        Decimal("0.18"),
        Decimal("0.25"),
        Decimal("0.120"),
        100_000_000,
        Decimal("0.013450"),
        Decimal("0.012480"),
    ),
    "CA": Profile(
        "CA",
        900_000,
        Decimal("0.05"),
        Decimal("0.26"),
        Decimal("0.075"),
        1_200_000,
        Decimal("0.762000"),
        Decimal("0.741000"),
    ),
}
