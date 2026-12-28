#!/usr/bin/env bash
# Runs every test file.
set -eu
cd "$(dirname "$0")"
for file in tests/test_*.py; do
  python3 -m unittest -v "$file"
done
