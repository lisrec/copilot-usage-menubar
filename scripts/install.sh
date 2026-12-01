#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SWIFTBAR_DIR="${SWIFTBAR_DIR:-$HOME/.swiftbar-plugins}"
INTERVAL="${INTERVAL:-5m}"
SRC="$REPO_ROOT/plugin/copilot-usage.5m.py"
DEST="$SWIFTBAR_DIR/copilot-usage.${INTERVAL}.py"

if [[ ! -f "$SRC" ]]; then
  echo "Error: plugin not found at $SRC" >&2
  exit 1
fi

mkdir -p "$SWIFTBAR_DIR"
chmod +x "$SRC"

# Remove any older interval symlinks for this plugin to avoid duplicates.
for existing in "$SWIFTBAR_DIR"/copilot-usage.*.py; do
  if [[ -L "$existing" && "$existing" != "$DEST" ]]; then
    rm -f "$existing"
  fi
done

ln -sfn "$SRC" "$DEST"
echo "Installed symlink: $DEST -> $SRC"
echo "Open SwiftBar and make sure its Plugins folder is set to: $SWIFTBAR_DIR"
