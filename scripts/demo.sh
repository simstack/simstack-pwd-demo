#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
exec uv run --python 3.12 --project pwd-integration --locked python scripts/demo.py "$@"
