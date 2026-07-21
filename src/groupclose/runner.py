"""Run the SQL layers, then the assertion queries, on an in-process DuckDB."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import duckdb

MAPPING_ASSERTION = "mapping_complete"


def sql_dir() -> Path:
    """Directory holding the numbered layers: packaged copy first, then the repository one."""
    packaged = Path(__file__).parent / "sql"
    if packaged.is_dir():
        return packaged
    return Path(__file__).resolve().parents[2] / "sql"


def layer_files() -> list[Path]:
    return sorted(sql_dir().glob("[0-9][0-9]_*.sql"))


def assertion_files() -> list[Path]:
    return sorted((sql_dir() / "assertions").glob("[0-9][0-9]_*.sql"))


def render(sql: str, data_dir: Path) -> str:
    """Substitute the data directory into a layer's file paths."""
    return sql.replace("{{data_dir}}", str(data_dir).replace("'", "''"))


@dataclass
class AssertionResult:
    name: str
    passed: bool
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    report_only: bool = False


def build(
    data_dir: Path | str, allow_unmapped: bool = False, database: str = ":memory:"
) -> duckdb.DuckDBPyConnection:
    """Load the inputs and run every layer in numeric order."""
    data_dir = Path(data_dir).resolve()
    con = duckdb.connect(database)
    con.execute("SET threads = 1")
    con.execute(
        "CREATE OR REPLACE TABLE run_settings AS SELECT CAST(? AS BOOLEAN) AS allow_unmapped",
        [allow_unmapped],
    )
    for path in layer_files():
        con.execute(render(path.read_text(), data_dir))
    return con


def assertion_name(path: Path) -> str:
    return path.stem.split("_", 1)[1]


def run_assertions(
    con: duckdb.DuckDBPyConnection, allow_unmapped: bool = False, stop_on_failure: bool = True
) -> list[AssertionResult]:
    """Run each assertion query. Zero rows means pass; the first failure stops the run."""
    results: list[AssertionResult] = []
    for path in assertion_files():
        name = assertion_name(path)
        cursor = con.execute(path.read_text())
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
        report_only = allow_unmapped and name == MAPPING_ASSERTION
        results.append(AssertionResult(name, not rows or report_only, columns, rows, report_only))
        if rows and not report_only and stop_on_failure:
            break
    return results


def format_value(value: object) -> str:
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return "" if value is None else str(value)


def format_table(columns: list[str], rows: list[tuple]) -> str:
    """Plain aligned text table; numbers right-aligned."""
    body = [[format_value(v) for v in row] for row in rows]
    widths = [max([len(c)] + [len(r[i]) for r in body]) for i, c in enumerate(columns)]
    numeric = [
        bool(rows) and all(isinstance(r[i], (int, float, Decimal)) or r[i] is None for r in rows)
        for i in range(len(columns))
    ]

    def line(cells: list[str]) -> str:
        parts = [
            cell.rjust(widths[i]) if numeric[i] else cell.ljust(widths[i])
            for i, cell in enumerate(cells)
        ]
        return "  ".join(parts).rstrip()

    return "\n".join([line(columns), line(["-" * w for w in widths]), *[line(r) for r in body]])


def fetch(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None):
    cursor = con.execute(sql, params or [])
    return [d[0] for d in cursor.description], cursor.fetchall()
