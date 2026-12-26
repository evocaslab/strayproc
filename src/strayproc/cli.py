"""Stub: runs the command and checks nothing, so that every test can be seen failing first."""

import subprocess
import sys


def entry() -> None:
    """Run what follows `--`."""
    sys.exit(subprocess.run(sys.argv[sys.argv.index("--") + 1 :], check=False).returncode)  # noqa: S603
