"""Seeded FX rate paths: month-end closing rates, monthly averages and spot rates.

Rates are USD per unit of foreign currency, quantised to six decimals so that every
later multiplication is exact in DECIMAL arithmetic.
"""

from __future__ import annotations

import calendar
import math
import random
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

Q6 = Decimal("0.000001")

OPENING_MONTH = "2023-12"
MONTHS = [f"{y}-{m:02d}" for y in (2024, 2025) for m in range(1, 13)]

START = {
    "GBP": Decimal("1.273000"),
    "EUR": Decimal("1.104000"),
    "INR": Decimal("0.012000"),
    "CAD": Decimal("0.755000"),
}
DRIFT = {"GBP": 0.0, "EUR": 0.0, "INR": -0.003, "CAD": 0.0}
VOL = {"GBP": 0.022, "EUR": 0.023, "INR": 0.006, "CAD": 0.019}
HISTORICAL = {
    "USD": Decimal("1"),
    "GBP": Decimal("1.305000"),
    "EUR": Decimal("1.118000"),
    "INR": Decimal("0.013450"),
    "CAD": Decimal("0.762000"),
}


def q6(x: Decimal | float) -> Decimal:
    return Decimal(x).quantize(Q6, rounding=ROUND_HALF_UP)


def prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


class RateTable:
    """Closing and average rates for every currency and month, plus spot rates."""

    def __init__(self, seed: int) -> None:
        self.closing: dict[str, dict[str, Decimal]] = {"USD": {}}
        self.average: dict[str, dict[str, Decimal]] = {"USD": {}}
        for m in [OPENING_MONTH, *MONTHS]:
            self.closing["USD"][m] = Decimal("1.000000")
            self.average["USD"][m] = Decimal("1.000000")
        for ccy, start in START.items():
            rng = random.Random(f"{seed}:fx:{ccy}")
            close = {OPENING_MONTH: start}
            avg = {OPENING_MONTH: start}
            level = float(start)
            for m in MONTHS:
                level *= math.exp(DRIFT[ccy] + VOL[ccy] * rng.gauss(0.0, 1.0))
                close[m] = q6(level)
                u = rng.uniform(0.3, 0.7)
                p = close[prev_month(m)]
                avg[m] = q6(p + Decimal(str(round(u, 4))) * (close[m] - p))
            self.closing[ccy] = close
            self.average[ccy] = avg

    def spot(self, ccy: str, day: date) -> Decimal:
        """Spot rate on a date: linear path between the surrounding month-ends."""
        if ccy == "USD":
            return Decimal("1.000000")
        month = f"{day.year}-{day.month:02d}"
        prev = self.closing[ccy][prev_month(month)]
        cur = self.closing[ccy][month]
        dim = calendar.monthrange(day.year, day.month)[1]
        return q6(prev + (cur - prev) * Decimal(day.day) / Decimal(dim))

    def rows(self) -> list[dict[str, str]]:
        out = []
        for m in [OPENING_MONTH, *MONTHS]:
            for ccy in ("USD", "GBP", "EUR", "INR", "CAD"):
                out.append(
                    {
                        "month": m,
                        "currency": ccy,
                        "closing": str(self.closing[ccy][m]),
                        "average": str(self.average[ccy][m]),
                        "historical": str(HISTORICAL[ccy]),
                    }
                )
        return out
