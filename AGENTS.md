# AGENTS.md

Repository-level instructions for coding agents working on `copilot-usage-menubar`.

## Project Scope

This repository contains a single, minimal SwiftBar menu bar plugin for macOS that displays GitHub Copilot quota from the local OpenCode auth file. Keep it small, reliable, and boring.

## Architecture & Layout

- `plugin/copilot-usage.5m.py` — self-contained executable SwiftBar plugin (Python 3 stdlib only).
- `scripts/install.sh` — symlinks the plugin into the SwiftBar plugins directory (`~/.swiftbar-plugins` by default).
- `scripts/uninstall.sh` — removes the symlink cleanly without deleting user caches or SwiftBar settings.
- `tests/test_plugin.py` — unit tests using Python's built-in `unittest`.

## Rules & Constraints

1. **Zero external dependencies.** Use only the Python 3 standard library and standard macOS/POSIX tools (`sh`, `pbcopy`). Do not introduce `pip`, virtualenvs, Node, or compiled binaries unless explicitly requested.
2. **Never expose secrets.**
   - Never print, log, or cache the GitHub token read from `~/.local/share/opencode/auth.json`.
   - Error messages shown in the menu bar or dropdown must never include authorization headers or token substrings.
   - Cache files must store only sanitized quota counters and timestamps, written with `0600` permissions.
3. **Graceful degradation.** Network errors, timeouts, missing auth files, or schema changes in `copilot_internal/user` must never crash with an unhandled traceback; always emit valid SwiftBar output (falling back to cached data when available).
4. **Keep the plugin fast.** Use a short HTTP timeout (default `5s`) so SwiftBar never hangs the menu bar refresh.
5. **Keep changes minimal and well-tested.** Any change to parsing, formatting, thresholds, or error handling must include unit tests in `tests/test_plugin.py` using fake payloads/temp files (never live network calls in tests).

## Verification

Before committing or declaring work complete:

```bash
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh scripts/uninstall.sh
```

When verifying against a live machine, run `./plugin/copilot-usage.5m.py` and confirm valid SwiftBar output without leaking any token.
