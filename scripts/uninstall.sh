#!/usr/bin/env bash
set -euo pipefail

SWIFTBAR_DIR="${SWIFTBAR_DIR:-$HOME/.swiftbar-plugins}"
removed=0

for existing in "$SWIFTBAR_DIR"/copilot-usage.*.py; do
  if [[ -L "$existing" || -f "$existing" ]]; then
    rm -f "$existing"
    echo "Removed: $existing"
    removed=1
  fi
done

if [[ "$removed" -eq 0 ]]; then
  echo "Nothing to remove in $SWIFTBAR_DIR"
fi
