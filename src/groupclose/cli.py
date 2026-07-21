"""Command line interface: generate, run, cta, ic, report."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from . import reports
from .generate import generate as generate_data
from .runner import build, format_table, run_assertions

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Multi-currency group consolidation in DuckDB SQL.",
)

DataOption = Annotated[Path, typer.Option("--data", help="Directory with the input CSV files.")]
MonthOption = Annotated[str, typer.Option("--month", help="Month as YYYY-MM.")]


@app.command()
def generate(
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data"),
    seed: Annotated[int, typer.Option(help="Random seed.")] = 7,
    scenario: Annotated[str, typer.Option(help="base or unmapped.")] = "base",
) -> None:
    """Write the synthetic input files and truth.json."""
    generate_data(out, seed=seed, scenario=scenario)
    typer.echo(f"wrote inputs for seed {seed}, scenario {scenario}, to {out}")


@app.command()
def run(
    data: DataOption = Path("data"),
    allow_unmapped: Annotated[
        bool, typer.Option("--allow-unmapped", help="Post unmapped accounts to SUSPENSE.")
    ] = False,
    db: Annotated[Path | None, typer.Option(help="Keep the DuckDB database in this file.")] = None,
) -> None:
    """Run the SQL layers, then the assertions. Exit code 1 on the first failing assertion."""
    con = build(data, allow_unmapped, str(db) if db else ":memory:")
    results = run_assertions(con, allow_unmapped)
    typer.echo(reports.assertion_table(results))
    for r in results:
        if r.report_only and r.rows:
            typer.echo(f"\nUnmapped accounts posted to SUSPENSE ({r.name}):")
            typer.echo(format_table(r.columns, r.rows))
    failed = [r for r in results if not r.passed]
    if failed:
        r = failed[0]
        typer.echo(f"\nassertion {r.name} failed:")
        typer.echo(format_table(r.columns, r.rows))
        raise typer.Exit(1)
    typer.echo("\nall assertions passed")


@app.command()
def cta(data: DataOption = Path("data"), month: MonthOption = "2025-06") -> None:
    """Print the CTA roll-forward per entity for a month."""
    con = build(data)
    typer.echo(f"CTA roll-forward, {month} (USD, credit-positive)")
    typer.echo(format_table(*reports.cta_table(con, month)))


@app.command()
def ic(data: DataOption = Path("data"), month: MonthOption = "2025-10") -> None:
    """Print the intercompany reconciliation with classification for a month."""
    con = build(data)
    typer.echo(f"Intercompany reconciliation, {month} (seller minus buyer, USD)")
    typer.echo(format_table(*reports.ic_table(con, month)))
    typer.echo("")
    typer.echo(format_table(*reports.ic_summary(con, month)))


@app.command()
def report(
    data: DataOption = Path("data"),
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("out"),
    month: Annotated[
        str | None, typer.Option(help="Memo month; default is the last month.")
    ] = None,
    allow_unmapped: Annotated[bool, typer.Option("--allow-unmapped")] = False,
) -> None:
    """Write consolidated BS and IS CSVs and a Markdown close memo (assertions must pass)."""
    con = build(data, allow_unmapped)
    results = run_assertions(con, allow_unmapped)
    if not all(r.passed for r in results):
        typer.echo(reports.assertion_table(results))
        typer.echo("assertions failed; no reports written")
        raise typer.Exit(1)
    paths = reports.write_reports(con, out, month or reports.latest_month(con), results)
    for p in paths:
        typer.echo(f"wrote {p}")
