# AddonCanary: Storypencil - Storyboard Tools 1.2.0

2026-12-02 · Blender **4.5.17 LTS** vs **5.3.0** · file `storypencil-1.2.0.zip`

## Summary

- Operators: **11**
- **Regressions (✅ in 4.5, ❌/💥 in 5.3): 3**
- Suspicious (✅ in 4.5, ⚠️ in 5.3): 0
- Broken in both: 2
- Regressions the standard scene alone finds (without the recipe): 3
- Regressions with a 💡 fix hint: 3 (see Fix hints below)
- Panels, menus, headers: 9, **regressions: 0**, broken in both: 0 (see Panels and menus below)
- Found in the code, without running it (not counted above): **6 removed names** in 19 places, 3 of them not seen in any run; 1 possible (see Found in the code below)

| Version | ✅ | ❌ | 💥 | ⚠️ |
| --- | --- | --- | --- | --- |
| 4.5.17 LTS | 5 | 2 | 0 | 4 |
| 5.3.0 | 2 | 5 | 0 | 4 |

Legend: ✅ ran without errors · ❌ Python error (in the operator or in the console) · 💥 Blender crashed or hung · ⚠️ not tested, with the reason.

## What to fix first

3 items broken in 5.3 come from 3 causes, biggest first. One change in the code often fixes the whole group.

1. **1** · AttributeError: 'SequenceEditor' object has no attribute 'sequences' · in `sound.py:99`
   💡 `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
   Affects: `storypencil.duplicate_sound_in_edit_scene`
2. **1** · RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene · in `scene_tools.py:81`
   💡 Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` (new in 5.0), not the window scene. Set it before calling sequencer operators.
   Affects: `storypencil.setup`
3. **1** · AttributeError: 'Context' object has no attribute 'active_sequence_strip' · in `synchro.py:819`
   💡 `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both).
   Affects: `storypencil.tabswitch`

## Found in the code

Names that exist in 4.5 but not in 5.3, found by reading the add-on's code (nothing is run). They also show what the runs above can't reach: operators that were not run, menus, handlers. **Sure**: only Blender has this name there (`context.X`, `bpy.ops.x.y`, `scene.sequence_editor.X`); *possible*: a short name on something we can't tell, maybe the add-on's own, or a use the add-on may handle with its own `hasattr()` check. Not counted in the numbers above.

| Name | | Where | Seen in a run | 💡 |
| --- | --- | --- | --- | --- |
| `SequenceEditor.sequences` | **sure** | `sound.py:21`, `sound.py:44`, `sound.py:59`, `sound.py:61`, `sound.py:99`, `synchro.py:325` and 6 more | yes | `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both). |
| `Action.fcurves` | **sure** | `utils.py:37`, `utils.py:86`, `utils.py:96` | **no** | `Action.fcurves` exists in 4.5.17 but not in 5.3.0; no direct replacement found. |
| `SequenceEditor.sequences_all` | **sure** | `render.py:94` | **no** | `SequenceEditor.sequences_all` exists in 4.5.17 but not in 5.3.0. **Use** `strips_all` (also in 4.5.17, so the fix works in both). |
| `bpy.ops.sequencer.image_strip_add(frame_end=)` | **sure** | `render.py:252` | **no** | argument `frame_end` of `bpy.ops.sequencer.image_strip_add` exists in 4.5.17 but not in 5.3.0. |
| `context.active_sequence_strip` | **sure** | `synchro.py:819` | yes | `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both). |
| `context.sequences` | **sure** | `synchro.py:378` | yes | `context.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both). |
| `MetaStrip/SequenceEditor.sequences` | *possible* | `synchro.py:396` | yes | `MetaStrip.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both). |

## Operators

| Operator | 4.5 | 5.3 | Compare | Tested by | Details (5.3) | Standard scene only |
| --- | --- | --- | --- | --- | --- | --- |
| `storypencil.close_secondary_window` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: closes Blender | ⚠️ → ⚠️ |
| `storypencil.create_secondary_window` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect (synchro.py:135) | ❌ → ❌ |
| `storypencil.duplicate_sound_in_edit_scene` | ✅ OK | ❌ ERROR | **REGRESSION** | standard scene (SEQUENCER, SEQUENCE_EDITOR) | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (sound.py:99) | ✅ → ❌ |
| `storypencil.new_scene` | ✅ OK | ✅ OK |  | standard scene (SEQUENCER, SEQUENCE_EDITOR), with a window (crashed without one), its editor (by button), after the add-on's own operators |  | ✅ → ✅ |
| `storypencil.render_vse` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: deletes or moves files; renders and writes images | ⚠️ → ⚠️ |
| `storypencil.setup` | ✅ OK | ❌ ERROR | **REGRESSION** | standard scene (OBJECT, DOPESHEET_EDITOR) | RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene (scene_tools.py:81) | ✅ → ❌ |
| `storypencil.switch` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | standard scene | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `storypencil.sync_set_main` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect (synchro.py:135) | ❌ → ❌ |
| `storypencil.sync_toggle_secondary` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `storypencil.sync_window_bring_front` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | standard scene (OBJECT, DOPESHEET_EDITOR) | did nothing with default values (needs a dialog or some state) | ⚠️ → ⚠️ |
| `storypencil.tabswitch` | ✅ OK | ❌ ERROR | **REGRESSION** | standard scene (SEQUENCER, SEQUENCE_EDITOR), its editor (by keymap) | AttributeError: 'Context' object has no attribute 'active_sequence_strip' (synchro.py:819) | ✅ → ❌ |

## Panels and menus

Everything the add-on draws: its panels, menus and headers, and the items it adds to Blender's own menus and headers. Each draw() is called in an area of its editor on the standard scene (panels: after their poll()). Blender hides these errors in the interface: the panel or menu item just disappears and the error is only printed to the console.

| Item | Kind | Editor | 4.5 | 5.3 | Compare | Details |
| --- | --- | --- | --- | --- | --- | --- |
| `DOPESHEET_HT_header:draw_sync_header` | Header item | DOPESHEET_EDITOR | ✅ OK | ✅ OK |  |  |
| `SEQUENCER_HT_header:draw_sync_sequencer_header` | Header item | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `SEQUENCER_MT_add:draw_new_scene` | Menu item | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `STORYPENCIL_PT_General` | Panel | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `STORYPENCIL_PT_ModePanel` | Panel | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `STORYPENCIL_PT_RenderPanel` | Panel | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `STORYPENCIL_PT_Settings` | Panel | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `STORYPENCIL_PT_SettingsNew` | Panel | SEQUENCE_EDITOR | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_paint_grease_pencil:setup_storyboard` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |

## 💡 Fix hints

From the Python API diff 4.5.17 LTS → 5.3.0: names that exist in 4.5 but not in 5.3, and what replaced them. **Use** = a known rename; *maybe* = a guess by name and type, check it.

- `storypencil.duplicate_sound_in_edit_scene` (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
- `storypencil.setup` (REGRESSION): Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` (new in 5.0), not the window scene. Set it before calling sequencer operators.
- `storypencil.tabswitch` (REGRESSION): `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both).

## Why ⚠️

- skipped as dangerous: 4
- poll() did not pass in any mode/area: 2
- did nothing with default values (needs a dialog or some state): 2

## Error texts

**`storypencil.create_secondary_window` in 4.5.17 LTS** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\4.5-s02\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
    bpy.ops.wm.window_new_main()
  File "blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py", line 109, in __call__
    ret = _op_call(self.idname_py(), kw)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect
Location: blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py:107
```

**`storypencil.create_secondary_window` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s02\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
    bpy.ops.wm.window_new_main()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect
Location: src\harness.py:92
```

**`storypencil.duplicate_sound_in_edit_scene` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s03\config\extensions\user_default\storypencil_storyboard_tools\sound.py", line 131, in execute
    dispatch_sounds_in_scenes(
    ~~~~~~~~~~~~~~~~~~~~~~~~~^
        selected_scn_only=scene.storypencil_selected_scn_only,
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        skip_mute=scene.storypencil_skip_sound_mute)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s03\config\extensions\user_default\storypencil_storyboard_tools\sound.py", line 99, in dispatch_sounds_in_scenes
    for strip in edit.sequences:
                 ^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences'
Location: src\harness.py:92
```

**`storypencil.setup` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s06\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 175, in execute
    bpy.ops.storypencil.new_scene()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s06\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 81, in execute
    bpy.ops.sequencer.scene_strip_add(
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^
        frame_start=cfra_prv + offset, scene=scene_new.name)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene
Location: reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s06\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py:175
Location: src\harness.py:92
```

**`storypencil.sync_set_main` in 4.5.17 LTS** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\4.5-s08\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 99, in execute
    bpy.ops.storypencil.create_secondary_window()
  File "blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py", line 109, in __call__
    ret = _op_call(self.idname_py(), kw)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\4.5-s08\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
    bpy.ops.wm.window_new_main()
  File "blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py", line 109, in __call__
    ret = _op_call(self.idname_py(), kw)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect
Location: blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py:109
Location: blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py:107
```

**`storypencil.sync_set_main` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s08\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 99, in execute
    bpy.ops.storypencil.create_secondary_window()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s08\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
    bpy.ops.wm.window_new_main()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect
Location: reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s08\config\extensions\user_default\storypencil_storyboard_tools\synchro.py:99
Location: src\harness.py:92
```

**`storypencil.tabswitch` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-183100\5.3-s11\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 819, in execute
    if context.active_sequence_strip and context.active_sequence_strip.type == 'META':
       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'Context' object has no attribute 'active_sequence_strip'
Location: src\harness.py:92
```


## How it was run

- Standard scene: every operator in its own Blender process (`--background`, fresh config folder), cube selected and active, an annotation and Video Sequencer strips in the scene, modes tried in order until poll() passes: object, edit, sculpt, vertex/weight/texture paint, pose (armature with a bone), Grease Pencil object/edit/draw, 3D view through the camera, Video Sequencer. Default property values. Before that, the operator's own editor is tried (from the add-on's shortcut for it, its name such as `sequencer.*`, or the editor where the add-on draws its button), if poll() passes there.
- Blender runs without network: a proxy nothing listens on (`HTTP(S)_PROXY=127.0.0.1:9`).
- An operator that crashes Blender in `--background` is run again with a window; the report shows the run with a window (some Blender code crashes only without one).
- poll() that raises an error (in an editor area) and never passes counts as an error (POLL_ERROR), not as "not tested": the add-on can't be used there.
- Dangerous operators (files, network, closing Blender, by name and by the operator's code) are not run there.
- An operator whose poll() failed everywhere, or that did nothing, is tried again after the add-on's own operators that worked in 4.5 (same chain in both versions); after "did nothing" the new result counts only if all of those operators worked in that version too.
- A recipe (if any) is a chain of steps in one Blender with a window, written for this add-on.
- Time: 4.5.17 LTS 12.6 s, 5.3.0 24.1 s

Made with AddonCanary 0.4.0.
