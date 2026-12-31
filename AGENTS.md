# Working on strayproc

- Gate: `uv run ruff check && uv run ruff format --check && uv run pytest -q`. The same three run in CI.
- A new behaviour or a fix starts with a test that fails. Tests run the real command line on real processes, no mocks.
- A test that starts a process uses the `marker` fixture, so that nothing is left behind when it fails.
- No runtime dependencies. Linux only.
- "Cannot tell" is never reported as clean.
- Changing an option, an exit code or a JSON field means changing `--help`, `agent-help`, the README and the skill in
  the same commit. An exit code or a JSON field that changes its meaning is a breaking change.
- The README's first example is run by a test: update both.
- `README.registry.md` is the copy a package index shows. It is generated (`dossier registry --write`, the version
  pinned in `.pre-commit-config.yaml`): never edit it by hand.
- A behaviour change updates [docs/user-stories.md](docs/user-stories.md) in the same commit.
