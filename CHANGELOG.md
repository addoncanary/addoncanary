# Changelog

## Unreleased

- 💡 Fix hints: the report compares the Python API of both Blender builds (`src/apidiff.py`, `src/api_dump.py`; read once per build and cached) and, when an error names a removed type, property, context member or operator, suggests the replacement. For Storypencil all 8 regressions get a hint. `--no-hints` turns it off.
- `python src/apidiff.py 4.5 5.3 --md api-changes.md`: the whole API diff as a table.

## 0.1.0 (2026-11-29)

First public version. License: AGPL-3.0-or-later.

- `src/addoncanary.py`: runs every operator of an add-on in two Blender versions and reports regressions (console, Markdown, JSON). Passes: operator listing (repeated with a window if the add-on registers nothing in background mode), standard scene with mode search, retry after the add-on's own operators, optional recipe with crash recovery.
- Clear errors for missing Blender, missing file, a file that is not an add-on; exit code 2 for setup problems.
- Reports contain relative paths only (no user or drive names).
- `tools/get_blender.py`: downloads portable Blender builds from download.blender.org with sha256 check.
- `tools/report_image.py`: renders a report as a PNG.
- `src/loadcheck.py`: install/enable/poll load check, for comparison.
- Windows; Linux partly (WSL2 Ubuntu 24.04: background runs in both versions, window runs in 5.3 only); macOS not supported yet.
- Example reports: Storypencil 1.2.0, Blender 4.5.17 LTS vs 5.3.0 (`examples/`).
