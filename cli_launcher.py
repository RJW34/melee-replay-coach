"""CLI launcher for Melee Replay Coach executable.

This provides command-line access to the analyzer without the GUI.
"""

import sys
from pathlib import Path


def get_mra_path() -> Path:
    """Get the path to the mra package."""
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        return Path(sys._MEIPASS) / "mra"
    else:
        # Running as script
        return Path(__file__).parent / "mra"


def main():
    """Main entry point - delegates to mra.cli."""
    # Ensure mra package is importable
    mra_parent = get_mra_path().parent
    if str(mra_parent) not in sys.path:
        sys.path.insert(0, str(mra_parent))

    try:
        from mra.cli import main as cli_main
        cli_main()
    except ImportError as e:
        print(f"Error: Could not import mra.cli: {e}")
        print("Make sure the mra package is properly installed.")
        sys.exit(1)


if __name__ == "__main__":
    main()
