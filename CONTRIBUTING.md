# Contributing to prompt-craft

Thank you for contributing to **prompt-craft** (`mcp-tool-shop-org/prompt-craft`).

## Development Setup

`prompt-craft` supports Python 3.11+ (tested in CI on 3.11 and 3.13) and uses
[uv](https://docs.astral.sh/uv/) with a committed `uv.lock`:

```bash
git clone https://github.com/mcp-tool-shop-org/prompt-craft.git
cd prompt-craft
uv sync --frozen --extra dev
```

For the Astro/Starlight site under `site/` (Node.js 22+):

```bash
cd site
npm ci
npm run build
```

## Running Verification

Run the full local gate (version coherence, Ruff, Mypy, `pytest -W error`, `-O` optimization pass, wheel/sdist build, and clean-venv wheel smoke test):

```bash
uv run python verify.py --installed
```

Run individual checks directly:

```bash
uv run ruff format --check src tests fuzz verify.py
uv run ruff check src tests fuzz verify.py
uv run mypy src verify.py
uv run pytest -W error -q
```

Opt into staged Python format checks with `git config --local core.hooksPath .githooks`.
The hook uses the same locked Ruff version as CI and checks only staged content.

## Dependency Audits and Repository Map

Run OSV and npm dependency audits before opening a pull request:

```bash
uv run python -m pip_audit -s osv --skip-editable --progress-spinner off
cd site && npm audit --audit-level=high
```

Whenever tracked files or directories change, update and verify the committed Atlas repository map:

```bash
npx --yes @dogfood-lab/atlas@1.28.0 map
npx --yes @dogfood-lab/atlas@1.28.0 check
```

## Fuzzing

An Atheris fuzz harness lives at `fuzz/fuzz_prompt_craft.py`, exercising CPU-only contract
loading/resolution/compilation/linting, threshold tables, holdout manifests, compiled artifacts,
provenance receipts and dispositions, reference sheets, the stdlib filter-0 PNG reader, and
read-only CLI parsing.

A deterministic cross-platform seed and random-byte corpus runs under `pytest` on every OS:

```bash
uv run pytest -W error tests/test_fuzz_corpus.py -v
```

On Linux with `atheris` installed, run continuous coverage-guided fuzzing directly:

```bash
python fuzz/fuzz_prompt_craft.py -max_total_time=60
```

## Pull Request Workflow

1. Create a focused branch from `main`.
2. Add or update tests alongside any parser, validator, gate, or CLI change.
3. Keep all GitHub Actions workflow `uses:` steps pinned to 40-character commit SHAs with `# vX.Y.Z` comments.
4. Ensure `ruff check`, `mypy`, `pytest -W error`, `verify.py --installed`, and `@dogfood-lab/atlas@1.28.0 check` pass.
5. Open a pull request against `main` describing what changed and why.

For security vulnerabilities, do **not** open a public issue; follow [SECURITY.md](SECURITY.md).
