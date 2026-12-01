# Contributing Guidelines

This is a small personal utility repository. Keep contributions simple, readable, and dependency-free.

## Principles

- **KISS & YAGNI:** Prefer straightforward Python standard library code over abstractions or external packages.
- **One change per commit:** Keep commits focused and write clear imperative commit messages in English (e.g. `feat: add remaining-only bar style`, `fix: handle missing reset date`).
- **Offline tests only:** Unit tests must mock HTTP calls and use temporary files so they run fast and deterministically without network access or real tokens.

## Workflow

1. Create a feature branch from `main` for non-trivial changes.
2. Make your edits in `plugin/` or `scripts/`.
3. Run checks before committing:
   ```bash
   python3 -m unittest discover -s tests -v
   bash -n scripts/install.sh scripts/uninstall.sh
   ```
4. Update `README.md` if you add or change environment variables, menu actions, or install steps.
