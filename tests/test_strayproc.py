"""Every test runs the real command line on real processes; each stray sleeps under a number of its own."""

import json
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import TypedDict, cast

import pytest

ROOT = Path(__file__).parents[1]
SECONDS = iter(range(40_000 + os.getpid() % 10_000 * 100, 10_000_000))


class Row(TypedDict):
    """One stray of the JSON report, as far as the tests read it."""

    command: list[str]
    allowed: bool
    stopped: bool
    holds_output: bool
    ports: list[int]
    labels: dict[str, str]


class Report(TypedDict):
    """The JSON report, as far as the tests read it."""

    schema_version: int
    verdict: str
    command_exit_code: int
    strays: list[Row]


def pids(marker: str) -> list[int]:
    """Return the live processes whose command line is `sleep <marker>`."""
    found: list[int] = []
    for folder in Path("/proc").glob("[0-9]*"):
        try:
            if (folder / "cmdline").read_bytes() == b"sleep\0" + marker.encode() + b"\0":
                found.append(int(folder.name))
        except OSError:
            continue
    return found


@pytest.fixture
def marker() -> Iterator[str]:
    """Give a sleep length no other process uses; whatever still sleeps that long is killed afterwards."""
    value = str(next(SECONDS))
    yield value
    for pid in pids(value):
        os.kill(pid, signal.SIGKILL)


def strayproc(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    clean = {k: v for k, v in os.environ.items() if k != "PYTEST_CURRENT_TEST"}
    return subprocess.run(
        [sys.executable, "-m", "strayproc", *args],
        capture_output=True,
        text=True,
        timeout=30,
        env=clean | (env or {}),
        cwd=ROOT,
        check=False,
    )


def leak(marker: str) -> list[str]:
    """Return a command that succeeds and leaves one silent process."""
    return ["sh", "-c", f"sleep {marker} >/dev/null 2>&1 & exit 0"]


def test_a_clean_command_passes_and_says_so() -> None:
    done = strayproc("--", "echo", "hello")
    assert (done.returncode, done.stdout) == (0, "hello\n")
    assert done.stderr == "strayproc: nothing left behind\n"


def test_a_left_process_fails_a_command_that_passed(marker: str) -> None:
    done = strayproc("--grace", "0.1", "--", *leak(marker))
    assert done.returncode == 1
    assert "strayproc: 1 process left behind" in done.stderr
    assert f"sleep {marker}" in done.stderr


def test_a_daemon_that_left_the_session_is_found(marker: str) -> None:
    inner = f"setsid sh -c 'setsid sleep {marker} >/dev/null 2>&1 &' &"
    done = strayproc("--grace", "0.5", "--", "sh", "-c", inner)
    assert done.returncode == 1
    assert f"sleep {marker}" in done.stderr


def test_a_process_that_ends_within_the_grace_is_no_stray() -> None:
    done = strayproc("--grace", "5", "--", "sh", "-c", "sleep 0.3 >/dev/null 2>&1 & exit 0")
    assert done.returncode == 0
    assert "nothing left behind" in done.stderr


def test_without_kill_the_process_lives_and_with_kill_it_is_gone(marker: str) -> None:
    assert strayproc("--grace", "0.1", "--", *leak(marker)).returncode == 1
    assert len(pids(marker)) == 1
    os.kill(pids(marker)[0], signal.SIGKILL)
    done = strayproc("--grace", "0.1", "--kill", "--", *leak(marker))
    assert done.returncode == 1
    assert "stopped" in done.stderr
    assert pids(marker) == []


def test_kill_stops_a_process_that_ignores_sigterm(marker: str) -> None:
    inner = f"(trap '' TERM; exec sleep {marker}) >/dev/null 2>&1 & exit 0"
    done = strayproc("--grace", "0.2", "--kill", "--", "sh", "-c", inner)
    assert done.returncode == 1
    assert "stopped" in done.stderr
    assert pids(marker) == []


def test_the_commands_own_failure_wins(marker: str) -> None:
    done = strayproc("--grace", "0.1", "--", "sh", "-c", f"sleep {marker} >/dev/null 2>&1 & exit 7")
    assert done.returncode == 7
    assert "1 process left behind" in done.stderr


def test_warn_reports_and_passes(marker: str) -> None:
    done = strayproc("--grace", "0.1", "--warn", "--", *leak(marker))
    assert done.returncode == 0
    assert "1 process left behind" in done.stderr


def test_allow_covers_a_process_and_its_children(marker: str) -> None:
    inner = f"sh -c 'sleep {marker}; : expected-daemon' >/dev/null 2>&1 & exit 0"
    allowed = strayproc("--grace", "1", "--allow", "expected-daemon", "--kill", "--", "sh", "-c", inner)
    assert allowed.returncode == 0
    assert "nothing left behind (2 allowed)" in allowed.stderr
    assert len(pids(marker)) == 1


def test_a_death_by_signal_becomes_128_plus_its_number() -> None:
    done = strayproc("--", "sh", "-c", "kill -9 $$")
    assert done.returncode == 137
    assert "nothing left behind" in done.stderr


def test_own_errors_use_the_codes_of_env_and_timeout(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    _ = plain.write_text("")
    assert strayproc("--", "no-such-command-here").returncode == 127
    assert strayproc("--", str(plain)).returncode == 126
    assert strayproc("--grace", "soon", "--", "true").returncode == 125
    assert strayproc("--allow", "(", "--", "true").returncode == 125
    assert strayproc().returncode == 125


def test_sigterm_reaches_the_command() -> None:
    script = "trap 'echo told; exit 5' TERM; echo ready; while :; do sleep 0.05; done"
    with subprocess.Popen(
        [sys.executable, "-m", "strayproc", "--", "sh", "-c", script],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as running:
        assert running.stdout is not None
        assert running.stdout.readline() == "ready\n"
        running.send_signal(signal.SIGTERM)
        assert running.wait(10) == 5
        assert running.stdout.read() == "told\n"


def test_the_verdict_has_a_line_of_its_own_after_an_interrupted_command() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "strayproc", "--", "sh", "-c", "printf half; kill -TERM $$"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 143
    assert "\nstrayproc: nothing left behind\n" in done.stdout


def test_a_process_with_an_environment_of_its_own_is_found_without_a_name(marker: str) -> None:
    done = strayproc(
        "--grace",
        "0.1",
        "--",
        "sh",
        "-c",
        f"PYTEST_CURRENT_TEST=t env -i sleep {marker} >/dev/null 2>&1 & exit 0",
    )
    assert f"sleep {marker}" in done.stderr
    assert "started by" not in done.stderr


def test_a_signal_during_the_grace_ends_strayproc_at_once(marker: str) -> None:
    command = [
        sys.executable,
        "-m",
        "strayproc",
        "--grace",
        "25",
        "--",
        "sh",
        "-c",
        f"sleep {marker} & echo out",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as running:
        assert running.stdout is not None
        assert running.stdout.readline() == "out\n"
        time.sleep(1)
        running.send_signal(signal.SIGTERM)
        try:
            assert running.wait(5) == -signal.SIGTERM
        finally:
            running.kill()
            os.kill(pids(marker)[0], signal.SIGKILL)


def test_json_holds_the_facts(marker: str, tmp_path: Path) -> None:
    report = tmp_path / "report.json"
    options = ["--grace", "0.1", "--json", str(report), "--label", "STEP"]
    _ = strayproc(*options, "--", *leak(marker), env={"STEP": "x"})
    data = cast("Report", json.loads(report.read_text()))
    assert (data["schema_version"], data["verdict"], data["command_exit_code"]) == (1, "strays", 0)
    [stray] = data["strays"]
    assert stray["command"] == ["sleep", marker]
    assert not stray["allowed"]
    assert not stray["stopped"]
    assert not stray["holds_output"]
    assert stray["ports"] == []
    assert stray["labels"] == {}, "a value strayproc itself was started with says nothing about the stray"


def test_a_label_set_by_the_command_is_shown(marker: str) -> None:
    inner = f"STEP=deploy sleep {marker} >/dev/null 2>&1 & exit 0"
    done = strayproc("--grace", "0.1", "--label", "STEP", "--", "sh", "-c", inner)
    assert "STEP=deploy" in done.stderr


def test_a_stray_that_keeps_the_output_open_is_marked(marker: str) -> None:
    done = strayproc("--grace", "0.1", "--kill", "--", "sh", "-c", f"sleep {marker} & exit 0")
    assert "keeps your output open" in done.stderr


def test_the_example_names_the_test_and_the_port() -> None:
    pytest_run = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "examples/test_server.py"]
    done = strayproc("--kill", "--", *pytest_run)
    assert "1 passed" in done.stdout
    assert done.returncode == 1
    assert "started by examples/test_server.py::test_home_page" in done.stderr
    assert "listens on 8765" in done.stderr
    assert "-m http.server 8765\n" in done.stderr, (
        "the arguments are shown whole, whatever the program's folder"
    )


def test_the_repaired_example_is_clean() -> None:
    done = strayproc("--", sys.executable, "-m", "pytest", "-q", "examples/test_server_fixed.py")
    assert (done.returncode, done.stderr) == (0, "strayproc: nothing left behind\n")


def test_the_readme_shows_the_real_output() -> None:
    shown = (ROOT / "README.md").read_text().split("```console\n")[1].split("$ echo")[0].splitlines()
    command = shown[0].removeprefix("$ strayproc ").split()
    path = f"{Path(sys.executable).parent}:{os.environ['PATH']}"
    done = strayproc(*command, env={"PATH": path})
    # The pid and the times differ on every run, and python may be called python3.
    varying = re.compile(r"\d+(?=  python)|python\S*(?= -m)|[\d.]+(?=s$| s old)", re.MULTILINE)
    assert varying.sub("_", done.stdout + done.stderr) == varying.sub("_", "\n".join(shown[1:]) + "\n")


def test_a_process_that_proc_hides_is_never_called_clean(marker: str, tmp_path: Path) -> None:
    code = (
        "import sys; from pathlib import Path; from strayproc import cli, proc;"
        f"proc.PROC = Path({str(tmp_path)!r});"
        f"sys.argv[1:] = {['--grace', '0.1', '--', *leak(marker)]!r}; cli.entry()"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )
    assert done.returncode == 1
    assert "cannot see" in done.stderr


def test_an_allowed_process_does_not_cover_a_hidden_one(marker: str, tmp_path: Path) -> None:
    # A /proc of our own that shows the allowed process only: the command links it in.
    inner = (
        f"sh -c 'sleep {marker}; : expected-daemon' >/dev/null 2>&1 & ln -s /proc/$! {tmp_path}/$!; "
        f"sleep {marker} >/dev/null 2>&1 & exit 0"
    )
    args = ["--grace", "0.5", "--allow", "expected-daemon", "--", "sh", "-c", inner]
    code = (
        "import sys; from pathlib import Path; from strayproc import cli, proc;"
        f"proc.PROC = Path({str(tmp_path)!r}); sys.argv[1:] = {args!r}; cli.entry()"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )
    assert "cannot see" in done.stderr
    assert done.returncode == 1


def test_a_clean_run_does_not_wait_for_the_grace() -> None:
    start = time.monotonic()
    done = strayproc("--grace", "20", "--", "true")
    assert "nothing left behind" in done.stderr
    assert time.monotonic() - start < 10
