"""Launcher script for Melee Replay Coach executable.

This script handles both CLI commands and starting the Streamlit GUI.
- No args or 'gui': Start GUI
- 'analyze', 'compare', etc.: Run CLI commands
"""

import os
import sys
import socket
import subprocess
import threading
import time
import webbrowser
from pathlib import Path


# CLI commands that should be handled by the CLI module
CLI_COMMANDS = {'analyze', 'compare', 'batch', 'export', 'version', '--version', '-v', '--help', '-h'}


def find_free_port(start_port: int = 8501) -> int:
    """Find a free port starting from start_port."""
    for port in range(start_port, start_port + 100):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start_port


def get_app_path() -> Path:
    """Get the path to the Streamlit app."""
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        base_path = Path(sys._MEIPASS)
    else:
        # Running as script
        base_path = Path(__file__).parent

    return base_path / "mra" / "gui" / "app.py"


def open_browser(port: int, delay: float = 2.0):
    """Open browser after a delay."""
    time.sleep(delay)
    webbrowser.open(f"http://localhost:{port}")


def run_cli():
    """Run the CLI interface."""
    from mra.cli import main as cli_main
    cli_main()


def run_gui():
    """Run the GUI (Streamlit) interface."""
    print("=" * 50)
    print("  Melee Replay Coach")
    print("=" * 50)
    print()

    # Find a free port
    port = find_free_port()
    print(f"Starting server on port {port}...")

    # Get app path
    app_path = get_app_path()

    if not app_path.exists():
        print(f"Error: Could not find app.py at {app_path}")
        input("Press Enter to exit...")
        sys.exit(1)

    # Open browser in background thread
    browser_thread = threading.Thread(target=open_browser, args=(port,))
    browser_thread.daemon = True
    browser_thread.start()

    print(f"Opening browser at http://localhost:{port}")
    print()
    print("Close this window to stop the server.")
    print()

    # Set up environment for Streamlit
    env = os.environ.copy()
    env["STREAMLIT_SERVER_HEADLESS"] = "true"
    env["STREAMLIT_SERVER_PORT"] = str(port)
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    env["STREAMLIT_THEME_BASE"] = "dark"

    # Run Streamlit
    try:
        if getattr(sys, 'frozen', False):
            # When frozen, use streamlit module directly
            import streamlit.web.cli as stcli
            sys.argv = ["streamlit", "run", str(app_path),
                       "--server.headless=true",
                       f"--server.port={port}",
                       "--browser.gatherUsageStats=false"]
            stcli.main()
        else:
            # When running as script, use subprocess
            subprocess.run([
                sys.executable, "-m", "streamlit", "run",
                str(app_path),
                "--server.headless=true",
                f"--server.port={port}",
                "--browser.gatherUsageStats=false",
            ], env=env)
    except KeyboardInterrupt:
        print("\nShutting down...")
    except Exception as e:
        print(f"Error: {e}")
        input("Press Enter to exit...")
        sys.exit(1)


def main():
    """Main entry point - routes to CLI or GUI based on arguments."""
    # Check if CLI command was passed
    if len(sys.argv) > 1:
        first_arg = sys.argv[1].lower()
        if first_arg in CLI_COMMANDS or first_arg.endswith('.slp'):
            # Run CLI mode
            run_cli()
            return
        elif first_arg == 'gui':
            # Explicitly requested GUI, remove 'gui' from args
            sys.argv = [sys.argv[0]] + sys.argv[2:]
            run_gui()
            return

    # Default: run GUI if no CLI arguments
    run_gui()


if __name__ == "__main__":
    main()
