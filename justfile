# List all recipes
[private]
default:
    just --list

# The gate: the same commands as in AGENTS.md and CI
[group('quality')]
q-check:
    uv sync --locked
    uv run ruff check
    uv run ruff format --check
    uv run strayproc -- pytest -q
