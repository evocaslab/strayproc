# Why strayproc

A test suite that starts servers, shells or browsers can pass and leave some of them running. The run is green, and the
cost comes later and elsewhere: a busy port, a CI job that never ends, a machine that slowly fills up. The process list
then shows a `python` or a `sleep` with parent 1, and nothing says where it came from.

The README compares it [with other tools](README.md#compared-with-other-tools) and says what it has caught so far.
If one of the others fits, use it. An issue that names one we missed is welcome.

## Choices

- **A wrapper, not a pytest plugin.** Shell scripts, `make` and other test runners leak in the same way
  ([decision](docs/decisions/D-261231-a-wrapper-not-a-pytest-plugin.md)).
- **It fails by default and kills only when asked.** Killing quietly would hide the fault in the test.
- **Python, without dependencies.** Test machines mostly have it, and the tool only reads `/proc` and makes one system
  call. A static binary would suit containers without Python; that is worth a port once somebody needs it.
- **No timeout option.** `timeout 600 strayproc -- make test` does that.
