# strayproc

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/generated/banner-dark.svg">
  <img alt="strayproc" src="brand/generated/banner.svg" width="591">
</picture>

**Your tests pass, and a server they started is still running.** `strayproc` runs a command, then names every process
it left behind and the test that started it. For anyone whose test suite or CI job starts other programs, on Linux.

Status: experimental, not released yet.

This test passes, and never stops its server ([examples/test_server.py](examples/test_server.py)):

```console
$ strayproc --kill -- pytest -q examples/test_server.py
.                                                                        [100%]
1 passed in 0.14s
strayproc: 1 process left behind
  3914980  python -m http.server 8765
      started by examples/test_server.py::test_home_page (call)
      listens on 8765, 1.3 s old, stopped
$ echo $?
1
```

Without it, the same run exits 0. The next one meets "address already in use", or a CI step waits for ever because the
forgotten process still holds its output open.

## Install

It needs Python 3.12 or newer and nothing else. It is not on PyPI yet:

```bash
uv tool install git+https://github.com/evocaslab/strayproc
```

## Use

Put `strayproc --` in front of the command you already run:

```bash
strayproc -- make test
```

| Option | What it does |
| --- | --- |
| `--kill` | stops the strays: SIGTERM, then SIGKILL after 5 s. The run still fails |
| `--warn` | reports, but exits with the command's own code. A way to start on an old test suite |
| `--grace SECONDS` | how long a process may take to end by itself (default 1) |
| `--allow REGEX` | expects a process whose command line matches, and all below it (a build daemon, say). Repeatable |
| `--label NAME` | also shows this environment variable of each stray. Repeatable |
| `--json FILE` | writes the report to a file |

The exit code is the command's own when that is not 0. Otherwise 0 means that nothing was left, and 1 that something
was. 125, 126 and 127 mean the same as for `env` and `timeout`: strayproc failed, the command cannot run, the command
was not found.

## In CI

[examples/github-actions.yml](examples/github-actions.yml) is a whole workflow. The part that matters:

```yaml
- run: uv tool install git+https://github.com/evocaslab/strayproc
- run: strayproc --kill -- uvx pytest -q examples/test_server.py
```

The step goes red although every test passed. Its log ends with the block shown at the top of this page: "1 passed",
then the process, the test and the port. The repair belongs in that test or its fixture:
[examples/test_server_fixed.py](examples/test_server_fixed.py) stops the server also when the test fails.

**A CI step that never ends?** Use `--kill`. The step waits until every process that holds its output is gone, and the
report marks that one with "keeps your output open".

## Which test was it?

pytest and cargo-nextest put the name of the running test into the environment (`PYTEST_CURRENT_TEST`,
`NEXTEST_TEST_NAME`), and every process started by the test inherits it. strayproc reads it back. A server started by a
shared fixture carries the name of the first test that needed it. For another runner, set a variable of your own and
name it with `--label`. The nextest name follows its documentation and is not covered by a test here.

## Has it caught anything?

Tried in December 2026 on five of our own test suites that start processes. The four that ran to the end were clean.
Two were stopped half-way, as a CI timeout does, and left processes running:

- An older version of one suite left a helper that waits in a loop for a file. strayproc named the right test. That was
  a leak we knew: copies from earlier stopped runs were still looping on the same machine after three days. The moment
  matters: the same suite stopped at another point left nothing.
- The fifth suite left a background job that ended by itself within a minute. It was listed without a test name,
  because that suite starts its programs with an environment of its own.

So expect more from it where runs get cancelled or time out than from a suite that always finishes.

## Compared with other tools

Looked at in December 2026; the search was short.

| Tool | Better than strayproc when | Not covered |
| --- | --- | --- |
| [cargo-nextest](https://nexte.st/book/leaky-tests) | your tests are Rust: it checks after each test, not once at the end, and can fail the run | a process whose output goes elsewhere |
| A pytest fixture with [psutil](https://github.com/giampaolo/psutil) that compares children before and after each test | you use only pytest: ten lines, exact, no new tool | daemons that detached, and runs that were stopped |
| [pytest-xprocess](https://pypi.org/project/pytest-xprocess/) | pytest should manage a long-lived server on purpose | processes not started through it |
| [pyleak](https://pypi.org/project/pyleak/) | you look for leaked asyncio tasks or threads | processes |
| [grim-reaper](https://github.com/juntyr/grim-reaper), [orphan-reaper](https://github.com/maandree/orphan-reaper) | you want signals passed on, or a tidy process tree | they report nothing |
| `systemd-run --scope`, cgroups | you need a hard border around a command, also against a killed wrapper | which test it was |

What strayproc adds is the combination: any command, silent and detached processes too, and the name of the test.

## In plain words

It counts who went in and who came out.

A school class visits a museum. At the door the teacher does not ask "did you enjoy it?" but counts heads. If one is
missing, the name tag says which group the child belongs to. The visit went well, and it is still not over.

Example: `strayproc -- sh -c 'sleep 60 & exit 0'` exits with 1 and names `sleep 60`.

Where the comparison breaks:

- strayproc leaves a found process alone unless you say `--kill`.
- It counts once, after the command ended. A process that came and went during the run is not reported.

## What it does not see

- **Work handed to somebody else.** A container started through the Docker daemon, a systemd unit or a `cron` job is
  not a child of your command.
- **A process that ends before the command does.** It looks once, at the end, not after each test.
- **The test's name, when a test starts programs with a fresh environment.** The process is still listed.
- **Anything, when strayproc itself is killed with SIGKILL.** SIGTERM and Ctrl-C are passed on, and it still reports.
- **Other leftovers:** files, threads, database rows.
- **Other systems.** macOS and Windows have no counterpart to the Linux call it relies on.
- If the kernel says that a process is left but `/proc` does not show it, strayproc says so and fails. It never calls
  that clean.

The report prints command lines as they are, so a password given as an argument appears in it.

## Use with AI agents

Agents start servers and forget them. [skills/strayproc/SKILL.md](skills/strayproc/SKILL.md) tells an agent when and
how to use the tool; `strayproc agent-help` prints the options, exit codes and the shape of `--json`
(`schema_version` 1). Scripts should call the long name, `evocaslab-strayproc`, which nothing else uses.

## More

[Why this and not another tool](WHY.md), [how it works](ARCHITECTURE.md), [changes](CHANGELOG.md),
[security](https://github.com/evocaslab/.github/blob/main/SECURITY.md),
[contributing](CONTRIBUTING.md).

## How this is built

The code and the text were written by an AI coding agent (Claude Code) under the maintainer's direction. The tests were
written first and seen failing. Not every line is reviewed by a person. The working rules are in
[AGENTS.md](AGENTS.md).

## License

MIT or Apache-2.0, at your option: [LICENSE](LICENSE). Names and logos are not covered: [TRADEMARKS.md](TRADEMARKS.md).
