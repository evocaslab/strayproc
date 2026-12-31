---
id: D-261231-a-wrapper-not-a-pytest-plugin
status: accepted
date: 2026-12-31
---

# A wrapper around any command, not a pytest plugin

## Context

A test run can pass and leave processes running. Shell scripts, `make` and other test runners leak in the same way as
pytest. The choice was made with the first version and is written down here from [WHY.md](../../WHY.md).

## Considered options

| Option | Good | Bad |
| --- | --- | --- |
| A wrapper: `strayproc -- COMMAND` | works with any command; finds detached and silent processes | looks once, after the command ended, not after each test |
| A pytest plugin or fixture | can check after each test | pytest only; misses runs started by shell scripts or other runners |

## Decision

A wrapper. It reads the name of the running test from the environment of each stray.

## Consequences

The test is named only when the runner puts it into the environment and the test passes that on. A process that ends
before the command does is not reported.
