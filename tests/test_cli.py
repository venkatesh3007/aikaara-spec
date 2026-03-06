"""Tests for the CLI."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from click.testing import CliRunner
from src.cli import main


def test_cli_check():
    runner = CliRunner()
    demo = os.path.join(os.path.dirname(__file__), "..", "demo", "payment.aspec")
    result = runner.invoke(main, ["check", demo])
    assert result.exit_code == 0
    assert "Valid" in result.output


def test_cli_parse():
    runner = CliRunner()
    demo = os.path.join(os.path.dirname(__file__), "..", "demo", "payment.aspec")
    result = runner.invoke(main, ["parse", demo])
    assert result.exit_code == 0
    assert "process_payment" in result.output


def test_cli_examples():
    runner = CliRunner()
    result = runner.invoke(main, ["examples"])
    assert result.exit_code == 0
    assert "contract" in result.output
