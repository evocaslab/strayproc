"""The layers of ARCHITECTURE.md."""

import subprocess
import sys


def test_the_process_layer_never_imports_the_command_line() -> None:
    code = "import sys, strayproc.proc; sys.exit('strayproc.cli' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], timeout=30, check=False).returncode == 0
