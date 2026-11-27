#! /bin/bash

uv run pytest tests/unit/ 2>&1 | tail -n5