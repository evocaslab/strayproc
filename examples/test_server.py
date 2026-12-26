"""A test that passes and forgets to stop the server it started. Used by the README and by the tests."""

import subprocess
import sys
import time
import urllib.error
import urllib.request

PORT = 8765


def test_home_page() -> None:
    """The page answers. Nothing here stops the server."""
    subprocess.Popen(
        [sys.executable, "-m", "http.server", str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    for _ in range(100):
        try:
            with urllib.request.urlopen(f"http://localhost:{PORT}") as page:
                assert page.status == 200
                return
        except urllib.error.URLError:
            time.sleep(0.05)
    message = "the server never answered"
    raise AssertionError(message)
