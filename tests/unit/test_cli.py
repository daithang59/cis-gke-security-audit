import re

from typer.testing import CliRunner

from cis_gke_audit.cli import app

runner = CliRunner()


def _strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from text."""
    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", text)


def test_cli_list_rules():
    result = runner.invoke(app, ["list-rules"], env={"NO_COLOR": "1"})
    assert result.exit_code == 0
    output = _strip_ansi(result.stdout)
    assert "Registered CIS Benchmark Rules" in output
    assert len(re.findall(r"\bIMPLEMENTED\b", output)) == 6
    assert len(re.findall(r"\bNOT_IMPLEMENTED\b", output)) == 6


def test_cli_audit_help():
    result = runner.invoke(app, ["audit", "--help"], env={"NO_COLOR": "1"})
    assert result.exit_code == 0
    clean_stdout = _strip_ansi(result.stdout)
    assert "--project" in clean_stdout
    assert "--cluster" in clean_stdout
    assert "--location" in clean_stdout
