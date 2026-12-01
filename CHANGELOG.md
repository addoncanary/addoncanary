# Changelog

## Unreleased

- Panels and menus: everything an add-on draws (its panels, menus, headers, and items it adds to Blender's own menus and headers with `.append()`) is drawn once per version in an area of its editor, with a stand-in layout checked against that Blender's UILayout API. An error only in the new version is a regression (`DRAW_ERROR`, with a 💡 hint), shown in a new "Panels and menus" section. Blender itself only prints these errors, and the panel or menu item just disappears. On 20 sequencer add-ons from the catalog it found the two such breakages we had earlier found by hand (a counter in the sequencer header, an entry in the sequencer View menu), with no false alarms.
- Operators run in their own editor first: the editor of the add-on's shortcut for them, of their name (`sequencer.*`), or where the add-on draws their button, if `poll()` passes there. Before, a sequencer operator whose `poll()` also passed in the timeline ran there and often failed with "context is incorrect" in both versions. On one sequencer add-on from the catalog: operators working in 4.5 25 → 34, "fails differently" 17 → 8 (9 of them are plain regressions now). Storypencil: the same 8 regressions with the recipe, the same 3 without it; one operator that failed in both versions now works in both.
- 💡 hints for removed function arguments and enum values: e.g. `new_effect(frame_end=...)` (5.0: `length`, so the fix needs a version check), `new_effect(type='TRANSFORM')` (removed, no replacement), `render.engine = 'BLENDER_EEVEE_NEXT'` (now `'BLENDER_EEVEE'`). The API dump now also records function arguments with their enum values and operator enum values; cached dumps are remade once. Between 4.5.17 and 5.3.0: 11 functions lost an argument, 634 enums lost values. On the 25 reports of the sequencer and pilot add-ons, the existing hints are unchanged.
- An operator that crashes Blender in `--background` is run again with a window, and the report uses that run (some Blender code crashes only without a window).
- Blender always runs without network: `HTTP(S)_PROXY` points to a port nothing listens on (`ADDONCANARY_ALLOW_NETWORK=1` turns it off). Network code outside the operator class was not caught by the danger check.
- Fix: run folders are short (`4.5-s01`) and the operator name is only in `summary.json`. Long paths broke the install of add-ons with bundled wheels on Windows (paths over 260 characters).

## 0.2.0 (2026-11-30)

- 💡 Fix hints: the report compares the Python API of both Blender builds (`src/apidiff.py`, `src/api_dump.py`; read once per build and cached) and, when an error names a removed type, property, context member or operator, suggests the replacement. For Storypencil all 8 regressions get a hint. `--no-hints` turns it off.
- `python src/apidiff.py 4.5 5.3 --md api-changes.md`: the whole API diff as a table.
- Standard scene: Video Sequencer strips (color, image, sound, scene) and an annotation; a new last mode runs operators in a Video Sequencer area, with the sequencer scene set in 5.0+. Storypencil without a recipe: 3 of 8 regressions found (was 2). On five sequencer add-ons from the catalog, operators actually tested in 4.5: 0 → 3, 4 → 42 and 12 → 16 on three of them, the same on the other two. The pilot add-ons give the same results as before.
- `POLL_ERROR` (❌): `poll()` raises an error in an editor and never passes. Before, it was ⚠️ "poll() did not pass" and a regression looked only "suspicious" (on one sequencer add-on from the catalog: 21 operators whose `poll()` uses the removed `context.sequences` or `context.selected_sequences`).
- *fails differently*: broken in both versions, but the new one fails on a removed name (💡) or crashes. Counted under "broken in both" and shown apart.
- Fix: when an add-on switches the window to another scene, the standard objects are linked into it (before, every mode failed after Storypencil's Setup).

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
