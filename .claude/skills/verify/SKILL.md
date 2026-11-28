---
name: verify
description: Run lint, format check, type check and tests. Use before every commit and before saying a change is done.
---

Run these from the repo root, in this order, and stop at the first failure:

1. `uv run ruff check`
2. `uv run ruff format --check`
3. `uv run pyright`
4. `uv run pytest -q`

Report which step failed and the relevant error lines. Do not fix code in `src/avb/`, `evals/` or `tests/` yourself (see CLAUDE.md): explain the failure instead.
