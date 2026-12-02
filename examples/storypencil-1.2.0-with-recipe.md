# AddonCanary: Storypencil - Storyboard Tools 1.2.0

2026-12-02 · Blender **4.5.17 LTS** vs **5.3.0** · file `storypencil-1.2.0.zip`

## Summary

- Operators: **11**
- **Regressions (✅ in 4.5, ❌/💥 in 5.3): 8**
- Suspicious (✅ in 4.5, ⚠️ in 5.3): 0
- Broken in both: 0
- Regressions the standard scene alone finds (without the recipe): 3
- Regressions with a 💡 fix hint: 8 (see Fix hints below)
- Panels, menus, headers: 9, **regressions: 0**, broken in both: 0 (see Panels and menus below)
- Found in the code, without running it (not counted above): **6 removed names** in 19 places, 2 of them not seen in any run; 1 possible (see Found in the code below)

| Version | ✅ | ❌ | 💥 | ⚠️ |
| --- | --- | --- | --- | --- |
| 4.5.17 LTS | 11 | 0 | 0 | 0 |
| 5.3.0 | 3 | 7 | 1 | 0 |

Legend: ✅ ran without errors · ❌ Python error (in the operator or in the console) · 💥 Blender crashed or hung · ⚠️ not tested, with the reason.

## What to fix first

9 items broken in 5.3 come from 4 causes, biggest first. One change in the code often fixes the whole group.

1. **5** · AttributeError: 'SequenceEditor' object has no attribute 'sequences' · in `synchro.py:475`, `sound.py:99`, `synchro.py:716`
   💡 `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
   Affects: `storypencil.create_secondary_window`, `storypencil.duplicate_sound_in_edit_scene`, `storypencil.switch`, `storypencil.sync_set_main`, frame_change_post handler while sync is on
2. **2** · RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene · in `scene_tools.py:81`
   💡 Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` (new in 5.0), not the window scene. Set it before calling sequencer operators.
   Affects: `storypencil.new_scene`, `storypencil.setup`
3. **1** · AttributeError: 'SequenceEditor' object has no attribute 'sequences_all' · in `render.py:94`
   💡 `SequenceEditor.sequences_all` exists in 4.5.17 but not in 5.3.0. **Use** `strips_all` (also in 4.5.17, so the fix works in both).
   Affects: `storypencil.render_vse`
4. **1** · AttributeError: 'Context' object has no attribute 'active_sequence_strip' · in `synchro.py:819`
   💡 `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both).
   Affects: `storypencil.tabswitch`

## Found in the code

Names that exist in 4.5 but not in 5.3, found by reading the add-on's code (nothing is run). They also show what the runs above can't reach: operators that were not run, menus, handlers. **Sure**: only Blender has this name there (`context.X`, `bpy.ops.x.y`, `scene.sequence_editor.X`); *possible*: a short name on something we can't tell, maybe the add-on's own, or a use the add-on may handle with its own `hasattr()` check. Not counted in the numbers above.

| Name | | Where | Seen in a run | 💡 |
| --- | --- | --- | --- | --- |
| `SequenceEditor.sequences` | **sure** | `sound.py:21`, `sound.py:44`, `sound.py:59`, `sound.py:61`, `sound.py:99`, `synchro.py:325` and 6 more | yes | `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both). |
| `Action.fcurves` | **sure** | `utils.py:37`, `utils.py:86`, `utils.py:96` | **no** | `Action.fcurves` exists in 4.5.17 but not in 5.3.0; no direct replacement found. |
| `SequenceEditor.sequences_all` | **sure** | `render.py:94` | yes | `SequenceEditor.sequences_all` exists in 4.5.17 but not in 5.3.0. **Use** `strips_all` (also in 4.5.17, so the fix works in both). |
| `bpy.ops.sequencer.image_strip_add(frame_end=)` | **sure** | `render.py:252` | **no** | argument `frame_end` of `bpy.ops.sequencer.image_strip_add` exists in 4.5.17 but not in 5.3.0. |
| `context.active_sequence_strip` | **sure** | `synchro.py:819` | yes | `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both). |
| `context.sequences` | **sure** | `synchro.py:378` | yes | `context.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both). |
| `MetaStrip/SequenceEditor.sequences` | *possible* | `synchro.py:396` | yes | `MetaStrip.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both). |

## Operators

| Operator | 4.5 | 5.3 | Compare | Tested by | Details (5.3) | Standard scene only |
| --- | --- | --- | --- | --- | --- | --- |
| `storypencil.close_secondary_window` | ✅ OK | ✅ OK |  | recipe: close_window |  | ⚠️ → ⚠️ |
| `storypencil.create_secondary_window` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: create_secondary | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (synchro.py:475) | ❌ → ❌ |
| `storypencil.duplicate_sound_in_edit_scene` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: sounds_to_scenes | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (sound.py:99) | ✅ → ❌ |
| `storypencil.new_scene` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: new_scene | RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene (scene_tools.py:81) | ✅ → ✅ |
| `storypencil.render_vse` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: render | AttributeError: 'SequenceEditor' object has no attribute 'sequences_all' (render.py:94) | ⚠️ → ⚠️ |
| `storypencil.setup` | ✅ OK | 💥 CRASH | **REGRESSION** | recipe: setup | Blender crashed: blender::seq::tool_settings_overlap_mode_get (after returning OK) | ✅ → ❌ |
| `storypencil.switch` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: switch, switch_back | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (synchro.py:716) | ⚠️ → ⚠️ |
| `storypencil.sync_set_main` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: sync_set_main | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (synchro.py:475) | ❌ → ❌ |
| `storypencil.sync_toggle_secondary` | ✅ OK | ✅ OK |  | recipe: toggle_secondary |  | ✅ → ✅ |
| `storypencil.sync_window_bring_front` | ✅ OK | ✅ OK |  | recipe: bring_front |  | ⚠️ → ⚠️ |
| `storypencil.tabswitch` | ✅ OK | ❌ ERROR | **REGRESSION** | recipe: tabswitch | AttributeError: 'Context' object has no attribute 'active_sequence_strip' (synchro.py:819) | ✅ → ❌ |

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

- `storypencil.create_secondary_window` (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
- `storypencil.duplicate_sound_in_edit_scene` (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
- `storypencil.new_scene` (REGRESSION): Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` (new in 5.0), not the window scene. Set it before calling sequencer operators.
- `storypencil.render_vse` (REGRESSION): `SequenceEditor.sequences_all` exists in 4.5.17 but not in 5.3.0. **Use** `strips_all` (also in 4.5.17, so the fix works in both).
- `storypencil.setup` (REGRESSION): Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` (new in 5.0), not the window scene. Set it before calling sequencer operators.
- `storypencil.switch` (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
- `storypencil.sync_set_main` (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).
- `storypencil.tabswitch` (REGRESSION): `context.active_sequence_strip` exists in 4.5.17 but not in 5.3.0. **Use** `active_strip` (also in 4.5.17, so the fix works in both).
- frame_change_post handler while sync is on (REGRESSION): `SequenceEditor.sequences` exists in 4.5.17 but not in 5.3.0. **Use** `strips` (also in 4.5.17, so the fix works in both).

## Other checks (not operators)

| Check | 4.5 | 5.3 | Details |
| --- | --- | --- | --- |
| frame_change_post handler while sync is on | ✅ OK | ❌ ERROR | AttributeError: 'SequenceEditor' object has no attribute 'sequences' (synchro.py:475) |
| Mode New Window -> Switch with a second window open (save_mode) | ❌ ERROR | ❌ ERROR | ValueError: 1-2 args execution context is supported (__init__.py:79) |

## Crash stacks

**`storypencil.setup` in 5.3.0**

```
blender::seq::tool_settings_overlap_mode_get
blender::ed::transform::applySeqSlide
blender::ed::transform::transformApply
blender::ed::transform::transform_modal
blender::wm_handler_operator_call
blender::wm_handlers_do_intern
blender::wm_handlers_do
blender::wm_event_do_handlers
```


## Error texts

**`storypencil.create_secondary_window` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 142, in execute
    on_frame_changed()
    ~~~~~~~~~~~~~~~~^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 455, in on_frame_changed
    update_sync(bpy.context)
    ~~~~~~~~~~~^^^^^^^^^^^^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 475, in update_sync
    sequences = main_scene.sequence_editor.sequences
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences'
Location: src\harness.py:92
```

**`storypencil.duplicate_sound_in_edit_scene` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\sound.py", line 131, in execute
    dispatch_sounds_in_scenes(
    ~~~~~~~~~~~~~~~~~~~~~~~~~^
        selected_scn_only=scene.storypencil_selected_scn_only,
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        skip_mute=scene.storypencil_skip_sound_mute)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\sound.py", line 99, in dispatch_sounds_in_scenes
    for strip in edit.sequences:
                 ^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences'
Location: src\harness.py:92
```

**`storypencil.new_scene` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\scene_tools.py", line 81, in execute
    bpy.ops.sequencer.scene_strip_add(
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^
        frame_start=cfra_prv + offset, scene=scene_new.name)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
RuntimeError: Operator bpy.ops.sequencer.scene_strip_add.poll() Context missing sequencer scene
Location: src\harness.py:92
```

**`storypencil.render_vse` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\render.py", line 94, in execute
    sequences = scene.sequence_editor.sequences_all
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences_all'
Location: src\harness.py:92
```

**`storypencil.switch` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 768, in execute
    strip = self.act_strip(context)
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 716, in act_strip
    sequences = scene.sequence_editor.sequences
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences'
Location: src\harness.py:92
```

**`storypencil.sync_set_main` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 99, in execute
    bpy.ops.storypencil.create_secondary_window()
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^
RuntimeError: Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 142, in execute
    on_frame_changed()
    ~~~~~~~~~~~~~~~~^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 455, in on_frame_changed
    update_sync(bpy.context)
    ~~~~~~~~~~~^^^^^^^^^^^^^
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 475, in update_sync
    sequences = main_scene.sequence_editor.sequences
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'SequenceEditor' object has no attribute 'sequences'
Location: reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py:99
Location: src\harness.py:92
```

**`storypencil.tabswitch` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\storypencil_storyboard_tools-20261202-182907\5.3-recipe-2\config\extensions\user_default\storypencil_storyboard_tools\synchro.py", line 819, in execute
    if context.active_sequence_strip and context.active_sequence_strip.type == 'META':
       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'Context' object has no attribute 'active_sequence_strip'
Location: src\harness.py:92
```


## Check against the manual table (manual check of every operator, done by hand)

All match.

| What | Version | Expected | Got | |
| --- | --- | --- | --- | --- |
| `storypencil.setup` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.setup` | 5.3 | 💥 | 💥 | ✓ |
| `storypencil.new_scene` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.new_scene` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.switch` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.switch` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.tabswitch` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.tabswitch` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.render_vse` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.render_vse` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.sync_set_main` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.sync_set_main` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.create_secondary_window` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.create_secondary_window` | 5.3 | ❌ | ❌ | ✓ |
| `storypencil.sync_window_bring_front` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.sync_window_bring_front` | 5.3 | ✅ | ✅ | ✓ |
| `storypencil.close_secondary_window` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.close_secondary_window` | 5.3 | ✅ | ✅ | ✓ |
| `storypencil.sync_toggle_secondary` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.sync_toggle_secondary` | 5.3 | ✅ | ✅ | ✓ |
| `storypencil.duplicate_sound_in_edit_scene` | 4.5 | ✅ | ✅ | ✓ |
| `storypencil.duplicate_sound_in_edit_scene` | 5.3 | ❌ | ❌ | ✓ |
| `frame_change_post` | 4.5 | ✅ | ✅ | ✓ |
| `frame_change_post` | 5.3 | ❌ | ❌ | ✓ |
| `save_mode` | 4.5 | ❌ | ❌ | ✓ |
| `save_mode` | 5.3 | ❌ | ❌ | ✓ |

## How it was run

- Standard scene: every operator in its own Blender process (`--background`, fresh config folder), cube selected and active, an annotation and Video Sequencer strips in the scene, modes tried in order until poll() passes: object, edit, sculpt, vertex/weight/texture paint, pose (armature with a bone), Grease Pencil object/edit/draw, 3D view through the camera, Video Sequencer. Default property values. Before that, the operator's own editor is tried (from the add-on's shortcut for it, its name such as `sequencer.*`, or the editor where the add-on draws its button), if poll() passes there.
- Blender runs without network: a proxy nothing listens on (`HTTP(S)_PROXY=127.0.0.1:9`).
- An operator that crashes Blender in `--background` is run again with a window; the report shows the run with a window (some Blender code crashes only without one).
- poll() that raises an error (in an editor area) and never passes counts as an error (POLL_ERROR), not as "not tested": the add-on can't be used there.
- Dangerous operators (files, network, closing Blender, by name and by the operator's code) are not run there.
- An operator whose poll() failed everywhere, or that did nothing, is tried again after the add-on's own operators that worked in 4.5 (same chain in both versions); after "did nothing" the new result counts only if all of those operators worked in that version too.
- A recipe (if any) is a chain of steps in one Blender with a window, written for this add-on.
- Recipe in 4.5.17 LTS: 1 Blender start(s), crashed steps: none, 37.3 s.
- Recipe in 5.3.0: 2 Blender start(s), crashed steps: setup (CRASH), 38.6 s.
- Time: 4.5.17 LTS 49.9 s, 5.3.0 63.0 s

Made with AddonCanary 0.4.0.
