#!/usr/bin/env bash
set -euo pipefail

YES=false
SKIP_LOAD=false
DRY_RUN=false
APP_ARGS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --yes|-y)    YES=true ;;
        --skip-load) SKIP_LOAD=true ;;
        --dry-run)   DRY_RUN=true ;;
        --)          shift; APP_ARGS=("$@"); break ;;
        -h|--help)   echo "Usage: bash Projects/run_all.sh [--yes] [--skip-load] [--dry-run] [-- app.py options]"; exit 0 ;;
        *)           echo "Unknown option: $1 (see --help)" >&2; exit 2 ;;
    esac
    shift
done

# Every command runs from the repo root, where .env and pyproject.toml are.
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if ! $DRY_RUN; then
    command -v uv >/dev/null || { echo "uv is not installed: https://docs.astral.sh/uv/" >&2; exit 1; }
    [[ -f .env ]] || { echo "No .env in $(pwd). Create it (see Projects/.env.example) and set DATABASE_URL." >&2; exit 1; }
fi

step() { printf '\n========== %s ==========\n' "$1"; }
run() {
    echo "+ $*"
    $DRY_RUN || "$@"
}

if $SKIP_LOAD; then
    step "1/5  data/load.py (skipped)"
else
    step "1/5  Load the database (data/load.py)"
    if ! $YES && ! $DRY_RUN; then
        read -r -p "load.py --reset DROPS and rebuilds every project table. Continue? [y/N] " answer
        [[ "$answer" =~ ^[Yy]$ ]] || { echo "Stopped. Use --skip-load to run the other steps."; exit 1; }
    fi
    run uv run --env-file .env data/load.py --reset
fi

step "2/5  Project 1 queries (Projects/Project1/queries/run_queries.py)"
run uv run --env-file .env Projects/Project1/queries/run_queries.py

step "3/5  Project 2 analytics (Projects/Project2/analytics/run_queries.py)"
run uv run --env-file .env Projects/Project2/analytics/run_queries.py

step "4/5  Project 3 benchmarks (Projects/Project3/run_benchmarks.sh)"
run bash Projects/Project3/run_benchmarks.sh

step "5/5  Trip map (Artifact/app.py), Ctrl+C to stop"
run uv run --env-file .env Artifact/app.py --source db ${APP_ARGS[@]+"${APP_ARGS[@]}"}
