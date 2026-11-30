# AddonCanary: Storypencil - Storyboard Tools 1.2.0

2026-11-30 · Blender **4.5.17 LTS** vs **5.3.0** · file `storypencil-1.2.0.zip`

## Summary

- Operators: **11**
- **Regressions (✅ in 4.5, ❌/💥 in 5.3): 3**
- Suspicious (✅ in 4.5, ⚠️ in 5.3): 0
- Broken in both: 3
- Regressions the standard scene alone finds (without the recipe): 3
- Regressions with a 💡 fix hint: 3 (see Fix hints below)

| Version | ✅ | ❌ | 💥 | ⚠️ |
| --- | --- | --- | --- | --- |
| 4.5.17 LTS | 4 | 3 | 0 | 4 |
| 5.3.0 | 1 | 6 | 0 | 4 |

Legend: ✅ ran without errors · ❌ Python error (in the operator or in the console) · 💥 Blender crashed or hung · ⚠️ not tested, with the reason.

## Operators

| Operator | 4.5 | 5.3 | Compare | Tested by | Details (5.3) | Standard scene only |
| --- | --- | --- | --- | --- | --- | --- |
| `storypencil.close_secondary_window` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: closes Blender | ⚠️ → ⚠️ |
| `storypencil.create_secondary_window` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect (synchro.py:135) | ❌ → ❌ |
| `storypencil.duplicate_sound_in_edit_scene` | ✅ OK | ❌ ERROR | **REGRESSION** | standard scene (SEQUENCER, SEQUENCE_EDITOR) | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (sound.py:99) | ✅ → ❌ |
| `storypencil.new_scene` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, OUTLINER), after the add-on's own operators | RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() failed, context is incorrect (scene_tools.py:81) | ❌ → ❌ |
| `storypencil.render_vse` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: deletes or moves files; renders and writes images | ⚠️ → ⚠️ |
| `storypencil.setup` | ✅ OK | ❌ ERROR | **REGRESSION** | standard scene (OBJECT, DOPESHEET_EDITOR) | RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene (scene_tools.py:81) | ✅ → ❌ |
| `storypencil.switch` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | standard scene | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `storypencil.sync_set_main` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect (synchro.py:135) | ❌ → ❌ |
| `storypencil.sync_toggle_secondary` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `storypencil.sync_window_bring_front` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | standard scene (OBJECT, DOPESHEET_EDITOR) | needs a dialog (did nothing with default values) | ⚠️ → ⚠️ |
| `storypencil.tabswitch` | ✅ OK | ❌ ERROR | **REGRESSION** | standard scene (OBJECT, DOPESHEET_EDITOR) | AttributeError: 'Context' object has no attribute 'active_sequence_strip' (synchro.py:819) | ✅ → ❌ |

## 💡 Fix hints

From the Python API diff 4.5.17 LTS → 5.3.0: names that exist in 4.5 but not in 5.3, and what replaced them. **Use** = a known rename; *maybe* = a guess by name and type, check it.

- `storypencil.duplicate_sound_in_edit_scene` (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
- `storypencil.setup` (REGRESSION): Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` (new in 5.0), not the window scene. Set it before calling sequencer operators.
- `storypencil.tabswitch` (REGRESSION): `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both).

## Why ⚠️

- skipped as dangerous: 4
- poll() did not pass in any mode/area: 2
- needs a dialog (did nothing with default values): 2

## Error texts

**`storypencil.create_secondary_window` in 4.5.17 LTS** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\4.5-std-storypencil.create_secondary_window-20261130-160344-672\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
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
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.create_secondary_window-20261130-160402-118\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
    bpy.ops.wm.window_new_main()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect
Location: src\harness.py:92
```

**`storypencil.duplicate_sound_in_edit_scene` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.duplicate_sound_in_edit_scene-20261130-160403-680\config\extensions\user_default\storypencil_storyboard_tools\sound.py", line 131, in execute
    dispatch_sounds_in_scenes(
    ~~~~~~~~~~~~~~~~~~~~~~~~~^
        selected_scn_only=scene.storypencil_selected_scn_only,
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        skip_mute=scene.storypencil_skip_sound_mute)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.duplicate_sound_in_edit_scene-20261130-160403-680\config\extensions\user_default\storypencil_storyboard_tools\sound.py", line 99, in dispatch_sounds_in_scenes
    for strip in edit.sequences:
                 ^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences'
Location: src\harness.py:92
```

**`storypencil.new_scene` in 4.5.17 LTS** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\4.5-std2-storypencil.new_scene-20261130-160357-437\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 81, in execute
    bpy.ops.sequencer.scene_strip_add(
  File "blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py", line 109, in __call__
    ret = _op_call(self.idname_py(), kw)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() failed, context is incorrect
Location: blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py:107
```

**`storypencil.new_scene` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std2-storypencil.new_scene-20261130-160415-906\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 81, in execute
    bpy.ops.sequencer.scene_strip_add(
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^
        frame_start=cfra_prv + offset, scene=scene_new.name)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() failed, context is incorrect
Location: src\harness.py:92
```

**`storypencil.setup` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.setup-20261130-160406-813\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 175, in execute
    bpy.ops.storypencil.new_scene()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.setup-20261130-160406-813\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 81, in execute
    bpy.ops.sequencer.scene_strip_add(
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^
        frame_start=cfra_prv + offset, scene=scene_new.name)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene
Location: reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.setup-20261130-160406-813\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py:175
Location: src\harness.py:92
```

**`storypencil.sync_set_main` in 4.5.17 LTS** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\4.5-std-storypencil.sync_set_main-20261130-160352-159\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 99, in execute
    bpy.ops.storypencil.create_secondary_window()
  File "blender\blender-4.5.17-windows-x64\4.5\scripts\modules\bpy\ops.py", line 109, in __call__
    ret = _op_call(self.idname_py(), kw)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\4.5-std-storypencil.sync_set_main-20261130-160352-159\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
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
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.sync_set_main-20261130-160409-970\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 99, in execute
    bpy.ops.storypencil.create_secondary_window()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.sync_set_main-20261130-160409-970\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 135, in execute
    bpy.ops.wm.window_new_main()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Operator bpy.ops.wm.window_new_main.poll() failed, context is incorrect
Location: reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.sync_set_main-20261130-160409-970\config\extensions\user_default\storypencil_storyboard_tools\synchro.py:99
Location: src\harness.py:92
```

**`storypencil.tabswitch` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261130-160343\5.3-std-storypencil.tabswitch-20261130-160414-311\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 819, in execute
    if context.active_sequence_strip and context.active_sequence_strip.type == 'META':
       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'Context' object has no attribute 'active_sequence_strip'
Location: src\harness.py:92
```


## Check against the manual table (manual check of every operator, done by hand)

**16 mismatch(es).**

| What | Version | Expected | Got | |
| --- | --- | --- | --- | --- |
| `storypencil.setup` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.setup` | 5.3 | 💥 | ❌ | ✗ |
| `storypencil.new_scene` | 4.5 | ✅ | ❌ | ✗ |
| `storypencil.new_scene` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.switch` | 4.5 | ✅ | ⚠️ | ✗ |
| `storypencil.switch` | 5.3 | ❌ | ⚠️ | ✗ |
| `storypencil.tabswitch` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.tabswitch` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.render_vse` | 4.5 | ✅ | ⚠️ | ✗ |
| `storypencil.render_vse` | 5.3 | ❌ | ⚠️ | ✗ |
| `storypencil.sync_set_main` | 4.5 | ✅ | ❌ | ✗ |
| `storypencil.sync_set_main` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.create_secondary_window` | 4.5 | ✅ | ❌ | ✗ |
| `storypencil.create_secondary_window` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.sync_window_bring_front` | 4.5 | ✅ | ⚠️ | ✗ |
| `storypencil.sync_window_bring_front` | 5.3 | ✅ | ⚠️ | ✗ |
| `storypencil.close_secondary_window` | 4.5 | ✅ | ⚠️ | ✗ |
| `storypencil.close_secondary_window` | 5.3 | ✅ | ⚠️ | ✗ |
| `storypencil.sync_toggle_secondary` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.sync_toggle_secondary` | 5.3 | ✅ | ✅ | ✓ |
| `storypencil.duplicate_sound_in_edit_scene` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.duplicate_sound_in_edit_scene` | 5.3 | ❌ | ❌ | ✓ |
| `frame_change_post` | 4.5 | ✅ | — | ✗ |
| `frame_change_post` | 5.3 | ❌ | — | ✗ |
| `save_mode` | 4.5 | ❌ | — | ✗ |
| `save_mode` | 5.3 | ❌ | — | ✗ |

## How it was run

- Standard scene: every operator in its own Blender process (`--background`, fresh config folder), cube selected and active, an annotation and Video Sequencer strips in the scene, modes tried in order until poll() passes: object, edit, sculpt, vertex/weight/texture paint, pose (armature with a bone), Grease Pencil object/edit/draw, 3D view through the camera, Video Sequencer. Default property values.
- poll() that raises an error (in an editor area) and never passes counts as an error (POLL_ERROR), not as "not tested": the add-on can't be used there.
- Dangerous operators (files, network, closing Blender, by name and by the operator's code) are not run there.
- An operator whose poll() failed everywhere is tried again after the add-on's own operators that worked in 4.5 (same chain in both versions).
- A recipe (if any) is a chain of steps in one Blender with a window, written for this add-on.
- Time: 4.5.17 LTS 17.2 s, 5.3.0 18.8 s

Made with AddonCanary 0.2.0.
