#!/usr/bin/env bash
set -eu
cp -R "$(dirname "$0")/files/." .
git init -q . 2>/dev/null || true
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "chore: initial files"
