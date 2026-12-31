# Why strayproc

A test suite that starts servers, shells or browsers can pass and leave some of them running. The run is green, and the
cost comes later and elsewhere: a busy port, a CI job that never ends, a machine that slowly fills up. The process list
then shows a `python` or a `sleep` with parent 1, and nothing says where it came from.

The README compares it [with other tools](README.md#compared-with-other-tools) and says what it has caught so far.
If one of the others fits, use it. An issue that names one we missed is welcome.

## When not to use it

- You run macOS or Windows.
- You need a check after each test. It looks once, when the command has ended.
- Your tests hand work to the Docker daemon, a systemd unit or `cron`: those processes are not children of your command.

[What it does not see](README.md#what-it-does-not-see) lists the rest.

## Compared with

Checked on 2026-12-31.

| Alternative | Best at | Pick it instead when |
| --- | --- | --- |
| [cargo-nextest](https://nexte.st/docs/features/leaky-tests/) | Flagging, per test, a subprocess that keeps the test's output open; can fail the run | Your tests are Rust and such leaks are what you care about. It does not see a process whose output goes elsewhere |
| [Anakin](https://github.com/Timmmm/anakin) | A Linux wrapper that kills the orphans of a command while it runs | You only want orphans gone, for example on a CI runner |
| [dont-fear-the-reaper](https://github.com/rootmos/dont-fear-the-reaper) | A Linux wrapper that terminates the remaining orphans after the program ends | You only want them stopped after the run |
| [grim-reaper](https://github.com/juntyr/grim-reaper) | A Linux wrapper that passes a signal on to every descendant | You want killing the wrapper to reach a deep process tree |
| [orphan-reaper](https://github.com/maandree/orphan-reaper) | Keeping a process tree structured by reaping orphans | You want a tidy tree, not a report |
| [Tini](https://github.com/krallin/tini) | A small init for containers that reaps zombies and forwards signals | You need an entrypoint, not a leak check |
| [systemd-run](https://man7.org/linux/man-pages/man1/systemd-run.1.html) | Running a command in its own systemd unit | You want the service manager to hold the command and its processes on a systemd host |
| [pytest-xprocess](https://github.com/pytest-dev/pytest-xprocess) | A pytest plugin that manages long-lived external processes | pytest should run such a server on purpose |
| [pyleak](https://github.com/deepankarm/pyleak) | Detecting leaked asyncio tasks, threads and blocked event loops in Python | Your leaks are inside the Python process |

With pytest alone, a fixture that uses [psutil](https://github.com/giampaolo/psutil) to compare child processes before
and after each test needs no new tool.

What `strayproc` adds is the combination: any command, silent and detached processes too, and the name of the test. No
tool above was seen to do all three.

## Choices

- **A wrapper, not a pytest plugin.** Shell scripts, `make` and other test runners leak in the same way
  ([decision](docs/decisions/D-261231-a-wrapper-not-a-pytest-plugin.md)).
- **It fails by default and kills only when asked.** Killing quietly would hide the fault in the test.
- **Python, without dependencies.** Test machines mostly have it, and the tool only reads `/proc` and makes one system
  call. A static binary would suit containers without Python; that is worth a port once somebody needs it.
- **No timeout option.** `timeout 600 strayproc -- make test` does that.

## What stays out

It runs a command, reports what was left, stops it when asked and writes the report. Containers, cgroups, tasks and
threads inside a process, and processes that end before the command does belong to other tools.

## Sources

Opened on 2026-12-31: the READMEs of [Anakin](https://github.com/Timmmm/anakin),
[dont-fear-the-reaper](https://github.com/rootmos/dont-fear-the-reaper),
[grim-reaper](https://github.com/juntyr/grim-reaper), [orphan-reaper](https://github.com/maandree/orphan-reaper),
[Tini](https://github.com/krallin/tini), [pytest-xprocess](https://github.com/pytest-dev/pytest-xprocess),
[pyleak](https://github.com/deepankarm/pyleak) and [psutil](https://github.com/giampaolo/psutil), the
[cargo-nextest page on leaky tests](https://nexte.st/docs/features/leaky-tests/) and the
[systemd-run manual page](https://man7.org/linux/man-pages/man1/systemd-run.1.html).

Other tools may exist.
