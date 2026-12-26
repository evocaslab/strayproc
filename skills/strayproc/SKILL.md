---
name: strayproc
description: Find processes that a test run or script left running, and the test that started them. Use when a port is
  already in use after a test run, when a CI step hangs after its tests passed, or after writing a test that starts a
  server or another program. Linux only.
license: MIT OR Apache-2.0
---

# strayproc

```bash
evocaslab-strayproc --kill -- <the command that runs the tests>
```

- Exit 1 with "N processes left behind": each entry names the process and, for pytest and nextest, the test that
  started it. Fix that test or fixture so that it stops what it starts, also when it fails.
- Exit 1 with "nothing left behind" is the command's own failure.
- No line that starts with `strayproc:` means that the check did not run. Do not call that clean.
- `--allow REGEX` is for a daemon that is meant to stay, such as a build daemon. Do not use it to make a run pass.
- `--json FILE` writes the facts (`schema_version` 1); `evocaslab-strayproc agent-help` prints its fields.
