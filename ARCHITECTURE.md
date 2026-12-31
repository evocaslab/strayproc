# Architecture

Two modules: [`proc.py`](src/strayproc/proc.py) reads `/proc` and sends signals, [`cli.py`](src/strayproc/cli.py) runs
the command, decides and reports. What a user reaches with it, and the test that proves it:
[docs/user-stories.md](docs/user-stories.md).

1. **Adopt.** `prctl(PR_SET_CHILD_SUBREAPER)` makes strayproc the parent of every descendant whose own parent ends. A
   daemon that forks twice and leaves the session still ends up here, so nothing has to be guessed from names.
2. **Run.** The command is started and waited for. SIGTERM, SIGHUP and SIGINT are passed on to it. A Ctrl-C in a
   terminal reaches the command by itself and is not sent twice.
3. **Settle.** After the command ends, strayproc looks at the processes below itself until none is left or the grace is
   over. Two sources must agree: `/proc` gives the list, and `waitpid` tells whether a child is alive at all. When only
   `waitpid` says yes, the verdict is `unreadable`, which fails like a stray.
4. **Describe.** For each process: command line, age, the named environment variables, listening TCP ports, and whether
   it holds the same output pipe as strayproc. A variable with the value strayproc itself was started with is left out:
   it says nothing about the stray.
5. **Stop**, only with `--kill`. A signal goes through a pidfd, after a check of the start time, so a reused pid is
   never hit.

Known limit: a process that was forked and never ran another program shows the command line of its parent. `--allow`
sees that line too.
