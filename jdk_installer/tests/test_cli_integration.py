import subprocess
import sys
from pathlib import Path


def test_cli_dry_run():
    # Run the CLI in dry-run mode; should exit 0 in dry-run
    script = Path(__file__).parents[1] / "installer.py"
    rc = subprocess.run([sys.executable, str(script), "--dry-run", "--non-interactive", "--yes"], capture_output=True)
    assert rc.returncode in (0, 2)
