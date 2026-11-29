"""AddonCanary self-test add-on: each operator breaks Blender in one known way.

Used to prove the runner catches every kind of failure. Legacy add-on (a single .py file
with add-on info), so it also exercises the non-extension install path. Never install it for real use:
canary_selftest.crash really crashes Blender and canary_selftest.hang never returns.
"""
bl_info = {
    "name": "AddonCanary self-test",
    "author": "AddonCanary",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "category": "Development",
}

import bpy


class CANARY_OT_ok(bpy.types.Operator):
    """Does nothing and succeeds"""
    bl_idname = "canary_selftest.ok"
    bl_label = "OK"

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_fail(bpy.types.Operator):
    """Raises a Python exception (kind 1: operator error)"""
    bl_idname = "canary_selftest.fail"
    bl_label = "Fail"

    def execute(self, context):
        return {'FINISHED'} if context.scene.no_such_attribute else {'CANCELLED'}


def _broken_handler(scene, depsgraph=None):
    raise RuntimeError("canary_selftest: error inside frame_change_post handler")


class CANARY_OT_handler_error(bpy.types.Operator):
    """Succeeds, but a handler it installs raises (kind 2: only visible in the console)"""
    bl_idname = "canary_selftest.handler_error"
    bl_label = "Handler Error"

    def execute(self, context):
        if _broken_handler not in bpy.app.handlers.frame_change_post:
            bpy.app.handlers.frame_change_post.append(_broken_handler)
        context.scene.frame_set(context.scene.frame_current + 1)
        return {'FINISHED'}


class CANARY_OT_hang(bpy.types.Operator):
    """Never returns (must be stopped by the time limit)"""
    bl_idname = "canary_selftest.hang"
    bl_label = "Hang"

    def execute(self, context):
        while True:
            pass


class CANARY_OT_crash(bpy.types.Operator):
    """Segmentation fault in C code (kind 3: Blender process crashes)"""
    bl_idname = "canary_selftest.crash"
    bl_label = "Crash"

    def execute(self, context):
        # ctypes.string_at(0) is not enough on Windows: ctypes turns it into OSError.
        import faulthandler
        faulthandler._sigsegv()
        return {'FINISHED'}


class CANARY_OT_dialog(bpy.types.Operator):
    """invoke() only: needs the user, cannot be run with EXEC_DEFAULT"""
    bl_idname = "canary_selftest.dialog"
    bl_label = "Dialog"

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)


class CANARY_OT_needs_mesh(bpy.types.Operator):
    """poll() passes only with an active mesh in Edit Mode"""
    bl_idname = "canary_selftest.needs_mesh"
    bl_label = "Needs Edit Mesh"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_writes_file(bpy.types.Operator):
    """Writes a file (must be found by the danger check and not run on the standard scene)"""
    bl_idname = "canary_selftest.writes_file"
    bl_label = "Writes File"

    def execute(self, context):
        import os
        with open(os.path.join(bpy.app.tempdir, "canary_selftest.txt"), "w") as f:
            f.write("written")
        return {'FINISHED'}


class CANARY_OT_needs_gp_edit(bpy.types.Operator):
    """poll() passes only in Grease Pencil edit mode (Grease Pencil scene)"""
    bl_idname = "canary_selftest.needs_gp_edit"
    bl_label = "Needs GP Edit"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_GREASE_PENCIL'

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_needs_camera_view(bpy.types.Operator):
    """poll() passes only in a 3D view that looks through the camera (camera scene)"""
    bl_idname = "canary_selftest.needs_camera_view"
    bl_label = "Needs Camera View"

    @classmethod
    def poll(cls, context):
        return (context.area is not None and context.area.type == 'VIEW_3D'
                and context.space_data.region_3d.view_perspective == 'CAMERA')

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_make_state(bpy.types.Operator):
    """Creates the state needs_state polls for (like "New Brushstrokes" in Brushstroke Tools)"""
    bl_idname = "canary_selftest.make_state"
    bl_label = "Make State"

    def execute(self, context):
        context.scene["canary_state"] = 1
        return {'FINISHED'}


class CANARY_OT_needs_state(bpy.types.Operator):
    """poll() passes only after make_state ran (the add-on's own state)"""
    bl_idname = "canary_selftest.needs_state"
    bl_label = "Needs State"

    @classmethod
    def poll(cls, context):
        return context.scene.get("canary_state") == 1

    def execute(self, context):
        return {'FINISHED'}


classes = (CANARY_OT_ok, CANARY_OT_fail, CANARY_OT_handler_error, CANARY_OT_hang,
           CANARY_OT_crash, CANARY_OT_dialog, CANARY_OT_needs_mesh, CANARY_OT_writes_file,
           CANARY_OT_needs_gp_edit, CANARY_OT_needs_camera_view, CANARY_OT_make_state, CANARY_OT_needs_state)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    if _broken_handler in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_broken_handler)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
