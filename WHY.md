# Why strayproc

A test suite that starts servers, shells or browsers can pass and leave some of them running. The run is green, and the
cost comes later and elsewhere: a busy port, a CI job that never ends, a machine that slowly fills up. The process list
then shows a `python` or a `sleep` with parent 1, and nothing says where it came from.

## What exists, looked at in December 2026

| Tool | Use it when | What is missing for this problem |
| --- | --- | --- |
| [cargo-nextest](https://nexte.st/book/leaky-tests) | Your tests are Rust: it finds leaks per test and can fail the run | It notices a process that keeps the test's output open, not one with its output sent elsewhere |
| [grim-reaper](https://github.com/juntyr/grim-reaper) | You want signals to reach a whole process tree | It reports nothing |
| `systemd-run --scope`, cgroups | You want a hard border around a command | They stop or count processes; which test started one is up to you. Often not available in a CI container |
| `tini`, `dumb-init` | You need a proper first process in a container | They collect ended processes and do not report live ones |
| [pytest-xprocess](https://pypi.org/project/pytest-xprocess/) | You want pytest to manage a server on purpose | It knows only the processes started through it |

If one of these fits, use it. I found no tool that works with any command, sees silent processes too, and names the
test. The search was short, so an issue that names one is welcome.

## Choices

- **A wrapper, not a pytest plugin.** Shell scripts, `make` and other test runners leak in the same way.
- **It fails by default and kills only when asked.** Killing quietly would hide the fault in the test.
- **Python, without dependencies.** Test machines mostly have it, and the tool only reads `/proc` and makes one system
  call. A static binary would suit containers without Python; that is worth a port once somebody needs it.
- **No timeout option.** `timeout 600 strayproc -- make test` does that.
