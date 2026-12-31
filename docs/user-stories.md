# User stories: strayproc

Reviewed against the code on 2026-12-31.

One entry per goal a user reaches with `strayproc`, the Given/When/Then lines that confirm it, and the test that proves
each. Status: `built` (every line names a test that exists). The tests are in
[tests/test_strayproc.py](../tests/test_strayproc.py); how the tool does it is in
[ARCHITECTURE.md](../ARCHITECTURE.md).

## Index

| Id | Goal | Actor | Status |
| --- | --- | --- | --- |
| US-1 | fail a run that leaves a process behind | developer | built |
| US-2 | find out which test started a stray | developer | built |
| US-3 | stop the strays | developer | built |
| US-4 | accept what is known and expected | developer | built |
| US-5 | read the result from a script or CI job | script or AI agent | built |
| US-6 | cancel a run without losing control | developer | built |

## US-1: fail a run that leaves a process behind

```yaml
schema: 1
id: US-1
actor: developer
goal: fail a run that leaves a process behind
why: so that a passing test suite cannot hide a server it never stopped
status: built
accept:
  - gwt: Given a command that leaves nothing, when run, then its output is unchanged, the report says nothing is left and the exit code is 0.
    test: test_a_clean_command_passes_and_says_so
  - gwt: Given a command that succeeds and leaves a process, when run, then the process is named and the exit code is 1.
    test: test_a_left_process_fails_a_command_that_passed
  - gwt: Given a daemon that detached into its own session, when the command ends, then the daemon is found.
    test: test_a_daemon_that_left_the_session_is_found
  - gwt: Given a process that ends within the grace, when the command ends, then it is no stray.
    test: test_a_process_that_ends_within_the_grace_is_no_stray
  - gwt: Given a command that fails and leaves a process, when run, then the command's own exit code is kept and the process is reported.
    test: test_the_commands_own_failure_wins
proof:
  cmd: uv run --locked pytest
```

## US-2: find out which test started a stray

```yaml
schema: 1
id: US-2
actor: developer
goal: find out which test started a stray
why: so that the repair goes into the right test or fixture
status: built
accept:
  - gwt: Given a pytest test that leaves a server, when the run ends, then the report names the test, the listening port and the whole command line.
    test: test_the_example_names_the_test_and_the_port
  - gwt: Given a stray started with an environment of its own, when reported, then it is listed without a test name.
    test: test_a_process_with_an_environment_of_its_own_is_found_without_a_name
  - gwt: Given a variable named with --label that the command set, when the stray is reported, then its value is shown.
    test: test_a_label_set_by_the_command_is_shown
proof:
  cmd: uv run --locked pytest
```

## US-3: stop the strays

```yaml
schema: 1
id: US-3
actor: developer
goal: stop the strays
why: so that a port is free again and a CI step does not wait for ever
status: built
accept:
  - gwt: Given a stray, when run without --kill, then it keeps running; with --kill it is stopped and the run still fails.
    test: test_without_kill_the_process_lives_and_with_kill_it_is_gone
  - gwt: Given a stray that ignores SIGTERM, when run with --kill, then it is stopped all the same.
    test: test_kill_stops_a_process_that_ignores_sigterm
  - gwt: Given a stray that holds the output of the run, when reported, then it is marked as keeping the output open.
    test: test_a_stray_that_keeps_the_output_open_is_marked
proof:
  cmd: uv run --locked pytest
```

## US-4: accept what is known and expected

```yaml
schema: 1
id: US-4
actor: developer
goal: accept what is known and expected
why: so that the check can start on an old suite and leave a wanted daemon alone
status: built
accept:
  - gwt: Given a stray, when run with --warn, then it is reported and the exit code is the command's own.
    test: test_warn_reports_and_passes
  - gwt: Given a command line that matches --allow, when run with --kill, then that process and all below it are left running and the run passes.
    test: test_allow_covers_a_process_and_its_children
proof:
  cmd: uv run --locked pytest
```

## US-5: read the result from a script or CI job

```yaml
schema: 1
id: US-5
actor: script or AI agent
goal: read the result from a script or CI job
why: so that an error of the tool or a doubt is never taken for a clean run
status: built
accept:
  - gwt: Given --json, when a stray is left, then the file holds the schema version, the verdict, the command's exit code and the facts of each stray.
    test: test_json_holds_the_facts
  - gwt: Given a command that is missing or cannot be run, or a wrong option, when called, then the exit code is 127, 126 or 125.
    test: test_own_errors_use_the_codes_of_env_and_timeout
  - gwt: Given a command ended by a signal, when it leaves nothing, then the exit code is 128 plus the signal number.
    test: test_a_death_by_signal_becomes_128_plus_its_number
  - gwt: Given a process that the kernel reports but /proc does not show, when run, then the run fails and says it cannot see it.
    test: test_a_process_that_proc_hides_is_never_called_clean
  - gwt: Given an allowed process and another that /proc does not show, when run, then the allowed one does not make the run pass.
    test: test_an_allowed_process_does_not_cover_a_hidden_one
proof:
  cmd: uv run --locked pytest
```

## US-6: cancel a run without losing control

```yaml
schema: 1
id: US-6
actor: developer
goal: cancel a run without losing control
why: so that a cancelled run still ends and says what it left
status: built
accept:
  - gwt: Given a running command, when strayproc gets SIGTERM, then the signal reaches the command.
    test: test_sigterm_reaches_the_command
  - gwt: Given a command cut off in the middle of a line, when it ends, then the verdict is on a line of its own.
    test: test_the_verdict_has_a_line_of_its_own_after_an_interrupted_command
  - gwt: Given a command that has ended and a long grace, when strayproc gets SIGTERM, then it ends at once.
    test: test_a_signal_during_the_grace_ends_strayproc_at_once
proof:
  cmd: uv run --locked pytest
```
