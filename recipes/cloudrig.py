"""Recipe: CloudRig (a metarig, a generated rig, then the operators that need a rig).

The standard scene has no CloudRig rig, so 76 of its 99 operators fail poll() there. This chain
adds the add-on's own Cloud Human metarig, generates the rig from it and runs the operators on
the metarig (object / edit mode) and on the generated rig (pose mode, bones selected).
The file name is the extension id from blender_manifest.toml.
"""
import bpy

from chain import Check, Prep, Test

GUI = True
SETTLE = 1.0

METARIG = "META-Cloud_Human"


# --- helpers ----------------------------------------------------------------
def view3d_override(ctx):
    win = ctx.win
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            return {"window": win, "screen": win.screen, "area": area, "region": area.regions[-1]}
    return {"window": win}


def set_mode(ctx, obj, mode):
    with bpy.context.temp_override(**view3d_override(ctx)):
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        obj.hide_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        if obj.mode != mode:
            bpy.ops.object.mode_set(mode=mode)


def metarig(ctx):
    return bpy.data.objects.get(ctx.data.get("metarig", ""))


def rig(ctx):
    return bpy.data.objects.get(ctx.data.get("rig", ""))


def have_rig(ctx):
    return rig(ctx) is not None


# --- steps ------------------------------------------------------------------
def after_add(ctx):
    metas = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    ctx.data["metarig"] = metas[-1].name if metas else ""
    return {"armatures": [o.name for o in metas], "metarig": ctx.data["metarig"]}


def to_object_mode(ctx):
    meta = metarig(ctx)
    if meta:
        set_mode(ctx, meta, 'OBJECT')


def after_generate(ctx):
    meta = metarig(ctx)
    target = meta.cloudrig.generator.target_rig if meta else None
    ctx.data["rig"] = target.name if target else ""
    return {"target_rig": ctx.data["rig"], "objects": [o.name for o in bpy.data.objects]}


def rig_pose_mode(ctx):
    obj = rig(ctx)
    if not obj:
        return {"rig": None}
    set_mode(ctx, obj, 'POSE')
    bones = list(obj.pose.bones)
    for b in bones:
        b.select = False
    picked = [b for b in bones if b.name.startswith(("FK-", "IK-", "FK", "IK"))][:2] or bones[:2]
    for b in picked:
        b.select = True
    if picked:
        obj.data.bones.active = picked[0].bone
    return {"rig": obj.name, "bones": len(bones), "selected": [b.name for b in picked]}


def rig_object_mode(ctx):
    obj = rig(ctx)
    if obj:
        set_mode(ctx, obj, 'OBJECT')


def metarig_edit_mode(ctx):
    meta = metarig(ctx)
    if meta:
        set_mode(ctx, meta, 'EDIT')


def metarig_pose_mode(ctx):
    meta = metarig(ctx)
    if meta:
        set_mode(ctx, meta, 'POSE')
        bones = list(meta.pose.bones)
        for b in bones:
            b.select = False
        for b in bones[:2]:
            b.select = True
        if bones:
            meta.data.bones.active = bones[0].bone


def generate_again(ctx):
    """Generating a second time over the existing rig (the add-on says re-doing crashed once)."""
    meta = metarig(ctx)
    if meta:
        set_mode(ctx, meta, 'OBJECT')


def bake_range(ctx):
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 6


def rig_state(ctx):
    obj = rig(ctx)
    return {"rig": obj.name if obj else None, "mode": obj.mode if obj else None,
            "actions": [a.name for a in bpy.data.actions][:10]}


POSE = "VIEW_3D"

STEPS = [
    Test("metarig_add", "object.cloudrig_metarig_add", area="VIEW_3D", props={"metarig_name": METARIG},
         after=after_add),
    Prep("object_mode", to_object_mode),
    Test("generate", "pose.cloudrig_generate", area="VIEW_3D", settle=3.0, after=after_generate),
    Prep("pose_mode", rig_pose_mode),
    # operators on the generated rig in pose mode
    Test("select_parent_bone", "pose.cloudrig_select_parent_bone", area=POSE, when=have_rig),
    Test("select_by_name_search", "pose.select_by_name_search", area=POSE, when=have_rig),
    Test("armature_reset", "pose.armature_reset", area=POSE, when=have_rig),
    Test("keyframe_all_settings", "pose.cloudrig_keyframe_all_settings", area=POSE, when=have_rig),
    Test("lock_ik_axes", "pose.cloudrig_lock_ik_axes", area=POSE, when=have_rig),
    Test("troubleshoot_rotationmode", "pose.cloudrig_troubleshoot_rotationmode", area=POSE, when=have_rig),
    Test("collection_add", "pose.cloudrig_collection_add", area=POSE, when=have_rig),
    Test("collection_assign", "pose.cloudrig_collection_assign", area=POSE, when=have_rig),
    Test("collection_select", "pose.cloudrig_collection_select", area=POSE, when=have_rig),
    Test("collection_clipboard_copy", "pose.cloudrig_collection_clipboard_copy", area=POSE, when=have_rig),
    Test("collection_clipboard_paste", "pose.cloudrig_collection_clipboard_paste", area=POSE, when=have_rig),
    Test("collections_reveal_all", "pose.cloudrig_collections_reveal_all", area=POSE, when=have_rig),
    Test("collection_delete", "pose.cloudrig_collection_delete", area=POSE, when=have_rig),
    Test("reorder_collections", "pose.cloudrig_reorder_collections", area=POSE, when=have_rig),
    Test("bone_set_collection_add", "pose.cloudrig_bone_set_collection_add", area=POSE, when=have_rig),
    Test("bone_set_collection_reset", "pose.cloudrig_bone_set_collection_reset", area=POSE, when=have_rig),
    Test("bone_set_collection_remove", "pose.cloudrig_bone_set_collection_remove", area=POSE, when=have_rig),
    Test("set_default_parent", "pose.cloudrig_set_default_parent", area=POSE, when=have_rig),
    Test("edit_widget", "pose.edit_widget_of_selected_bones", area=POSE, when=have_rig),
    Test("duplicate_edit_widget", "pose.duplicate_and_edit_widget_of_selected_bones", area=POSE, when=have_rig),
    Test("reload_shapes", "pose.reload_selected_shapes", area=POSE, when=have_rig),
    Test("assign_custom_shape", "pose.assign_selected_custom_shape", area=POSE, when=have_rig),
    Test("unassign_custom_shape", "pose.unassign_custom_shape", area=POSE, when=have_rig),
    Test("parent_object_to_bones", "pose.parent_object_to_selected_bones", area=POSE, when=have_rig),
    Test("scale_custom_shape", "pose.scale_custom_shape", area=POSE, when=have_rig),
    Test("snap_bake", "pose.cloudrig_snap_bake", area=POSE, when=have_rig, before=bake_range),
    Test("switch_parent_bake", "pose.cloudrig_switch_parent_bake", area=POSE, when=have_rig),
    Test("toggle_ikfk_bake", "pose.cloudrig_toggle_ikfk_bake", area=POSE, when=have_rig),
    Test("flatten_ik_chain", "armature.flatten_ik_chain", area=POSE, when=have_rig),
    Test("jump_to_bone", "armature.jump_to_bone", area=POSE, when=have_rig),
    Test("bone_collections_popup", "armature.bone_collections_popup", area=POSE, when=have_rig),
    Test("toggle_action_constraints", "armature.toggle_action_constraints", area=POSE, when=have_rig),
    Test("rename_bone", "object.cloudrig_rename_bone", area=POSE, when=have_rig),
    Test("rename_bone_coll", "object.cloudrig_rename_bone_coll", area=POSE, when=have_rig),
    Test("rename_object", "object.cloudrig_rename_object", area=POSE, when=have_rig),
    Test("copy_bone_collections", "object.cloudrig_copy_bone_collections", area=POSE, when=have_rig),
    Test("delete_bone_collection", "object.cloudrig_delete_bone_collection", area=POSE, when=have_rig),
    Test("cleanup_properties", "object.cloudrig_cleanup_properties", area=POSE, when=have_rig),
    Test("clear_single_keyframes", "object.cloudrig_clear_single_keyframes", area=POSE, when=have_rig),
    Test("set_fcurve_defaults", "object.cloudrig_set_fcurve_defaults", area=POSE, when=have_rig),
    Test("tweak_bone_rest_pose", "object.cloudrig_tweak_bone_rest_pose", area=POSE, when=have_rig),
    Test("jump_to_action_setup", "object.cloudrig_jump_to_action_setup", area=POSE, when=have_rig),
    Test("action_new", "action.cloudrig_new", area="DOPESHEET_EDITOR", when=have_rig),
    Test("edit_action_setup_popup", "object.cloudrig_edit_action_setup_popup", area=POSE, when=have_rig),
    Test("merge_actions", "object.cloudrig_merge_actions_of_action_setups", area=POSE, when=have_rig),
    Test("split_action_slot", "object.cloudrig_split_action_slot", area=POSE, when=have_rig),
    Test("swap_bone_shape", "object.cloudrig_swap_bone_shape", area=POSE, when=have_rig),
    Test("unlink_widget", "object.cloudrig_unlink_widget", area=POSE, when=have_rig),
    Test("create_bone_collections_ui", "armature.cloudrig_create_bone_collections_ui", area=POSE, when=have_rig),
    Test("add_property_to_ui", "pose.cloudrig_add_property_to_ui", area=POSE, when=have_rig),
    Test("add_child_property_to_ui", "pose.cloudrig_add_child_property_to_ui", area=POSE, when=have_rig),
    Test("edit_property_in_ui", "pose.cloudrig_edit_property_in_ui", area=POSE, when=have_rig),
    Test("remove_property_from_ui", "pose.cloudrig_remove_property_from_ui", area=POSE, when=have_rig),
    Test("reorder_rows", "pose.cloudrig_reorder_rows", area=POSE, when=have_rig),
    Test("set_bone_color_name_preset", "armature.set_cloudrig_color_name_preset", area=POSE, when=have_rig),
    Test("post_process_new_bones", "armature.post_process_new_bones", area=POSE, when=have_rig),
    Test("symmetrize_rigging", "pose.symmetrize_rigging", area=POSE, when=have_rig),
    Check("rig_state", rig_state, label="the generated rig after the pose-mode operators"),
    # operators that need the metarig
    Prep("metarig_pose", metarig_pose_mode),
    Test("assign_component_type", "pose.cloudrig_assign_component_type", area=POSE),
    Test("copy_component", "pose.cloudrig_copy_component", area=POSE),
    Test("reorder_component", "pose.cloudrig_reorder_component", area=POSE),
    Test("symmetrize_components", "pose.cloudrig_symmetrize_components", area=POSE),
    Test("remove_component_type", "pose.cloudrig_remove_component_type", area=POSE),
    Prep("metarig_object", to_object_mode),
    Test("push_to_metarig", "object.cloudrig_push_to_metarig", area=POSE),
    Test("metarig_toggle", "object.cloudrig_metarig_toggle", area=POSE),
    Test("reparent_metarig_children", "object.cloudrig_reparent_metarig_children", area=POSE),
    Test("set_param", "object.cloudrig_set_param", area=POSE),
    Prep("metarig_edit", metarig_edit_mode),
    Test("return_to_pose_mode", "mesh.return_to_pose_mode", area=POSE),
    Test("better_bone_extrude", "armature.better_bone_extrude", area=POSE),
    Test("better_bone_duplicate", "armature.better_bone_duplicate", area=POSE),
    Test("sample_add", "object.cloudrig_sample_add", area=POSE, props={"sample_name": "Sample_CloudRig_Chain"}),
]
