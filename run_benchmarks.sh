#!/usr/bin/env bash
set -euo pipefail

# Run from the project root (where .env and bench/ are located).
uv run --env-file .env bench/changes.py after
uv run --env-file .env bench/benchmark.py before
uv run --env-file .env bench/changes.py before
uv run --env-file .env bench/benchmark.py after
uv run --env-file .env bench/changes.py after
