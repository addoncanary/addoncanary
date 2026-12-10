# AddonCanary

**Know what breaks before your users do.**

AddonCanary installs a Blender add-on in two Blender versions, runs every operator it registers, and shows what broke in the new version: Python errors, crashes, operators that are gone. When an error comes from a renamed or removed Blender API, the report also says what to use instead.

![AddonCanary report for Storypencil 1.2.0: 8 of 11 operators fail in Blender 5.3](assets/report-storypencil.png)

*Storypencil 1.2.0, Blender 4.5 LTS vs 5.3. In a load check both versions give the same result. When the operators actually run, 8 of 11 fail in 5.3. Full report: [examples/](examples/).*

## How it differs from other checks

- **Static analysis** reads the add-on's code and looks for API names that were removed. It is fast and needs no Blender, but it does not see what happens at runtime.
- **A load check** installs the add-on, enables it and calls `poll()`. It catches import and registration errors, but no operator is executed.
- **AddonCanary executes the operators** in both versions, each in a fresh Blender process, and compares the results. It finds errors that appear only when someone presses the button. It also reads the code for removed names, for the parts no run reaches (see *Found in the code* below), and lists them apart.

> **Warning: AddonCanary runs the add-on's code on your computer**, with your user's permissions, in two Blender versions. Only check add-ons you would install yourself. Operators that look dangerous (deleting or writing files, rendering, network, closing Blender) are skipped on the standard scene, but this is a heuristic, not a sandbox. Import operators are run, with a test file AddonCanary makes, only if nothing else in them or in the add-on functions they call looks dangerous. Blender runs without network: through a proxy nothing listens on (`HTTP(S)_PROXY=127.0.0.1:9`; set `ADDONCANARY_ALLOW_NETWORK=1` to turn this off).

## Don't want to run it yourself?

[Open a "Check my add-on" issue](https://github.com/addoncanary/addoncanary/issues/new?template=check-my-addon.md) with a link to your add-on (extensions.blender.org or a public repository), and I'll post the report there. Free while the project is young.

## Quick start

You need Python 3.11+ (no packages) and Git. Tested on Windows; Linux partly (see [Platforms](#platforms)).

```
git clone https://github.com/addoncanary/addoncanary && cd addoncanary
python tools/get_blender.py 4.5 5.3
python src/addoncanary.py path/to/your-addon.zip
```

The first command gets the code. The second downloads portable Blender 4.5 and 5.3 from [download.blender.org](https://download.blender.org/release/) into `blender/` (about 400 MB each, sha256 checked against the official checksum file). The third checks your add-on: about 30 seconds to a few minutes, depending on the number of operators.

The report is printed to the console and written to `reports/<add-on id>-<date>.md`, `.html` and `.json` (see [Reading the report](#reading-the-report)).

To try it on a known case first: download Storypencil 1.2.0 from [extensions.blender.org](https://extensions.blender.org/add-ons/storypencil-storyboard-tools/) and run `python src/addoncanary.py path/to/storypencil-1.2.0.zip`. Its recipe in `recipes/` is picked up automatically; the run takes about 2 minutes, ends with 8 regressions and `check against manual check of every operator ...: ALL MATCH`, like [the example report](examples/storypencil-1.2.0-with-recipe.md).

### Getting Blender yourself

You can also download the **portable** archive (not the installer) from [download.blender.org/release](https://download.blender.org/release/) and unpack it into `blender/`, keeping the original folder name: `blender/blender-4.5.17-windows-x64/blender.exe` or `blender/blender-5.3.0-linux-x64/blender`. If your portable builds are in another folder, add `--blender-dir D:/path/to/that/folder`. Blender builds you already have work too:

```
python src/addoncanary.py my-addon.zip --old "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe" --new D:/blender-5.3/blender.exe
```

Each run uses its own fresh config folder, so your installed add-ons and preferences are never touched.

### Check against the next Blender (5.4 alpha)

A Blender series with no release yet is taken from the [daily builds](https://builder.blender.org/download/daily/) (sha256 checked):

```
python tools/get_blender.py 5.3 5.4
python src/addoncanary.py path/to/your-addon.zip --versions 5.3 5.4
```

The alpha is unpacked as `blender/blender-5.4.0-alpha-<platform>/` (the build hash is in `BUILD.txt`); `python tools/get_blender.py 5.4 --update` replaces it with today's build. A break found there is a break in a Blender that has not shipped: report it to the add-on author, or to Blender if the API change looks unintended.

### Check on every release (GitHub Action)

Put [examples/ci/addoncanary.yml](examples/ci/addoncanary.yml) into `.github/workflows/` of your add-on's repository, change the zip step to how you build yours, and every release (and every Monday) runs each operator in 5.3 and in the newest 5.4 alpha. The job fails when an operator that worked in 5.3 breaks in 5.4; the table is in the job summary and the full report (`.md`, `.html`, `.json`) is an artifact.

```yaml
      - uses: addoncanary/addoncanary@v0.5.0
        with:
          addon: my_addon.zip     # inputs: old, new, fail-on-regressions, jobs, extra-args
```

On Linux the runs with a window go through `xvfb`. `--fail-on-regressions` does the same on your own machine (exit code 3).

## Reading the report

Each run writes three files to `reports/`: `<add-on>-<date>.md` (Markdown, for GitHub and issues), `.html` (the same report as one file that opens in any browser, no internet needed: a switch shows only the regressions, a filter box, error texts and crash stacks fold open under each row) and `.json` (everything, for tools and `--rebuild`).

| Icon | Meaning |
| --- | --- |
| ✅ | The operator ran without errors |
| ❌ | Python error: the operator raised, or errors were printed to the console while it ran (handlers, draw callbacks) |
| 💥 | Blender crashed or hung (killed after the time limit) |
| ⚠️ | Not tested, with the reason: `poll()` did not pass in any mode, it did nothing (or refused) with the default values or the simulated mouse, it only opened its dialog, or it was skipped as dangerous |

**Where to start.** The Markdown report opens with *What to fix first*: everything broken in the new version, grouped by cause, biggest group first, with the files and lines. Often one removed name breaks many operators, and one replacement fixes them all. For Storypencil, 9 broken items come from 4 causes:

```
1. 5 · AttributeError: 'SequenceEditor' object has no attribute 'sequences' · in synchro.py:475, sound.py:99, synchro.py:716
   💡 `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. Use `strips` (also in 4.5.17, so the fix works in both).
   Affects: storypencil.create_secondary_window, storypencil.duplicate_sound_in_edit_scene, storypencil.switch, ...
```

Comparing versions: **REGRESSION** means ✅ in the old version and ❌/💥 in the new one. *Suspicious* means ✅ in old, ⚠️ in new. *Broken in both* is usually the add-on's own bug, or an operator that our scene cannot satisfy. The Markdown report also contains the error texts with the add-on's file and line (e.g. `synchro.py:475`) and the crash stacks.

**💡 Fix hints.** AddonCanary reads the Python API of both Blender builds (once per build, cached in `reports/tmp/api-cache/`) and compares them. When an error in the new version names something that exists in the old API but not in the new one, the report says so and suggests the replacement, preferring one that also exists in the old version, so one fix works in both:

```
storypencil.switch   ✅ OK   ❌ ERROR   REGRESSION   AttributeError: 'SequenceEditor' object has no attribute 'sequences' (synchro.py:716)
                     💡 `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. Use `strips` (also in 4.5.17, so the fix works in both).
```

"Use" means a known rename (`sequence` → `strip`, `grease_pencil` → `annotation`); "Maybe" is a guess by name and type. A few changes in behaviour have a hand-written note (since 5.0 the sequencer has its own scene). Errors in the add-on's own logic get no hint. For Storypencil all 8 regressions get one.

**Found in the code.** A run only sees the operators it could start. The report also reads the add-on's `.py` files (without running them) and lists every name the API diff says is gone: `context.selected_sequences`, `scene.sequence_editor.sequences`, `bpy.ops.mesh.loop_multi_select`, `bpy.types.X`, removed function arguments and enum values, with the file, the line and the 💡 replacement. This covers what no run reaches: operators skipped as dangerous, ones whose `poll()` never passed, menus, handlers. **Sure** means only Blender has this name there; *possible* means a short name on something we can't tell (it may be the add-on's own field), or a use the add-on may already handle with its own `hasattr()`. Uses the add-on handles (a version check that sends the new version elsewhere, `hasattr()`, `try/except AttributeError`) are counted but not listed; a wrong version check (`if bpy.app.version >= (4, 4): ... .sequences`) is listed. These are not counted as regressions. On 39 add-ons checked so far it found all 6 sequencer add-ons that are broken in 5.x and nothing marked sure in the 14 that work (one of the 6 is broken only in a menu its run can't open). For Storypencil it adds 2 broken places that no run reached:

```
found in the code (not run, not counted above): 6 sure in 19 places (2 not seen in any run), 1 possible
  sure     Action.fcurves                                utils.py:37, utils.py:86, utils.py:96  (no run saw it)
  sure     bpy.ops.sequencer.image_strip_add(frame_end=) render.py:252  (no run saw it)
```

Examples: [Storypencil with a recipe](examples/storypencil-1.2.0-with-recipe.md) (8 regressions) and [the same add-on on the standard scene only](examples/storypencil-1.2.0-standard-scene.md) (3 regressions); each also as `.html` and `.json` in [examples/](examples/).

## FAQ

**Why is an operator ⚠️ (not tested)?** It could not be run in a way that tells anything. The report gives the reason for each one:
- `poll()` did not pass anywhere: the standard scene lacks what it needs (a node tree, a particular object). AddonCanary already tries every mode, the operator's own editor, two selected objects or bones, Bezier curves, one selected face, a saved .blend, and the state your add-on's own operators create.
- It did nothing: it returned "cancelled" or refused with its own message ("select a sound strip"), also after your add-on's other operators.
- It only opened a dialog, a menu or a file browser: what the user picks there is not tested.
- It was skipped as dangerous: it writes or deletes files, renders, uses the network, closes Blender (by its name, its code and the add-on code it calls).

What helps: a recipe (`recipes/<add-on id>.py`, see *Recipes*) can build the state step by step; or [open an issue](https://github.com/addoncanary/addoncanary/issues) with the add-on and the operator. Its code is still covered by *Found in the code*.

**Is ✅ a guarantee?** No. ✅ means the operator ran in that version without a Python error or a crash, with its default values and (when it has them) up to 8 other values of its enum and bool properties. Whether the result is right is not checked.

**Can a regression be a false alarm?** A regression means: the same operator, the same scene and steps, ✅ in the old version and ❌/💥 in the new one. The report gives the error text with your file and line, so it is quick to check. On the 39 add-ons tried so far, every regression was checked against the add-on's code and was real. If you find a false one, please open an issue.

**"Found in the code" lists a line that my version check already handles.** Checks it understands are worked out as the new version would: `if bpy.app.version >= (5, 0)`, `hasattr(x, "strips")`, `getattr(x, "strips", None)`, a flag or a function made from them, `try/except AttributeError`. A check it doesn't understand (for example in a helper of another module) leaves the item listed, at most as *possible* when a `hasattr()` is near. Please tell us which one.

**Does it change my Blender, my add-ons or my files?** No. It uses portable Blender builds, a fresh config folder for every run, and writes only into this folder (`reports/`). Blender runs without network.

**How long does a check take?** About 1 to 2 seconds per operator and version, 4 at a time on a machine with 8+ cores; with other property values a bit more. A 66-operator add-on takes about 4 minutes, a 29-operator one with many retries about the same.

## What it does

For each of the two versions:

1. **Listing.** Install the add-on in a clean Blender and list its operators: does `poll()` pass, does it have `execute`, does it look dangerous. If an add-on registers nothing without a window (some do `if bpy.app.background: return`), the listing is repeated with a window. Then everything the add-on draws (its panels, menus and headers, and items it added to Blender's own menus and headers) is drawn once in an area of its editor: Blender hides errors there, the panel or menu item just disappears.
2. **Standard scene.** Every operator in its own Blender process with a time limit, default property values. The scene: a selected cube, an armature with a bone, a Grease Pencil object, a camera, an annotation, Video Sequencer strips (a color strip, an image and a sound under the playhead, a scene strip later on the timeline) and two timeline markers. Modes are tried until `poll()` passes: object, edit, sculpt, vertex/weight/texture paint, pose, Grease Pencil edit/draw, 3D view through the camera, Video Sequencer (since 5.0 with the workspace's sequencer scene set). Before that, the operator's own editor is tried, if its `poll()` passes there: the editor of the add-on's shortcut for it, of its name (`sequencer.*`), or where the add-on draws its button. An operator that reads a file (import, open, load) gets a small test file made by AddonCanary (an image, a sound, a video, a text, a `.blend`, a `.zip`, ...; the type from its file filter), and the report says so. An operator that only works with the mouse (`invoke()`-only or modal), or whose `execute()` alone does nothing, is started as a user starts it: in a window, with a simulated mouse over its editor (over a strip in the Video Sequencer); a modal one then gets a short drag and Esc. An operator that crashes Blender without a window is run again with one. An operator whose `poll()` failed everywhere is tried again after the add-on's own operators that worked (they often create the object, preset or strips it needs), each in the editor where it worked, then with only one type of sequencer strip selected, and finally in extra states: two selected objects, two selected bones, a Bezier curve (one, two, in edit mode), a cube in edit mode with one selected face. An operator that did nothing in object, pose or edit mode ("select at least two objects", "select only one face") is run once more with one more object or bone selected, or with one face selected; an operator whose code asks whether the .blend is saved is run once more with the scene saved in its run folder; one that still did nothing is run once more after the add-on's own operators that worked (the cutter, the brushstrokes, the rig they make).
3. **Recipe** (optional). A chain of steps written for one add-on, run in one Blender with a window: operators, state preparation and checks of handlers. If Blender crashes on a step, it is restarted and the chain goes on.

Then the two versions are compared, operator by operator. A `poll()` that raises an error in an editor and never passes counts as ❌ (`POLL_ERROR`): the button can't be used. When an operator is broken in both versions but the new one fails on a removed name (it has a 💡 hint) or crashes, it is shown as *fails differently*: a regression hidden behind an older error. Panels and menus are compared the same way (`DRAW_ERROR`) in their own section of the report.

### Recipes

The standard scene is enough for many add-ons. Add-ons that need their own workspaces, a second window or a chain of their own steps need a recipe: `recipes/<add-on id>.py`, picked up automatically. See [recipes/storypencil_storyboard_tools.py](recipes/storypencil_storyboard_tools.py) and the step types in [src/chain.py](src/chain.py): `Test` (run an operator), `Prep` (build state without testing), `Check` (not an operator: a handler, a property). A step that may crash Blender can have a `fallback` that builds the same state another way. For Storypencil the standard scene finds 3 of the 8 regressions; the recipe finds all 8.

### Options

| Option | What it does |
| --- | --- |
| `--versions 4.5 5.3` | Which portable versions in `blender/` to compare (default 4.5 and 5.3; the newest patch release is used) |
| `--old PATH`, `--new PATH` | Use these Blender executables instead |
| `--blender-dir DIR` | Look for portable builds in another folder (or set `ADDONCANARY_BLENDER_DIR`) |
| `--timeout 30` | Time limit per operator, seconds |
| `--jobs N` | Background Blender processes at the same time (default `auto`: half the CPU cores, at most 4). Runs with a window or the simulated mouse and the retries go N at a time too (each its own Blender window). Use `--jobs 1` on a slow machine if runs hit the time limit |
| `--recipe FILE` / `--recipe none` | Use this recipe / no recipe (default: `recipes/<id>.py` if it exists) |
| `--no-standard` | Recipe only, skip the standard scene |
| `--fail-on-regressions` | Exit code 3 when the report has regressions (for CI) |
| `--out DIR`, `--name NAME` | Where to write the report and under which name |
| `--expect FILE` | Compare with a hand-made table (see `tests/expected/`) |
| `--rebuild REPORT.json` | Rebuild the report from an earlier JSON report without running Blender |
| `--variants 8` | After an operator ran ✅ with its default values, run it with up to 8 other values of its own properties (each other enum item, each bool flipped) in both versions; 0 = off |
| `--no-hints` | No 💡 fix hints (they need one extra Blender start per build, about 10 s, cached afterwards); also no code scan |
| `--no-code-scan` | Don't search the add-on's code for names removed in the new version |

Exit code: 0 done, 1 mismatch with `--expect`, 2 setup problem (no Blender, not an add-on, missing file).

Files of every Blender run (console log, results, crash report) stay in `reports/tmp/canary/` for debugging. Reports contain only relative paths.

## What it can't do yet

- **Dialogs and real mouse work.** Default property values, plus up to 8 other values of enum and bool properties for operators that work with their defaults (and a test file for operators that read one). Numbers, text typed into a popup and file dialogs are not tested. Mouse operators get one simulated position and a short drag: enough to run their `invoke()` and `modal()` code, not to check what a real drawing or dragging does. Operators that need the mouse over a particular thing other than a strip (a node, a vertex, a marker) may do nothing and stay ⚠️.
- **The code scan knows only names.** It finds a removed name, a removed argument or enum value written in the code. It does not see names built at run time (`getattr(x, name)`), changes in behaviour, or Python-only helpers that Blender's API listing doesn't describe (`bmesh` types such as `BMLoopUV`). Whether the line actually runs, it can't tell: a removed name in dead code is still listed.
- **Correctness.** It sees errors and crashes, not wrong results. An operator that silently does nothing, or returns "cancelled" after swallowing an exception, looks fine.
- **One standard scene.** A cube, an armature, a Grease Pencil object, a camera, an annotation, sequencer strips, timeline markers; as a last try two objects, two bones, Bezier curves and one selected face. No movie strip, no node trees, no edge loops or UV selection set up for a specific tool yet. Complex add-ons need a recipe.
- **The editor is guessed.** When the add-on gives no hint (no shortcut, no `sequencer.*` name, no button in a panel), an operator runs in the first mode and editor where its `poll()` passes, and may fail there for that reason in both versions. Editors other than the 3D view, the Video Sequencer and those of the default layout are not opened for operators yet.
- **Panels are drawn with a stand-in layout.** `draw()` is real add-on code on real Blender data, but the layout records the calls instead of drawing; it checks them against the UILayout API of that Blender (unknown function, keyword, icon or property). UI lists (`draw_item`) are not drawn yet.
- **Danger detection is a heuristic.** It looks at operator names, at the code of the operator class and at the add-on functions and classes it calls directly, one level deep (a render or a file write deeper down is not seen). It is not a sandbox (see the warning above); the network is cut off by a dead proxy, which programs that ignore proxy settings would bypass.
- **Two versions per run.** Windows is tested; Linux only partly, macOS not at all (see below).
- On the 24 sequencer and video add-ons tried so far, 75% of the operators were actually run in 4.5 (204 of 271; 56% in version 0.2, 73% in 0.3). The rest ended as ⚠️: they did nothing or refused, because the scene lacked the state they need or because the network is cut off (36), skipped as dangerous (18), `poll()` never passed (9), only a dialog or menu opened (2), registered only in the new version (2). On 10 add-ons of other kinds (modeling, UV, curves, rigging, 3D printing), 84% (205 of 243) ran; on 5 importers, 11 of 14 (the other 3 are skipped as dangerous). Other property values added 429 runs of 116 operators on these 39 add-ons: they found 1 regression that the default values miss and 3 errors in both versions.

## Platforms

- **Windows 10/11**: developed and tested here.
- **Linux**: partly tested, under WSL2 (Ubuntu 24.04) only. Runs without a window (listing, standard scene, load check) work in both Blender versions and give the same results as on Windows. Window runs (recipes, add-ons that register nothing in background mode) work with Blender 5.3. Blender 4.5 cannot open a window under WSLg (graphics driver: `EGL_BAD_MATCH`), so a recipe run there is incomplete; its runs with a window end within seconds as ⚠️ `NO_WINDOW` (not tested on this machine, not compared with the other version) instead of waiting for the time limit. A regular Linux desktop is not tested yet. Use `python3` and `tools/get_blender.py` as above. If Blender reports a missing `libSM.so.6`, install `libsm6 libice6` (`sudo apt install libsm6 libice6`).
- **macOS**: not supported yet (the `.app` layout is not handled). Pull requests welcome.

## Other tools in this repository

- `python src/loadcheck.py addon.zip`: load check only (install, enable, `poll()`, disable, enable again), for comparison.
- `python src/selftest.py`: self-test with test add-ons and known results in both versions, about 2 minutes (`--jobs 1`: about 6). Run it after changing `src/`.
- `python -m unittest discover -s tests`: fast checks of the pure functions (comparing results, error texts, log parsing, fix hints, report grouping), no Blender needed, under a second.
- `python src/run.py 5.3 addon.zip --op some.operator`: one Blender run of one operator, for debugging.
- `python src/codescan.py addon.zip`: only the code scan (names removed between 4.5 and 5.3 in the add-on's code), no operator runs; seconds once the API of both builds is cached.
- `python src/apidiff.py 4.5 5.3 --md api-changes.md`: the whole Python API diff between two builds as a table (removed types, properties, context members, operators and their arguments, function arguments and enum values, with likely replacements).
- `python tools/report_image.py report.json out.png`: a picture of a report (used for this README).

## Status

Version 0.4 (see [CHANGELOG](CHANGELOG.md)). So far it has been tried on 39 add-ons from [extensions.blender.org](https://extensions.blender.org) (24 sequencer and video add-ons, 15 of other kinds). Storypencil has 8 regressions in Blender 5.x. Of the 20 sequencer add-ons the catalog offers to Blender 5.x, 6 are broken in 5.3; their maintainers have been told. On the 4 other add-ons, no operator that works in 4.5 fails in 5.3. Feedback from add-on developers is the most useful thing right now. Please open an issue: what was useful, what was noise, which add-on it failed on.

## License

[AGPL-3.0-or-later](LICENSE): the GPL that Blender uses, plus one rule: if you run a modified AddonCanary as a web service, you share your changes too.
