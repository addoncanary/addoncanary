# AddonCanary: CloudRig 2.2.34

2026-12-08 · Blender **5.0.1** vs **5.3.0** · file `add-on-cloudrig-v2.2.34.zip`

## Summary

- Operators: **99**
- **Regressions (✅ in 5.0, ❌/💥 in 5.3): 0**
- Suspicious (✅ in 5.0, ⚠️ in 5.3): 0
- Broken in both: 29
- Regressions the standard scene alone finds (without the recipe): 0
- Regressions with a 💡 fix hint: 0 (see Fix hints below)
- Panels, menus, headers: 31, **regressions: 0**, broken in both: 0 (see Panels and menus below)
- Other property values: 4 runs of 3 operators, **regressions: 0** (in 0 operators whose default values work in both), broken in both: 0 (see Other property values below)
- Found in the code, without running it (not counted above): **0 removed names** in 0 places (see Found in the code below)

| Version | ✅ | ❌ | 💥 | ⚠️ |
| --- | --- | --- | --- | --- |
| 5.0.1 | 39 | 29 | 0 | 31 |
| 5.3.0 | 39 | 29 | 0 | 31 |

Legend: ✅ ran without errors · ❌ Python error (in the operator or in the console) · 💥 Blender crashed or hung · ⚠️ not tested, with the reason.

## Found in the code

Names that exist in 5.0 but not in 5.3, found by reading the add-on's code (nothing is run). They also show what the runs above can't reach: operators that were not run, menus, handlers. **Sure**: only Blender has this name there (`context.X`, `bpy.ops.x.y`, `scene.sequence_editor.X`); *possible*: a short name on something we can't tell, maybe the add-on's own, or a use the add-on may handle with its own `hasattr()` check. Not counted in the numbers above.

Nothing found in 100 files.

## Operators

| Operator | 5.0 | 5.3 | Compare | Tested by | Details (5.3) | Standard scene only |
| --- | --- | --- | --- | --- | --- | --- |
| `action.cloudrig_new` | ❌ ERROR | ❌ ERROR | broken in both | recipe: action_new | AttributeError: 'NoneType' object has no attribute 'action' and no __dict__ for setting new attributes (actions_ui.py:46) | ❌ → ❌ |
| `armature.better_bone_duplicate` | ❌ POLL_ERROR | ❌ POLL_ERROR | broken in both | standard scene | AttributeError: type object 'ARMATURE_OT_better_bone_duplicate' has no attribute 'poll_message_set' (better_bone_extrude.py:129) | ❌ → ❌ |
| `armature.better_bone_extrude` | ✅ OK | ✅ OK |  | recipe: better_bone_extrude |  | ❌ → ❌ |
| `armature.bone_collections_popup` | ✅ OK | ✅ OK |  | recipe: bone_collections_popup |  | ⚠️ → ⚠️ |
| `armature.cloudrig_create_bone_collections_ui` | ✅ OK | ✅ OK |  | recipe: create_bone_collections_ui |  | ❌ → ❌ |
| `armature.flatten_ik_chain` | ❌ ERROR | ❌ ERROR | broken in both | recipe: flatten_ik_chain | AttributeError: 'NoneType' object has no attribute 'component_pbone_chain' (flatten_chain.py:61) | ❌ → ❌ |
| `armature.jump_to_bone` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | TypeError: Converting py args to operator properties: enum "POSE" not found in ('OBJECT', 'EDIT', 'SCULPT', 'VERTEX_PAINT', 'WEIGHT_PAINT', 'TEXTURE_PAINT') (troubleshooting.py:995) | ❌ → ❌ |
| `armature.post_process_new_bones` | ✅ OK | ✅ OK |  | recipe: post_process_new_bones |  | ❌ → ❌ |
| `armature.set_cloudrig_color_name_preset` | ✅ OK | ✅ OK |  | recipe: set_bone_color_name_preset |  | ❌ → ❌ |
| `armature.toggle_action_constraints` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: toggle_action_constraints | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `mesh.bone_chain_from_edge_loops` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | standard scene (EDIT, VIEW_3D), its editor (by button) | it refused on the standard scene: Error: Found only 1 connected loop(s). Select at least 2 separate edge loops to form a chain. | ⚠️ → ⚠️ |
| `mesh.return_to_pose_mode` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: return_to_pose_mode | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_cleanup_properties` | ✅ OK | ✅ OK |  | recipe: cleanup_properties |  | ❌ → ❌ |
| `object.cloudrig_clear_single_keyframes` | ❌ ERROR | ❌ ERROR | broken in both | recipe: clear_single_keyframes | IndexError: bpy_prop_collection[index]: index 0 out of range, size 0 (troubleshooting.py:1383) | ❌ → ❌ |
| `object.cloudrig_copy_bone_collections` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: copy_bone_collections | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_delete_bone_collection` | ✅ OK | ✅ OK |  | recipe: delete_bone_collection |  | ❌ → ❌ |
| `object.cloudrig_delete_object` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `object.cloudrig_dismiss_warning` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | AttributeError: 'NoneType' object has no attribute 'operator' (troubleshooting.py:1611) | ❌ → ❌ |
| `object.cloudrig_edit_action_setup_popup` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: edit_action_setup_popup | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_jump_to_action_setup` | ❌ ERROR | ❌ ERROR | broken in both | recipe: jump_to_action_setup | UnboundLocalError: cannot access local variable 'i' where it is not associated with a value (actions_ui.py:64) | ❌ → ❌ |
| `object.cloudrig_merge_actions_of_action_setups` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: merge_actions | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_metarig_add` | ✅ OK | ✅ OK |  | recipe: metarig_add |  | ❌ → ❌ |
| `object.cloudrig_metarig_toggle` | ✅ OK | ✅ OK |  | recipe: metarig_toggle |  | ⚠️ → ⚠️ |
| `object.cloudrig_push_to_metarig` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: push_to_metarig | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_rename_bone` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: rename_bone | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_rename_bone_coll` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: rename_bone_coll | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_rename_object` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: rename_object | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `object.cloudrig_render_widget_thumbnails` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: renders and writes images | ⚠️ → ⚠️ |
| `object.cloudrig_reparent_metarig_children` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | recipe: reparent_metarig_children | it refused on the standard scene: Error: Target Rig has been removed. Generate the rig again. | ⚠️ → ⚠️ |
| `object.cloudrig_sample_add` | ❌ ERROR | ❌ ERROR | broken in both | recipe: sample_add | AssertionError: Object `Sample_CloudRig_Chain` failed to append from `reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\MetaRigs.blend`. (__init__.py:150) | ❌ → ❌ |
| `object.cloudrig_set_fcurve_defaults` | ❌ ERROR | ❌ ERROR | broken in both | recipe: set_fcurve_defaults | IndexError: bpy_prop_collection[index]: index 0 out of range, size 0 (troubleshooting.py:1409) | ❌ → ❌ |
| `object.cloudrig_set_param` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | recipe: set_param | it refused on the standard scene: Error: Failed to set "" to "": 'bpy_prop_collection[key]: key "" not found' | ⚠️ → ⚠️ |
| `object.cloudrig_split_action_slot` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | recipe: split_action_slot | it refused on the standard scene: Error: Action Setup not found. | ⚠️ → ⚠️ |
| `object.cloudrig_swap_bone_shape` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | recipe: swap_bone_shape | it refused on the standard scene: Error: One of "" or "" were not found. | ⚠️ → ⚠️ |
| `object.cloudrig_tweak_bone_rest_pose` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | AttributeError: 'Mesh' object has no attribute 'edit_bones' (troubleshooting.py:1556) | ❌ → ❌ |
| `object.cloudrig_unlink_widget` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | recipe: unlink_widget | it refused on the standard scene: Error: Custom Shape Collection had been removed. | ⚠️ → ⚠️ |
| `object.property_unset` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | ValueError: not enough values to unpack (expected 2, got 1) (troubleshooting.py:1730) | ❌ → ❌ |
| `object.rename_with_symmetry` | ✅ OK | ✅ OK |  | standard scene (OBJECT, VIEW_3D), its editor (by keymap) |  | ✅ → ✅ |
| `pose.armature_reset` | ✅ OK | ✅ OK |  | recipe: armature_reset |  | ⚠️ → ⚠️ |
| `pose.assign_selected_custom_shape` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (POSE, VIEW_3D) | ValueError: Widget not found: '' (widgets.py:26) | ❌ → ❌ |
| `pose.assign_selected_object_as_custom_shape` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | standard scene | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.cloudrig_add_child_property_to_ui` | ❌ ERROR | ❌ ERROR | broken in both | recipe: add_child_property_to_ui | AttributeError: 'CLOUDRIG_OT_add_child_property_to_ui' object has no attribute 'err_msg' (properties_ui.py:647) | ⚠️ → ⚠️ |
| `pose.cloudrig_add_property_to_ui` | ❌ ERROR | ❌ ERROR | broken in both | recipe: add_property_to_ui | AttributeError: 'CLOUDRIG_OT_add_property_to_ui' object has no attribute 'err_msg' (properties_ui.py:647) | ⚠️ → ⚠️ |
| `pose.cloudrig_assign_component_type` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | recipe: assign_component_type | it refused on the standard scene: Error: A bone must be selected. | ⚠️ → ⚠️ |
| `pose.cloudrig_bone_set_collection_add` | ❌ ERROR | ❌ ERROR | broken in both | recipe: bone_set_collection_add | AttributeError: 'NoneType' object has no attribute 'collections' (bone_set.py:471) | ❌ → ❌ |
| `pose.cloudrig_bone_set_collection_remove` | ❌ POLL_ERROR | ❌ POLL_ERROR | broken in both | standard scene | AttributeError: 'NoneType' object has no attribute 'active_bone_set' (bone_set.py:487) | ❌ → ❌ |
| `pose.cloudrig_bone_set_collection_reset` | ❌ ERROR | ❌ ERROR | broken in both | recipe: bone_set_collection_reset | AttributeError: 'NoneType' object has no attribute 'name' (properties.py:390) | ❌ → ❌ |
| `pose.cloudrig_collection_add` | ✅ OK | ✅ OK |  | recipe: collection_add |  | ⚠️ → ⚠️ |
| `pose.cloudrig_collection_assign` | ✅ OK | ✅ OK |  | recipe: collection_assign |  | ⚠️ → ⚠️ |
| `pose.cloudrig_collection_clipboard_copy` | ✅ OK | ✅ OK |  | recipe: collection_clipboard_copy |  | ⚠️ → ⚠️ |
| `pose.cloudrig_collection_clipboard_paste` | ✅ OK | ✅ OK |  | recipe: collection_clipboard_paste |  | ⚠️ → ⚠️ |
| `pose.cloudrig_collection_delete` | ✅ OK | ✅ OK |  | recipe: collection_delete |  | ⚠️ → ⚠️ |
| `pose.cloudrig_collection_select` | ✅ OK | ✅ OK |  | recipe: collection_select |  | ⚠️ → ⚠️ |
| `pose.cloudrig_collections_reveal_all` | ✅ OK | ✅ OK |  | recipe: collections_reveal_all |  | ❌ → ❌ |
| `pose.cloudrig_copy_component` | ✅ OK | ✅ OK |  | recipe: copy_component |  | ⚠️ → ⚠️ |
| `pose.cloudrig_edit_property_in_ui` | ❌ ERROR | ❌ ERROR | broken in both | recipe: edit_property_in_ui | json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0) (properties_ui.py:782) | ⚠️ → ⚠️ |
| `pose.cloudrig_generate` | ✅ OK | ✅ OK |  | recipe: generate |  | ⚠️ → ⚠️ |
| `pose.cloudrig_keyframe_all_settings` | ✅ OK | ✅ OK |  | recipe: keyframe_all_settings |  | ⚠️ → ⚠️ |
| `pose.cloudrig_lock_ik_axes` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: lock_ik_axes | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.cloudrig_refresh_widget_list` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `pose.cloudrig_remove_component_type` | ✅ OK | ✅ OK |  | recipe: remove_component_type |  | ✅ → ✅ |
| `pose.cloudrig_remove_property_from_ui` | ❌ ERROR | ❌ ERROR | broken in both | recipe: remove_property_from_ui | json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0) (properties_ui.py:838) | ❌ → ❌ |
| `pose.cloudrig_reorder_collections` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR), simulated mouse in the middle of the Dope Sheet | AttributeError: 'NoneType' object has no attribute 'data' (cloudrig.py:2916) | ❌ → ❌ |
| `pose.cloudrig_reorder_component` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: reorder_component | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.cloudrig_reorder_rows` | ❌ ERROR | ❌ ERROR | broken in both | recipe: reorder_rows | json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0) (properties_ui.py:926) | ❌ → ❌ |
| `pose.cloudrig_select_parent_bone` | ✅ OK | ✅ OK |  | recipe: select_parent_bone |  | ❌ → ❌ |
| `pose.cloudrig_set_default_parent` | ❌ ERROR | ❌ ERROR | broken in both | recipe: set_default_parent | IndexError: bpy_prop_collection[index]: index 0 out of range, size 0 (parenting.py:89) | ❌ → ❌ |
| `pose.cloudrig_snap_bake` | ❌ ERROR | ❌ ERROR | broken in both | recipe: snap_bake | ValueError: Bone not found in rig: ``. (<string>:269) | ⚠️ → ⚠️ |
| `pose.cloudrig_switch_parent_bake` | ❌ ERROR | ❌ ERROR | broken in both | recipe: switch_parent_bake | ValueError: Bone not found in rig: ``. (<string>:269) | ⚠️ → ⚠️ |
| `pose.cloudrig_symmetrize_components` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: symmetrize_components | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.cloudrig_toggle_ikfk_bake` | ❌ ERROR | ❌ ERROR | broken in both | recipe: toggle_ikfk_bake | ValueError: Bone not found in rig: ``. (<string>:269) | ⚠️ → ⚠️ |
| `pose.cloudrig_troubleshoot_rotationmode` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: troubleshoot_rotationmode | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.copy_custom_shape_to_selected_bones` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D) |  | ✅ → ✅ |
| `pose.delete_selected` | ✅ OK | ✅ OK |  | standard scene (POSE, VIEW_3D) |  | ✅ → ✅ |
| `pose.disconnect_selected` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D), after the add-on's own operators |  | ✅ → ✅ |
| `pose.dissolve_selected` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D), after the add-on's own operators |  | ✅ → ✅ |
| `pose.duplicate_and_edit_widget_of_selected_bones` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: duplicate_edit_widget | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.edit_bone_display_props` | ✅ OK | ✅ OK |  | standard scene (POSE, VIEW_3D) |  | ✅ → ✅ |
| `pose.edit_widget_of_selected_bones` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: edit_widget | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.parent_active_to_all_selected` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D) |  | ✅ → ✅ |
| `pose.parent_and_connect` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D) |  | ✅ → ✅ |
| `pose.parent_object_to_selected_bones` | ❌ POLL_ERROR | ❌ POLL_ERROR | broken in both | standard scene | TypeError: 'NoneType' object is not iterable (rig.py:108) | ❌ → ❌ |
| `pose.parent_selected_to_active` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D) |  | ✅ → ✅ |
| `pose.reload_selected_shapes` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: reload_shapes | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.scale_custom_shape` | ❌ POLL_ERROR | ❌ POLL_ERROR | broken in both | standard scene | TypeError: 'NoneType' object is not iterable (scale_custom_shape.py:38) | ❌ → ❌ |
| `pose.select_bone_by_name` | ⚠️ NOT_FINISHED | ⚠️ NOT_FINISHED |  | standard scene (POSE, VIEW_3D) | it refused on the standard scene: Error: Bone name not found in rig: | ⚠️ → ⚠️ |
| `pose.select_bone_by_name_relation` | ✅ OK | ✅ OK |  | standard scene (POSE, VIEW_3D) |  | ✅ → ✅ |
| `pose.select_by_name_search` | ❌ ERROR | ❌ ERROR | broken in both | recipe: select_by_name_search | AttributeError: 'NoneType' object has no attribute 'id_data' (cloudrig.py:384) | ❌ → ❌ |
| `pose.separate_selected_bones` | ✅ OK | ✅ OK |  | standard scene (POSE, VIEW_3D) |  | ✅ → ✅ |
| `pose.symmetrize_rigging` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: symmetrize_rigging | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.unassign_custom_shape` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | recipe: unassign_custom_shape | poll() did not pass in any mode/area | ⚠️ → ⚠️ |
| `pose.unparent_selected` | ✅ OK | ✅ OK |  | standard scene (pose mode, two selected bones, VIEW_3D), after the add-on's own operators |  | ✅ → ✅ |
| `preferences.set_bone_color_presets` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `scene.cloudrig_ensure_shape_housekeeping_scripts` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `scene.link_object_by_name` | ❌ ERROR | ❌ ERROR | broken in both | standard scene (OBJECT, DOPESHEET_EDITOR) | AttributeError: 'NoneType' object has no attribute 'name' (troubleshooting.py:1596) | ❌ → ❌ |
| `window.restore_deleted_hotkeys` | ✅ OK | ✅ OK |  | standard scene (OBJECT, DOPESHEET_EDITOR) |  | ✅ → ✅ |
| `wm.cloudrig_python_autorun_popup` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: saves .blend or preferences | ⚠️ → ⚠️ |
| `wm.cloudrig_report_bug` | ⚠️ SKIPPED_DANGER | ⚠️ SKIPPED_DANGER |  | standard scene | skipped as dangerous: uses the network or a browser | ⚠️ → ⚠️ |
| `wm.cloudrig_template_script_create` | ⚠️ POLL_FAILED | ⚠️ POLL_FAILED |  | standard scene | poll() did not pass in any mode/area | ⚠️ → ⚠️ |

## Other property values

Every operator that ran ✅ in 5.0 with its default values was run again, in the same mode and editor, with other values of its own properties: each other item of an enum, each bool flipped, up to 2 per operator (nothing that names files, paths or the network). 5.3 ran the same values. 4 runs of 3 operators; all give the same result in both versions.

## Panels and menus

Everything the add-on draws: its panels, menus and headers, and the items it adds to Blender's own menus and headers. Each draw() is called in an area of its editor on the standard scene (panels: after their poll()). Blender hides these errors in the interface: the panel or menu item just disappears and the error is only printed to the console.

| Item | Kind | Editor | 5.0 | 5.3 | Compare | Details |
| --- | --- | --- | --- | --- | --- | --- |
| `CLOUDRIG_MT_collections_quick_select` | Menu | — | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `CLOUDRIG_MT_collections_specials` | Menu | — | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `CLOUDRIG_MT_metarigs` | Menu | — | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_MT_pie_bone_parenting` | Menu | — | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_MT_pie_bone_specials` | Menu | — | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_MT_pie_edit_custom_shape` | Menu | — | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_MT_pie_select_bone` | Menu | — | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_MT_rig_samples` | Menu | — | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_PT_base` | Panel | VIEW_3D | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `CLOUDRIG_PT_collections_filter` | Panel | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `CLOUDRIG_PT_collections_sidebar` | Panel | VIEW_3D | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `CLOUDRIG_PT_hotkeys_panel` | Panel | VIEW_3D | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `CLOUDRIG_PT_rig_component` | Panel | PROPERTIES | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `CLOUDRIG_PT_settings` | Panel | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `DOPESHEET_HT_header:draw_toggle_but` | Header item | DOPESHEET_EDITOR | ✅ OK | ✅ OK |  |  |
| `POSE_MT_pie_bone_constraint_targets` | Menu | — | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `POSE_MT_pie_child_bones` | Menu | — | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `POSE_MT_pie_constrained_bones` | Menu | — | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `POSE_PT_cloudrig_popover` | Panel | VIEW_3D | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `POSE_PT_cloudrig_properties` | Panel | PROPERTIES | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |
| `TOPBAR_MT_edit_armature_add:draw_cloudrig_samples_menu` | Menu item | — | ✅ OK | ✅ OK |  |  |
| `VIEW3D_HT_header:draw_cloudrig_popover` | Header item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_armature_add:draw_cloudrig_metarig_menu` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_cloudrig` | Menu | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_editor_menus:draw_cloudrig_menu` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_mesh_add:draw_menu_entry` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_pose:draw_menu_entry` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_transform_armature:draw_scale_custom_shape_op` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_MT_view:draw_menu` | Menu item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `VIEW3D_PT_overlay:draw_overlay_panel` | Panel item | VIEW_3D | ✅ OK | ✅ OK |  |  |
| `pose.edit_bone_display_props` | Panel | PROPERTIES | ⚠️ POLL_FALSE | ⚠️ POLL_FALSE |  | poll() is False on the standard scene (not shown, not drawn) |

## Other checks (not operators)

| Check | 5.0 | 5.3 | Details |
| --- | --- | --- | --- |
| the generated rig after the pose-mode operators | ✅ OK | ✅ OK |  |

## Why ⚠️

- poll() did not pass in any mode/area: 40
- did nothing with default values (needs a dialog or some state): 16
- skipped as dangerous: 6

## Error texts

**`action.cloudrig_new` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\ui\actions_ui.py", line 46, in execute
    active_setup.action = action
    ^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'action'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`action.cloudrig_new` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\ui\actions_ui.py", line 46, in execute
    active_setup.action = action
    ^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'action' and no __dict__ for setting new attributes
Location: src\harness.py:92
```

**`armature.better_bone_duplicate` in 5.0.1** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s02\config\extensions\user_default\cloudrig\operators\better_bone_extrude.py", line 129, in poll
    cls.poll_message_set("Active Armature must be in edit mode.")
    ^^^^^^^^^^^^^^^^^^^^
AttributeError: type object 'ARMATURE_OT_better_bone_duplicate' has no attribute 'poll_message_set'
```

**`armature.better_bone_duplicate` in 5.3.0** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
    ~~~~~~~~^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s02\config\extensions\user_default\cloudrig\operators\better_bone_extrude.py", line 129, in poll
    cls.poll_message_set("Active Armature must be in edit mode.")
    ^^^^^^^^^^^^^^^^^^^^
AttributeError: type object 'ARMATURE_OT_better_bone_duplicate' has no attribute 'poll_message_set'
```

**`armature.flatten_ik_chain` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\operators\flatten_chain.py", line 61, in execute
    pb_chain = comp.component_pbone_chain
               ^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'component_pbone_chain'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`armature.flatten_ik_chain` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\operators\flatten_chain.py", line 61, in execute
    pb_chain = comp.component_pbone_chain
               ^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'component_pbone_chain'
Location: src\harness.py:92
```

**`armature.jump_to_bone` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s07\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 995, in execute
    bpy.ops.object.mode_set(mode='POSE')
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py", line 109, in __call__
    ret = _op_call(self.idname_py(), kw)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: Converting py args to operator properties: enum "POSE" not found in ('OBJECT', 'EDIT', 'SCULPT', 'VERTEX_PAINT', 'WEIGHT_PAINT', 'TEXTURE_PAINT')
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`armature.jump_to_bone` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s07\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 995, in execute
    bpy.ops.object.mode_set(mode='POSE')
    ~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^
TypeError: Converting py args to operator properties: enum "POSE" not found in ('OBJECT', 'EDIT', 'SCULPT', 'VERTEX_PAINT', 'WEIGHT_PAINT', 'TEXTURE_PAINT')
Location: src\harness.py:92
```

**`object.cloudrig_clear_single_keyframes` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1383, in execute
    action_setup = action_setups[self.action_setup_idx]
                   ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
IndexError: bpy_prop_collection[index]: index 0 out of range, size 0
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.cloudrig_clear_single_keyframes` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1383, in execute
    action_setup = action_setups[self.action_setup_idx]
                   ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
IndexError: bpy_prop_collection[index]: index 0 out of range, size 0
Location: src\harness.py:92
```

**`object.cloudrig_dismiss_warning` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s18\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1611, in execute
    if generator.active_log.operator == 'object.cloudrig_dismiss_warning':
       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'operator'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.cloudrig_dismiss_warning` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s18\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1611, in execute
    if generator.active_log.operator == 'object.cloudrig_dismiss_warning':
       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'operator'
Location: src\harness.py:92
```

**`object.cloudrig_jump_to_action_setup` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\ui\actions_ui.py", line 64, in execute
    self.report({'INFO'}, rpt_('Set active action setup index to {index}.').format(index=i))
                                                                                         ^
UnboundLocalError: cannot access local variable 'i' where it is not associated with a value
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.cloudrig_jump_to_action_setup` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\ui\actions_ui.py", line 64, in execute
    self.report({'INFO'}, rpt_('Set active action setup index to {index}.').format(index=i))
                                                                                         ^
UnboundLocalError: cannot access local variable 'i' where it is not associated with a value
Location: src\harness.py:92
```

**`object.cloudrig_sample_add` in 5.0.1** (ERROR)

```
ent_rig(context, self.sample_name)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 220, in add_sample_to_current_rig
    sample_ob = append_sample(context, sample_name)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 179, in append_sample
    return append_metarig_or_sample(context, sample_name)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 183, in append_metarig_or_sample
    obj = append_obj_from_file(context, get_metarig_blend_path(), full_name)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 150, in append_obj_from_file
    assert new_obj, f"Object `{obj_name}` failed to append from `{blend_path}`."
           ^^^^^^^
AssertionError: Object `Sample_CloudRig_Chain` failed to append from `reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\metarigs\MetaRigs.blend`.
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.cloudrig_sample_add` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 75, in execute
    sample_obj = add_sample_to_current_rig(context, self.sample_name)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 220, in add_sample_to_current_rig
    sample_ob = append_sample(context, sample_name)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 179, in append_sample
    return append_metarig_or_sample(context, sample_name)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 183, in append_metarig_or_sample
    obj = append_obj_from_file(context, get_metarig_blend_path(), full_name)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\__init__.py", line 150, in append_obj_from_file
    assert new_obj, f"Object `{obj_name}` failed to append from `{blend_path}`."
           ^^^^^^^
AssertionError: Object `Sample_CloudRig_Chain` failed to append from `reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\metarigs\MetaRigs.blend`.
Location: src\harness.py:92
```

**`object.cloudrig_set_fcurve_defaults` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1409, in execute
    action_setup = action_setups[self.action_setup_idx]
                   ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
IndexError: bpy_prop_collection[index]: index 0 out of range, size 0
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.cloudrig_set_fcurve_defaults` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1409, in execute
    action_setup = action_setups[self.action_setup_idx]
                   ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
IndexError: bpy_prop_collection[index]: index 0 out of range, size 0
Location: src\harness.py:92
```

**`object.cloudrig_tweak_bone_rest_pose` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s35\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1556, in execute
    ebone = metarig.data.edit_bones.get(self.bone_name)
            ^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'Mesh' object has no attribute 'edit_bones'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.cloudrig_tweak_bone_rest_pose` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s35\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1556, in execute
    ebone = metarig.data.edit_bones.get(self.bone_name)
            ^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'Mesh' object has no attribute 'edit_bones'
Location: src\harness.py:92
```

**`object.property_unset` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s37\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1730, in execute
    rna_path, prop_name = self.rna_path.rsplit(".", 1)
    ^^^^^^^^^^^^^^^^^^^
ValueError: not enough values to unpack (expected 2, got 1)
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`object.property_unset` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s37\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1730, in execute
    rna_path, prop_name = self.rna_path.rsplit(".", 1)
    ^^^^^^^^^^^^^^^^^^^
ValueError: not enough values to unpack (expected 2, got 1)
Location: src\harness.py:92
```

**`pose.assign_selected_custom_shape` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s40\config\extensions\user_default\cloudrig\operators\pie_custom_shapes.py", line 163, in execute
    widget = ensure_widget(self.widget_name, overwrite=False)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s40\config\extensions\user_default\cloudrig\rig_component_features\widgets\widgets.py", line 26, in ensure_widget
    raise ValueError(f"Widget not found: '{wgt_name}'")
ValueError: Widget not found: ''
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.assign_selected_custom_shape` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s40\config\extensions\user_default\cloudrig\operators\pie_custom_shapes.py", line 163, in execute
    widget = ensure_widget(self.widget_name, overwrite=False)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s40\config\extensions\user_default\cloudrig\rig_component_features\widgets\widgets.py", line 26, in ensure_widget
    raise ValueError(f"Widget not found: '{wgt_name}'")
ValueError: Widget not found: ''
Location: src\harness.py:92
```

**`pose.cloudrig_add_child_property_to_ui` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 647, in execute
    if self.err_msg:
       ^^^^^^^^^^^^
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'CLOUDRIG_OT_add_child_property_to_ui' object has no attribute 'err_msg'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_add_child_property_to_ui` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 647, in execute
    if self.err_msg:
       ^^^^^^^^^^^^
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
AttributeError: 'CLOUDRIG_OT_add_child_property_to_ui' object has no attribute 'err_msg'
Location: src\harness.py:92
```

**`pose.cloudrig_add_property_to_ui` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 647, in execute
    if self.err_msg:
       ^^^^^^^^^^^^
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'CLOUDRIG_OT_add_property_to_ui' object has no attribute 'err_msg'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_add_property_to_ui` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 647, in execute
    if self.err_msg:
       ^^^^^^^^^^^^
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
AttributeError: 'CLOUDRIG_OT_add_property_to_ui' object has no attribute 'err_msg'
Location: src\harness.py:92
```

**`pose.cloudrig_bone_set_collection_add` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\bone_set.py", line 471, in execute
    bone_set.collections.add()
    ^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'collections'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_bone_set_collection_add` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\bone_set.py", line 471, in execute
    bone_set.collections.add()
    ^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'collections'
Location: src\harness.py:92
```

**`pose.cloudrig_bone_set_collection_remove` in 5.0.1** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s46\config\extensions\user_default\cloudrig\rig_component_features\bone_set.py", line 487, in poll
    bone_set = component.active_bone_set
               ^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'active_bone_set'
```

**`pose.cloudrig_bone_set_collection_remove` in 5.3.0** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
    ~~~~~~~~^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s46\config\extensions\user_default\cloudrig\rig_component_features\bone_set.py", line 487, in poll
    bone_set = component.active_bone_set
               ^^^^^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'active_bone_set'
```

**`pose.cloudrig_bone_set_collection_reset` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\bone_set.py", line 520, in execute
    component.reset_collections_of_bone_set(component.active_bone_set)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\properties.py", line 390, in reset_collections_of_bone_set
    ui_bone_set = self.ui_bone_sets[bone_set.name]
                                    ^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'name'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_bone_set_collection_reset` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\bone_set.py", line 520, in execute
    component.reset_collections_of_bone_set(component.active_bone_set)
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\properties.py", line 390, in reset_collections_of_bone_set
    ui_bone_set = self.ui_bone_sets[bone_set.name]
                                    ^^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'name'
Location: src\harness.py:92
```

**`pose.cloudrig_edit_property_in_ui` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "blender\blender-5.0.1-windows-x64\5.0\python\Lib\json\decoder.py", line 355, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_edit_property_in_ui` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 782, in execute
    ui_path = json.loads(self.ui_path)
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\__init__.py", line 352, in loads
    return _default_decoder.decode(s)
           ~~~~~~~~~~~~~~~~~~~~~~~^^^
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\decoder.py", line 345, in decode
    obj, end = self.raw_decode(s, idx=_w(s, 0).end())
               ~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\decoder.py", line 363, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Location: src\harness.py:92
```

**`pose.cloudrig_remove_property_from_ui` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "blender\blender-5.0.1-windows-x64\5.0\python\Lib\json\decoder.py", line 355, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_remove_property_from_ui` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 838, in execute
    ui_path = json.loads(self.ui_path)
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\__init__.py", line 352, in loads
    return _default_decoder.decode(s)
           ~~~~~~~~~~~~~~~~~~~~~~~^^^
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\decoder.py", line 345, in decode
    obj, end = self.raw_decode(s, idx=_w(s, 0).end())
               ~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\decoder.py", line 363, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Location: src\harness.py:92
```

**`pose.cloudrig_reorder_collections` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s63m\config\extensions\user_default\cloudrig\generation\cloudrig.py", line 2916, in invoke
    self.collection = rig.data.collections_all.get(self.collection_name)
                      ^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'data'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_reorder_collections` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s63m\config\extensions\user_default\cloudrig\generation\cloudrig.py", line 2916, in invoke
    self.collection = rig.data.collections_all.get(self.collection_name)
                      ^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'data'
Location: src\harness.py:92
```

**`pose.cloudrig_reorder_rows` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "blender\blender-5.0.1-windows-x64\5.0\python\Lib\json\decoder.py", line 355, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_reorder_rows` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\properties_ui.py", line 926, in execute
    ui_path = json.loads(self.ui_path)
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\__init__.py", line 352, in loads
    return _default_decoder.decode(s)
           ~~~~~~~~~~~~~~~~~~~~~~~^^^
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\decoder.py", line 345, in decode
    obj, end = self.raw_decode(s, idx=_w(s, 0).end())
               ~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^
  File "blender\blender-5.3.0-windows-x64\5.3\python\Lib\json\decoder.py", line 363, in raw_decode
    raise JSONDecodeError("Expecting value", s, err.value) from None
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
Location: src\harness.py:92
```

**`pose.cloudrig_set_default_parent` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\parenting.py", line 89, in execute
    clicked_slot = parent_slots[self.parent_idx]
                   ~~~~~~~~~~~~^^^^^^^^^^^^^^^^^
IndexError: bpy_prop_collection[index]: index 0 out of range, size 0
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_set_default_parent` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\rig_component_features\parenting.py", line 89, in execute
    clicked_slot = parent_slots[self.parent_idx]
                   ~~~~~~~~~~~~^^^^^^^^^^^^^^^^^
IndexError: bpy_prop_collection[index]: index 0 out of range, size 0
Location: src\harness.py:92
```

**`pose.cloudrig_snap_bake` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "<string>", line 585, in execute
  File "<string>", line 247, in init
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<string>", line 275, in prop_value
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<string>", line 269, in prop_pbone
ValueError: Bone not found in rig: ``.
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_snap_bake` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "<string>", line 585, in execute
  File "<string>", line 247, in init
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "<string>", line 275, in prop_value
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "<string>", line 269, in prop_pbone
ValueError: Bone not found in rig: ``.
Location: src\harness.py:92
```

**`pose.cloudrig_switch_parent_bake` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "<string>", line 669, in execute
  File "<string>", line 247, in init
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<string>", line 275, in prop_value
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<string>", line 269, in prop_pbone
ValueError: Bone not found in rig: ``.
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_switch_parent_bake` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "<string>", line 669, in execute
  File "<string>", line 247, in init
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "<string>", line 275, in prop_value
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "<string>", line 269, in prop_pbone
ValueError: Bone not found in rig: ``.
Location: src\harness.py:92
```

**`pose.cloudrig_toggle_ikfk_bake` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "<string>", line 742, in execute
  File "<string>", line 247, in init
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<string>", line 275, in prop_value
  File "blender\blender-5.0.1-windows-x64\5.0\scripts\modules\_bpy_types.py", line 1024, in __getattribute__
    return super().__getattribute__(attr)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<string>", line 269, in prop_pbone
ValueError: Bone not found in rig: ``.
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.cloudrig_toggle_ikfk_bake` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "<string>", line 742, in execute
  File "<string>", line 247, in init
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "<string>", line 275, in prop_value
  File "blender\blender-5.3.0-windows-x64\5.3\scripts\modules\_bpy_types.py", line 1108, in __getattribute__
    return super().__getattribute__(attr)
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "<string>", line 269, in prop_pbone
ValueError: Bone not found in rig: ``.
Location: src\harness.py:92
```

**`pose.parent_object_to_selected_bones` in 5.0.1** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s82\config\extensions\user_default\cloudrig\operators\pie_bone_parenting.py", line 334, in poll
    if not get_selected_bone_tuples(context):
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s82\config\extensions\user_default\cloudrig\utils\rig.py", line 108, in get_selected_bone_tuples
    bone_tuples = [(pb.id_data, pb.bone) for pb in context.selected_pose_bones]
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: 'NoneType' object is not iterable
```

**`pose.parent_object_to_selected_bones` in 5.3.0** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
    ~~~~~~~~^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s82\config\extensions\user_default\cloudrig\operators\pie_bone_parenting.py", line 334, in poll
    if not get_selected_bone_tuples(context):
           ~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s82\config\extensions\user_default\cloudrig\utils\rig.py", line 108, in get_selected_bone_tuples
    bone_tuples = [(pb.id_data, pb.bone) for pb in context.selected_pose_bones]
                                                   ^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: 'NoneType' object is not iterable
```

**`pose.scale_custom_shape` in 5.0.1** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s85m\config\extensions\user_default\cloudrig\operators\scale_custom_shape.py", line 38, in poll
    bones = [pb for pb in get_pbones_of_selected(context, whole_ebone=True) if poll_bone(pb)]
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: 'NoneType' object is not iterable
```

**`pose.scale_custom_shape` in 5.3.0** (poll() raised an error and never passed)

```
Error: Python: Traceback (most recent call last):
  File "src\probe.py", line 1193, in search
    cls.poll(bpy.context)
    ~~~~~~~~^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s85m\config\extensions\user_default\cloudrig\operators\scale_custom_shape.py", line 38, in poll
    bones = [pb for pb in get_pbones_of_selected(context, whole_ebone=True) if poll_bone(pb)]
                          ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: 'NoneType' object is not iterable
```

**`pose.select_by_name_search` in 5.0.1** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\operators\pie_bone_selection_ops.py", line 230, in execute
    reveal_and_select_bone(context, bone, extend_selection=self.extend_selection)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\operators\pie_bone_selection_ops.py", line 296, in reveal_and_select_bone
    reveal_bone(bone)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\generation\cloudrig.py", line 375, in reveal_bone
    ensure_visible_bone_collection(bone)
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-recipe-1\config\extensions\user_default\cloudrig\generation\cloudrig.py", line 384, in ensure_visible_bone_collection
    armature = bone.id_data
               ^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'id_data'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`pose.select_by_name_search` in 5.3.0** (ERROR)

```
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\operators\pie_bone_selection_ops.py", line 230, in execute
    reveal_and_select_bone(context, bone, extend_selection=self.extend_selection)
    ~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\operators\pie_bone_selection_ops.py", line 296, in reveal_and_select_bone
    reveal_bone(bone)
    ~~~~~~~~~~~^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\generation\cloudrig.py", line 375, in reveal_bone
    ensure_visible_bone_collection(bone)
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-recipe-1\config\extensions\user_default\cloudrig\generation\cloudrig.py", line 384, in ensure_visible_bone_collection
    armature = bone.id_data
               ^^^^^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'id_data'
Location: src\harness.py:92
```

**`scene.link_object_by_name` in 5.0.1** (ERROR)

```
Error: Couldn't find .
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.0-s95\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1596, in execute
    self.report({'INFO'}, rpt_("Linked {object} to {scene}.").format(object=obj.name, scene=context.scene.name))
                                                                            ^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'name'
Location: blender\blender-5.0.1-windows-x64\5.0\scripts\modules\bpy\ops.py:107
```

**`scene.link_object_by_name` in 5.3.0** (ERROR)

```
Error: Couldn't find .
Error: Python: Traceback (most recent call last):
  File "reports\tmp\canary\cloudrig-20261208-132300\5.3-s95\config\extensions\user_default\cloudrig\generation\troubleshooting.py", line 1596, in execute
    self.report({'INFO'}, rpt_("Linked {object} to {scene}.").format(object=obj.name, scene=context.scene.name))
                                                                            ^^^^^^^^
AttributeError: 'NoneType' object has no attribute 'name'
Location: src\harness.py:92
```


## How it was run

- Standard scene: every operator in its own Blender process (`--background`, fresh config folder), cube selected and active, an annotation and Video Sequencer strips in the scene, modes tried in order until poll() passes: object, edit, sculpt, vertex/weight/texture paint, pose (armature with a bone), Grease Pencil object/edit/draw, 3D view through the camera, Video Sequencer. Default property values. Before that, the operator's own editor is tried (from the add-on's shortcut for it, its name such as `sequencer.*`, or the editor where the add-on draws its button), if poll() passes there.
- Blender runs without network: a proxy nothing listens on (`HTTP(S)_PROXY=127.0.0.1:9`).
- An operator that crashes Blender in `--background` is run again with a window; the report shows the run with a window (some Blender code crashes only without one).
- poll() that raises an error (in an editor area) and never passes counts as an error (POLL_ERROR), not as "not tested": the add-on can't be used there.
- Dangerous operators (files, network, closing Blender, by name and by the operator's code) are not run there.
- An operator whose poll() failed everywhere, or that did nothing, is tried again after the add-on's own operators that worked in 5.0 (same chain in both versions); after "did nothing" the new result counts only if all of those operators worked in that version too.
- A recipe (if any) is a chain of steps in one Blender with a window, written for this add-on.
- Recipe in 5.0.1: 1 Blender start(s), crashed steps: none, 86.9 s.
- Recipe in 5.3.0: 1 Blender start(s), crashed steps: none, 83.5 s.
- Time: 5.0.1 410.3 s, 5.3.0 286.1 s

Made with AddonCanary 0.4.0.
