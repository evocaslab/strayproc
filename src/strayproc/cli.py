"""The command line: run the command, look for what it left, report, and choose the exit code."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import signal
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final, NoReturn, cast, override

from strayproc import __version__, proc

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from types import FrameType

SCHEMA_VERSION: Final = 1
STRAYS, OWN_ERROR, NOT_RUNNABLE, NOT_FOUND = 1, 125, 126, 127
TEST_LABELS: Final = ("PYTEST_CURRENT_TEST", "NEXTEST_TEST_NAME")
POLL_SECONDS: Final = 0.05
STOP_SECONDS: Final = 5.0
SHOWN_COMMAND: Final = 100
SIGNAL_BASE: Final = 128
FORWARDED: Final = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)

EXIT_CODES: Final = """\
exit codes:
  the command's own code when it is not 0 (128 + N when signal N ended it), else:
  0    nothing was left behind (or --warn)
  1    something was left behind
  125  strayproc itself failed, or was called wrongly
  126  the command cannot be run
  127  the command was not found
"""

AGENT_HELP: Final = f"""\
strayproc: run a command, then name every process it left behind. Linux only.

  strayproc [options] -- COMMAND [ARG ...]

  --kill            stop the strays (SIGTERM, then SIGKILL after {STOP_SECONDS:g} s); the run still fails
  --warn            report, but exit with the command's own code
  --grace SECONDS   how long a process may take to end by itself (default 1)
  --allow REGEX     a process whose command line matches, and all below it, is expected; repeatable
  --label NAME      also show this environment variable of each stray; repeatable
  --json FILE       write the report to FILE

{EXIT_CODES}
The report goes to stderr. Its first line starts with "strayproc:" and is the verdict; without such a line the
check did not run. An exit code of 1 with "nothing left behind" is the command's own.

JSON: {{"schema_version": {SCHEMA_VERSION}, "verdict": "clean" | "strays" | "unreadable", "command": [str],
"command_exit_code": int, "strays": [{{"pid": int, "parent": int, "command": [str], "age_seconds": float,
"labels": {{str: str}}, "ports": [int], "holds_output": bool, "allowed": bool, "stopped": bool}}]}}
"unreadable": the kernel says that a process is left, but /proc does not show it. It counts as a stray.
Command lines are printed as they are: a secret passed as an argument appears in the report.
"""


class Options(argparse.Namespace):
    """Our options with their types. argparse keeps what is set here, so these are the defaults."""

    def __init__(self) -> None:
        """Set every option to its default."""
        super().__init__()
        self.kill: bool = False
        self.warn: bool = False
        self.grace: float = 1.0
        self.allow: list[re.Pattern[str]] = []
        self.label: list[str] = []
        self.json: Path | None = None
        self.command: list[str] = []


class Parser(argparse.ArgumentParser):
    """argparse exits with 2, which would look like the command's own code."""

    @override
    def error(self, message: str) -> NoReturn:
        """Print the usage and leave with our own code."""
        self.print_usage(sys.stderr)
        self.exit(OWN_ERROR, f"strayproc: error: {message}\n")


def seconds(text: str) -> float:
    """Return a number of seconds that is finite and not negative."""
    value = float(text)
    if not 0 <= value < float("inf"):
        raise ValueError
    return value


def pattern(text: str) -> re.Pattern[str]:
    """Compile a regular expression, with an error that argparse can show."""
    try:
        return re.compile(text)
    except re.error as error:
        message = f"not a regular expression: {error}"
        raise argparse.ArgumentTypeError(message) from error


def parse(args: Sequence[str]) -> Options:
    """Read our options; everything after them is the command."""
    parser = Parser(
        prog="strayproc",
        usage="strayproc [options] -- COMMAND [ARG ...]",
        description="Run a command, then name every process it left behind.",
        epilog=EXIT_CODES + "\n`strayproc agent-help` prints one page for scripts and AI agents.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    _ = parser.add_argument("--kill", action="store_true", help="stop the strays; the run still fails")
    _ = parser.add_argument(
        "--warn", action="store_true", help="report, but exit with the command's own code"
    )
    _ = parser.add_argument(
        "--grace", type=seconds, metavar="SECONDS", help="time to end by itself (default 1)"
    )
    _ = parser.add_argument(
        "--allow",
        type=pattern,
        action="append",
        metavar="REGEX",
        help="expect a process whose command line matches, and all below it; repeatable",
    )
    _ = parser.add_argument(
        "--label", action="append", metavar="NAME", help="also show this environment variable"
    )
    _ = parser.add_argument("--json", type=Path, metavar="FILE", help="write the report to FILE")
    _ = parser.add_argument(
        "--version", action="version", version=f"strayproc {__version__} (evocaslab-strayproc)"
    )
    _ = parser.add_argument("command", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    options = parser.parse_args(args, Options())
    if options.command[:1] == ["--"]:
        del options.command[0]
    if not options.command:
        parser.error("no command given")
    return options


def run(command: Sequence[str]) -> int:
    """Run the command to its end, passing our signals on, and return its exit code."""
    child: list[int] = []
    early: list[int] = []

    def forward(number: int, _frame: FrameType | None) -> None:
        if not child:
            early.append(number)
        elif number != signal.SIGINT or not in_foreground():
            os.kill(child[0], number)

    for number in FORWARDED:
        _ = signal.signal(number, forward)
    # Python ignores these two, and an ignored signal stays ignored in the command.
    child.append(
        os.posix_spawnp(command[0], list(command), os.environ, setsigdef=[signal.SIGPIPE, signal.SIGXFSZ])
    )
    for number in early:
        os.kill(child[0], number)
    while True:
        # Any child: an orphan that ends during the run was handed to us and is collected here.
        pid, status = os.waitpid(-1, 0)
        if pid == child[0]:
            # From here on a signal is meant for us: end at once, also in a long grace.
            for number in FORWARDED:
                _ = signal.signal(number, signal.SIG_DFL)
            code = os.waitstatus_to_exitcode(status)
            return code if code >= 0 else SIGNAL_BASE - code


def in_foreground() -> bool:
    """Return whether a Ctrl-C of the terminal already reached the command, which shares our process group."""
    try:
        with Path("/dev/tty").open() as terminal:
            return os.tcgetpgrp(terminal.fileno()) == os.getpgrp()
    except OSError:
        return False


def look(options: Options) -> list[proc.Stray]:
    """Describe what lives below us now. An allowed process covers everything it started."""
    strays: list[proc.Stray] = []
    allowed: set[int] = set()
    for process in proc.descendants():
        stray = proc.describe(process, (*TEST_LABELS, *options.label))
        line = shlex.join(stray.command)
        stray.allowed = process.parent in allowed or any(p.search(line) for p in options.allow)
        if stray.allowed:
            allowed.add(process.pid)
        strays.append(stray)
    return strays


def settle(options: Options, limit: float, step: Callable[[list[proc.Stray]], None]) -> list[proc.Stray]:
    """Look again until only allowed processes are left or the time is up; `step` acts on each look.

    A process that was forked a moment ago still shows its parent's command line, so `--allow` could match it
    by mistake: allowed processes count only when two looks in a row show the same ones.
    """
    end = time.monotonic() + limit
    before: list[tuple[tuple[int, int], list[str]]] | None = None
    while True:
        alive = proc.reap()
        strays = look(options)
        unexpected = [s for s in strays if not s.allowed]
        now = [(s.process.key, s.command) for s in strays]
        steady = now == before if strays else not alive
        if (not unexpected and steady) or time.monotonic() >= end:
            return strays
        before = now
        step(unexpected)
        time.sleep(POLL_SECONDS)


def stop(options: Options, found: list[proc.Stray]) -> None:
    """Stop the strays, also those that appear meanwhile, and mark in `found` the ones that are gone."""
    told: set[tuple[int, int]] = set()

    def ask(strays: list[proc.Stray]) -> None:
        for stray in strays:
            if stray.process.key not in told:
                told.add(stray.process.key)
                proc.send(stray.process, signal.SIGTERM)

    def force(strays: list[proc.Stray]) -> None:
        for stray in strays:
            proc.send(stray.process, signal.SIGKILL)

    _ = settle(options, STOP_SECONDS, ask)
    left = {s.process.key for s in settle(options, STOP_SECONDS, force)}
    for stray in found:
        stray.stopped = not stray.allowed and stray.process.key not in left


def lines(verdict: str, strays: list[proc.Stray], *, kill: bool) -> list[str]:
    """Write the report for people; the first line is the verdict."""
    unexpected = [s for s in strays if not s.allowed]
    expected = f" ({len(strays) - len(unexpected)} allowed)" if len(strays) > len(unexpected) else ""
    if verdict == "clean":
        return [f"strayproc: nothing left behind{expected}"]
    if verdict == "unreadable":
        return ["strayproc: something is left behind, but strayproc cannot see it in /proc"]
    count = f"{len(unexpected)} process{'' if len(unexpected) == 1 else 'es'}"
    text = [f"strayproc: {count} left behind{expected}"]
    for stray in unexpected:
        # The folder of the program is noise here and pushes its arguments off the line; --json has all of it.
        line = shlex.join([Path(stray.command[0]).name or stray.command[0], *stray.command[1:]])
        short = line if len(line) <= SHOWN_COMMAND else line[: SHOWN_COMMAND - 3] + "..."
        text.append(f"  {stray.process.pid}  {short}")
        for name, value in stray.labels.items():
            text.append(f"      started by {value}" if name in TEST_LABELS else f"      {name}={value}")
        facts = [f"listens on {port}" for port in stray.ports]
        facts += ["keeps your output open"] if stray.holds_output else []
        facts += [f"{stray.age_seconds:g} s old"]
        facts += [("stopped" if stray.stopped else "STILL RUNNING") if kill else "still running"]
        text.append(f"      {', '.join(facts)}")
    return text


def as_json(verdict: str, command: Sequence[str], code: int, strays: list[proc.Stray]) -> str:
    """Write the report for programs."""
    rows = [
        {
            "pid": s.process.pid,
            "parent": s.process.parent,
            "command": s.command,
            "age_seconds": s.age_seconds,
            "labels": s.labels,
            "ports": s.ports,
            "holds_output": s.holds_output,
            "allowed": s.allowed,
            "stopped": s.stopped,
        }
        for s in strays
    ]
    report = {
        "schema_version": SCHEMA_VERSION,
        "verdict": verdict,
        "command": list(command),
        "command_exit_code": code,
        "strays": rows,
    }
    return json.dumps(report, indent=2) + "\n"


def check(options: Options) -> int:
    """Run the command, look at what is left, report, and return the exit code."""
    proc.adopt_orphans()
    code = run(options.command)
    strays = settle(options, options.grace, lambda _: None)
    if any(not s.allowed for s in strays):
        verdict = "strays"
    else:
        # An allowed process keeps reap() true, so then the kernel is asked about each child by itself.
        hidden = proc.reap() and (not strays or proc.hidden_child())
        verdict = "unreadable" if hidden else "clean"
    if options.kill and verdict == "strays":
        stop(options, strays)
    if code >= SIGNAL_BASE:
        # The command was cut off, most likely in the middle of a line.
        print(file=sys.stderr)
    for line in lines(verdict, strays, kill=options.kill):
        print(line, file=sys.stderr)
    if options.json:
        _ = options.json.write_text(as_json(verdict, options.command, code, strays), encoding="utf-8")
    return code or (0 if options.warn or verdict == "clean" else STRAYS)


def main(args: Sequence[str]) -> int:
    """Return the exit code; our own errors never look like the command's."""
    if list(args) == ["agent-help"]:
        print(AGENT_HELP, end="")
        return 0
    options = parse(args)
    if not sys.platform.startswith("linux"):
        print("strayproc: error: only Linux can hand orphans to another process", file=sys.stderr)
        return OWN_ERROR
    try:
        return check(options)
    except OSError as error:
        print(f"strayproc: error: {error}", file=sys.stderr)
        # Only the start of the command names a file that is this very command.
        if cast("object", error.filename) != options.command[0]:  # typed as Any
            return OWN_ERROR
        return NOT_FOUND if isinstance(error, FileNotFoundError) else NOT_RUNNABLE


def entry() -> NoReturn:
    """Entry point of both command names."""
    sys.exit(main(sys.argv[1:]))
