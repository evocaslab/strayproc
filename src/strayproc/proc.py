"""Read the live descendants of this process from /proc, and stop them. Linux only."""

from __future__ import annotations

import contextlib
import ctypes
import itertools
import os
import signal
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable

PROC = Path("/proc")
PR_SET_CHILD_SUBREAPER: Final = 36
TCP_LISTEN: Final = "0A"
OUTPUTS: Final = (1, 2)


@dataclass(frozen=True)
class Process:
    """One live process. `start` (clock ticks since boot) tells it from a later one with the same pid."""

    pid: int
    parent: int
    start: int
    name: str

    @property
    def key(self) -> tuple[int, int]:
        """Identify the process; the parent changes when that one ends."""
        return self.pid, self.start


@dataclass
class Stray:
    """What the report says about one process that outlived the command."""

    process: Process
    command: list[str]
    age_seconds: float
    labels: dict[str, str] = field(default_factory=dict)
    ports: list[int] = field(default_factory=list)
    holds_output: bool = False
    allowed: bool = False
    stopped: bool = False


def adopt_orphans() -> None:
    """Make this process the parent of every descendant whose own parent ends (Linux 3.4 and later)."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def reap() -> bool:
    """Collect the ended children; return whether a live one is left. The kernel answers, not /proc."""
    while True:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return False
        if pid == 0:
            return True


def _pids_since_ours() -> Iterable[int]:
    """Return the pids handed out after ours: the kernel gives them in turn, so all below us are there."""
    probe = os.fork()
    if probe == 0:
        os._exit(0)
    _ = os.waitpid(probe, 0)
    mine = os.getpid()
    if probe > mine:
        return range(mine + 1, probe)
    # The numbers started again from the bottom.
    top = int(Path("/proc/sys/kernel/pid_max").read_text())
    return itertools.chain(range(mine + 1, top), range(1, probe))


def hidden_child() -> bool:
    """Return whether a live child of ours is one that /proc does not show. Each pid is put to the kernel."""
    for pid in _pids_since_ours():
        if _read(pid):
            continue
        with contextlib.suppress(ChildProcessError):
            # None: a child that is still running. WNOWAIT leaves an ended one to be collected.
            if os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:
                return True
    return False


def _read(pid: int) -> Process | None:
    """Return the process, None when it is gone or has ended and only waits to be collected."""
    try:
        text = (PROC / str(pid) / "stat").read_text(errors="replace")
    except OSError:
        return None
    # The name is in parentheses and may hold spaces and parentheses itself, so cut at the last one.
    head, _, tail = text.rpartition(")")
    fields = tail.split()
    if fields[0] in {"Z", "X"}:
        return None
    return Process(pid, int(fields[1]), int(fields[19]), head.partition("(")[2])


def descendants() -> list[Process]:
    """Return the live processes below this one, each parent before its children."""
    children: dict[int, list[Process]] = {}
    for entry in PROC.iterdir():
        found = _read(int(entry.name)) if entry.name.isdecimal() else None
        if found:
            children.setdefault(found.parent, []).append(found)
    ordered: list[Process] = []
    waiting = [os.getpid()]
    while waiting:
        below = sorted(children.pop(waiting.pop(), []), key=lambda p: p.start)
        ordered += below
        waiting += [p.pid for p in reversed(below)]
    return ordered


def _links(pid: int) -> dict[int, str]:
    """Return what each open file descriptor points to; empty when we may not look."""
    links: dict[int, str] = {}
    with contextlib.suppress(OSError):
        for entry in (PROC / str(pid) / "fd").iterdir():
            with contextlib.suppress(OSError):
                links[int(entry.name)] = str(entry.readlink())
    return links


def _ports(pid: int, links: Iterable[str]) -> list[int]:
    """Return the TCP ports the process listens on, read in its own network namespace."""
    sockets = {link[8:-1] for link in links if link.startswith("socket:[")}
    ports: set[int] = set()
    for table in ("tcp", "tcp6") if sockets else ():
        with contextlib.suppress(OSError):
            for line in (PROC / str(pid) / "net" / table).read_text().splitlines()[1:]:
                row = line.split()
                if row[3] == TCP_LISTEN and row[9] in sockets:
                    ports.add(int(row[1].rpartition(":")[2], 16))
    return sorted(ports)


def _labels(pid: int, names: Iterable[str]) -> dict[str, str]:
    """Return the named variables the process was started with, minus those we were started with."""
    try:
        raw = (PROC / str(pid) / "environ").read_bytes().decode(errors="replace")
    except OSError:
        return {}
    pairs = dict(item.split("=", 1) for item in raw.split("\0") if "=" in item)
    return {n: pairs[n] for n in names if n in pairs and pairs[n] != os.environ.get(n)}


def describe(process: Process, names: Iterable[str]) -> Stray:
    """Collect the facts of one process. What cannot be read stays empty."""
    try:
        raw = (PROC / str(process.pid) / "cmdline").read_bytes().decode(errors="replace")
    except OSError:
        raw = ""
    links = _links(process.pid)
    mine = _links(os.getpid())
    pipes = {mine[fd] for fd in OUTPUTS if mine.get(fd, "").startswith("pipe:")}
    age = time.clock_gettime(time.CLOCK_BOOTTIME) - process.start / os.sysconf("SC_CLK_TCK")
    return Stray(
        process=process,
        command=raw.rstrip("\0").split("\0") if raw else [f"[{process.name}]"],
        age_seconds=round(max(age, 0.0), 1),
        labels=_labels(process.pid, names),
        ports=_ports(process.pid, links.values()),
        holds_output=not pipes.isdisjoint(links.values()),
    )


def send(process: Process, number: signal.Signals) -> None:
    """Signal this very process: the pid is pinned first, then checked to be still the same process."""
    with contextlib.suppress(OSError):
        handle = os.pidfd_open(process.pid)
        try:
            now = _read(process.pid)
            if now and now.key == process.key:
                signal.pidfd_send_signal(handle, number)
        finally:
            os.close(handle)
