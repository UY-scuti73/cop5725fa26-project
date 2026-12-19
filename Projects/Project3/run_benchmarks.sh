#!/usr/bin/env bash
set -euo pipefail

# Runs from the repo root (where .env and pyproject.toml are), wherever it is called from.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

BENCH=Projects/Project3/bench
uv run --env-file .env $BENCH/changes.py after
uv run --env-file .env $BENCH/benchmark.py before
uv run --env-file .env $BENCH/changes.py before
uv run --env-file .env $BENCH/benchmark.py after
uv run --env-file .env $BENCH/changes.py after
