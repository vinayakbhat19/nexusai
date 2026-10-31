"""Unit tests for the Click Command Line Interface."""

import json

from click.testing import CliRunner

from nexusai.cli import main


def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "NexusAI:" in result.output
    assert "info" in result.output
    assert "config" in result.output


def test_cli_version():
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert "0.1.0" in result.output


def test_cli_info():
    runner = CliRunner()
    result = runner.invoke(main, ["info"])
    assert result.exit_code == 0
    assert "NexusAI Platform" in result.output
    assert "Vector Store:" in result.output


def test_cli_config_json():
    runner = CliRunner()
    result = runner.invoke(main, ["config", "--json-out"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert "app_name" in data
    assert data["app_name"] == "NexusAI"
