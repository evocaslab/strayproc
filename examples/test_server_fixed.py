"""The same test with the leak repaired: the fixture stops the server, also when the test fails."""

import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import TYPE_CHECKING, cast

import pytest

if TYPE_CHECKING:
    from http.client import HTTPResponse

PORT = 8795


@pytest.fixture
def server() -> Iterator[str]:
    """Run the server for one test."""
    command = [sys.executable, "-m", "http.server", str(PORT)]
    with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        try:
            yield f"http://localhost:{PORT}"
        finally:
            process.terminate()


def test_home_page(server: str) -> None:
    """The page answers, and nothing is left afterwards."""
    for _ in range(100):
        try:
            # urlopen is typed as Any
            with cast("HTTPResponse", urllib.request.urlopen(server)) as page:
                assert page.status == 200
                return
        except urllib.error.URLError:
            time.sleep(0.05)
    message = "the server never answered"
    raise AssertionError(message)
