# Copilot Usage Menu Bar (SwiftBar)

A lightweight, zero-dependency macOS menu bar plugin for [SwiftBar](https://github.com/swiftbar/SwiftBar) that displays your current GitHub Copilot quota (Premium requests, remaining balance, reset date, and overage status) using the OpenCode auth token already stored on your Mac.

## Features

- Native macOS menu bar item and dropdown (`NSStatusItem` / `NSMenu`) via SwiftBar.
- Zero external dependencies — Python 3 standard library only.
- Threshold coloring in the menu bar (`< 70%` normal, `70–90%` warning, `≥ 90%` or overage critical).
- Three menu bar display formats (`balanced`, `compact`, `remaining`).
- Resilient offline fallback using a local cache of the last successful snapshot (tokens are never cached or printed).
- Quick actions in the dropdown: **Refresh now**, **Open GitHub Copilot Settings**, and **Copy summary**.

## Requirements

- macOS with Python 3 (`/usr/bin/env python3`)
- [SwiftBar](https://github.com/swiftbar/SwiftBar) (`brew install --cask swiftbar`)
- An active `github-copilot` login in OpenCode (`~/.local/share/opencode/auth.json`)

## Quick Start

1. Install SwiftBar (if not installed yet):

   ```bash
   brew install --cask swiftbar
   ```

2. Clone this repository and link the plugin into your SwiftBar plugins folder (defaults to `~/.swiftbar-plugins`):

   ```bash
   git clone https://github.com/lisrec/copilot-usage-menubar.git
   cd copilot-usage-menubar
   ./scripts/install.sh
   ```

   To use a custom refresh interval (e.g. `1m`, `5m`, `10m`) or plugins directory:

   ```bash
   INTERVAL=1m ./scripts/install.sh
   SWIFTBAR_DIR="$HOME/Library/Application Support/SwiftBar/Plugins" INTERVAL=5m ./scripts/install.sh
   ```

3. Open **SwiftBar**, select `~/.swiftbar-plugins` as your Plugins folder (first run only), and enable **Launch at Login**.

## Configuration

The plugin can be tuned via environment variables (optional):

| Variable | Default | Description |
| --- | --- | --- |
| `OPENCODE_AUTH` | `~/.local/share/opencode/auth.json` | Path to OpenCode auth JSON containing `github-copilot.refresh` |
| `COPILOT_BAR_STYLE` | `balanced` | Menu bar label style: `balanced`, `compact`, or `remaining` |
| `COPILOT_WARN_PCT` | `70` | Used percentage threshold for warning color |
| `COPILOT_CRIT_PCT` | `90` | Used percentage threshold for critical color |
| `COPILOT_TIMEOUT_SEC` | `5` | HTTP request timeout in seconds |
| `COPILOT_CACHE_FILE` | `~/.cache/copilot-usage-menubar/last.json` | Cache file for offline fallback (never stores tokens) |

## Development & Tests

Run the unit test suite (standard library `unittest`, no extra packages):

```bash
python3 -m unittest discover -s tests -v
```

Preview the exact SwiftBar output in your terminal:

```bash
./plugin/copilot-usage.5m.py
```

## Uninstall

```bash
./scripts/uninstall.sh
```

To also remove SwiftBar itself:

```bash
brew uninstall --cask swiftbar
```

## Notes & Limitations

- Quota data comes from GitHub's internal endpoint (`https://api.github.com/copilot_internal/user`). Because it is undocumented, GitHub may change its response shape without notice. If requests fail, the plugin falls back to the last cached reading and shows a link to `https://github.com/settings/copilot`.
- The auth token is read in memory for the single HTTPS call and is never logged, printed, or written to cache.
