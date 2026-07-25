import sqlglot
from typer.testing import CliRunner

from groupclose.cli import app
from groupclose.runner import assertion_files, build, layer_files, run_assertions

runner = CliRunner()


def test_every_sql_file_parses_with_sqlglot_in_the_duckdb_dialect():
    files = layer_files() + assertion_files()
    assert len(files) >= 17
    for path in files:
        statements = sqlglot.parse(path.read_text(), read="duckdb")
        assert [s for s in statements if s is not None], path.name


def test_layers_run_in_numeric_order_and_cover_every_stage():
    prefixes = [p.name[:2] for p in layer_files()]
    assert prefixes == sorted(prefixes)
    assert {"10", "20", "30", "40", "50", "60", "70"} <= set(prefixes)
    assert [p.name for p in layer_files() if p.name.startswith("10")] != []


def test_assertions_cover_the_seven_required_checks():
    names = " ".join(p.name for p in assertion_files())
    for needle in (
        "tb_balances",
        "mapping",
        "translated_tb",
        "cta_analytic",
        "eliminations",
        "consolidated_bs",
        "ic_suspense",
    ):
        assert needle in names


def test_two_runs_produce_identical_outputs(base_dir, tmp_path):
    for name in ("one", "two"):
        result = runner.invoke(
            app, ["report", "--data", str(base_dir), "--out", str(tmp_path / name)]
        )
        assert result.exit_code == 0, result.output
    for fname in ("consolidated_bs.csv", "consolidated_is.csv", "close_memo.md"):
        assert (tmp_path / "one" / fname).read_bytes() == (tmp_path / "two" / fname).read_bytes()
    dumps = []
    for _ in range(2):
        c = build(base_dir)
        dumps.append(c.execute("SELECT * FROM consol_tb ORDER BY ALL").fetchall())
    assert dumps[0] == dumps[1]


def test_run_on_the_seeded_data_passes_all_assertions(base_dir):
    result = runner.invoke(app, ["run", "--data", str(base_dir)])
    assert result.exit_code == 0, result.output
    assert result.output.count("PASS") == 8


def test_generate_command_writes_the_input_files(tmp_path):
    result = runner.invoke(app, ["generate", "--seed", "3", "--out", str(tmp_path / "d")])
    assert result.exit_code == 0
    names = {p.name for p in (tmp_path / "d").iterdir()}
    assert {
        "entities.csv",
        "coa_local.csv",
        "mapping.csv",
        "tb_monthly.csv",
        "fx_rates.csv",
        "ic_lines.csv",
        "dividends.csv",
        "opening_equity.csv",
        "truth.json",
    } <= names


def test_cta_and_ic_commands_print_their_tables(base_dir):
    cta = runner.invoke(app, ["cta", "--data", str(base_dir), "--month", "2025-06"])
    assert cta.exit_code == 0
    for word in ("UK", "DE", "IN", "CA", "GROUP", "net_asset_effect", "closing"):
        assert word in cta.output
    ic = runner.invoke(app, ["ic", "--data", str(base_dir), "--month", "2025-10"])
    assert ic.exit_code == 0
    assert "timing" in ic.output and "FEE-2025-10-UK" in ic.output and "fx" in ic.output


def test_assertion_failure_prints_the_offending_rows(base_dir, tmp_path):
    import shutil

    bad = tmp_path / "bad"
    shutil.copytree(base_dir, bad)
    path = bad / "tb_monthly.csv"
    lines = path.read_text().splitlines()
    lines[1] = lines[1].rsplit(",", 1)[0] + ",1.00"  # unbalance the first entity-month
    path.write_text("\n".join(lines) + "\n")
    result = runner.invoke(app, ["run", "--data", str(bad)])
    assert result.exit_code == 1
    assert "tb_balances_lc" in result.output and "lc_difference" in result.output
    assert [r.name for r in run_assertions(build(bad))][-1] == "tb_balances_lc"
