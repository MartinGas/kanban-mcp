#! /bin/bash
set -euo pipefail

uv run ty check src tests 2>&1 | head -n10
uv run ruff format 2>&1 | head -n10
uv run ruff check --fix src tests 2>&1 | head -n10
uv run pytest tests/unit/ 2>&1 | tail -n5