# Contributing to strayproc

Contributions are welcome. General organization guidelines also apply:
[EvoCASLab CONTRIBUTING.md](https://github.com/evocaslab/.github/blob/main/CONTRIBUTING.md).

## Developer Certificate of Origin (DCO)

Every commit must include a DCO sign-off line confirming that you have the right to submit the contribution under the
terms of the [Developer Certificate of Origin (DCO 1.1)](https://developercertificate.org/):

```text
Signed-off-by: Your Name <you@example.com>
```

Use `git commit -s` to add this line automatically.

## License

Contributions to `strayproc` are dual-licensed under `MIT OR Apache-2.0` ([LICENSE](LICENSE)), at the recipient's
option, without additional terms or conditions. See [TRADEMARKS.md](TRADEMARKS.md) for trademark terms.

## Development

- Run the checks before opening a pull request:
  ```bash
  uv run ruff check && uv run ruff format --check && uv run pytest -q
  ```
- Start any new behaviour or bug fix with a failing test. Tests run the real command line against real processes (no
  mocks) and use the `marker` fixture so nothing is left behind on failure.
- Keep runtime dependencies empty (standard library only, Linux only).
- When changing an option, exit code, or JSON field, update `--help`, `agent-help`, [README.md](README.md), and
  [skills/strayproc/SKILL.md](skills/strayproc/SKILL.md) in the same commit.

## Security

Please report security issues following the
[EvoCASLab security policy](https://github.com/evocaslab/.github/blob/main/SECURITY.md) rather than opening a public
issue.
