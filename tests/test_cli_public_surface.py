from click.testing import CliRunner

from mra.cli import main


def test_cli_help_uses_public_product_name() -> None:
    result = CliRunner().invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "Melee Replay Coach" in result.output
    assert "Melee Replay Analyzer" not in result.output


def test_cli_version_uses_public_command_name() -> None:
    result = CliRunner().invoke(main, ["--version"])

    assert result.exit_code == 0
    assert result.output.startswith("mrc, version ")
