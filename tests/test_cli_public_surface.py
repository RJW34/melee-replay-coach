import subprocess
import sys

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


def test_module_help_has_no_import_time_peppi_warning() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "mra", "--help"],
        text=True,
        capture_output=True,
        check=False,
    )

    combined_output = f"{result.stdout}\n{result.stderr}"
    assert result.returncode == 0
    assert "peppi-py not installed" not in combined_output
    assert "Melee Replay Coach" in combined_output
