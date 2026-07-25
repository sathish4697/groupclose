from conftest import rows
from typer.testing import CliRunner

from groupclose.cli import app
from groupclose.runner import build, run_assertions

runner = CliRunner()


def test_run_fails_naming_account_6199_and_entity_in(unmapped_dir):
    result = runner.invoke(app, ["run", "--data", str(unmapped_dir)])
    assert result.exit_code == 1
    assert "mapping_complete" in result.output
    failing = [line for line in result.output.splitlines() if "6199" in line]
    assert failing and any("IN" in line.split() for line in failing)


def test_assertions_before_the_mapping_check_still_pass(unmapped_dir):
    results = run_assertions(build(unmapped_dir))
    assert [(r.name, r.passed) for r in results] == [
        ("tb_balances_lc", True),
        ("mapping_complete", False),
    ]
    assert results[1].rows[0][:2] == ("IN", "6199")


def test_allow_unmapped_completes_and_lists_6199(unmapped_dir):
    result = runner.invoke(app, ["run", "--data", str(unmapped_dir), "--allow-unmapped"])
    assert result.exit_code == 0, result.output
    assert "6199" in result.output and "all assertions passed" in result.output


def test_unmapped_amount_lands_in_suspense_and_consolidation_still_balances(unmapped_dir):
    con = build(unmapped_dir, allow_unmapped=True)
    got = rows(con, "SELECT month, usd_amount FROM consol_tb WHERE group_account = 'SUSPENSE'")
    assert [m for m, _ in got] == ["2025-06"]
    assert got[0][1] > 0  # INR 450,000 of spend at roughly 0.0145 USD
    assert not [r for r in run_assertions(con, True, stop_on_failure=False) if not r.passed]


def test_report_refuses_unmapped_unless_allowed(unmapped_dir, tmp_path):
    refused = runner.invoke(
        app, ["report", "--data", str(unmapped_dir), "--out", str(tmp_path / "a")]
    )
    assert refused.exit_code == 1 and not (tmp_path / "a").exists()
    allowed = runner.invoke(
        app,
        ["report", "--data", str(unmapped_dir), "--out", str(tmp_path / "b"), "--allow-unmapped"],
    )
    assert allowed.exit_code == 0
    assert "Unmapped accounts posted to SUSPENSE" in (tmp_path / "b" / "close_memo.md").read_text()
