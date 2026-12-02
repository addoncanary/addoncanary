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
from bpy_extras.io_utils import ExportHelper, ImportHelper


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
    """Creates the state needs_state polls for (like an add-on's "New ..." button that makes the object its other buttons work on)"""
    bl_idname = "canary_selftest.make_state"
    bl_label = "Make State"

    def execute(self, context):
        context.scene["canary_state"] = 1
        return {'FINISHED'}


class CANARY_OT_cancels_without_state(bpy.types.Operator):
    """poll() always passes, but it cancels until make_state ran ("no cutter yet", "no brushstrokes yet")"""
    bl_idname = "canary_selftest.cancels_without_state"
    bl_label = "Cancels Without State"

    def execute(self, context):
        return {'FINISHED'} if context.scene.get("canary_state") == 1 else {'CANCELLED'}


class CANARY_OT_needs_state(bpy.types.Operator):
    """poll() passes only after make_state ran (the add-on's own state)"""
    bl_idname = "canary_selftest.needs_state"
    bl_label = "Needs State"

    @classmethod
    def poll(cls, context):
        return context.scene.get("canary_state") == 1

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_needs_strips(bpy.types.Operator):
    """poll() passes only in a Video Sequencer with an active strip (sequencer scene)"""
    bl_idname = "canary_selftest.needs_strips"
    bl_label = "Needs Strips"

    @classmethod
    def poll(cls, context):
        return (context.area is not None and context.area.type == 'SEQUENCE_EDITOR'
                and context.active_strip is not None)

    def execute(self, context):
        if context.active_strip.type != 'COLOR':
            raise RuntimeError("active strip should be the color strip")
        types = {s.type for s in context.scene.sequence_editor.strips_all}
        missing = {'SCENE', 'COLOR', 'IMAGE', 'SOUND'} - types
        if missing:
            raise RuntimeError(f"standard scene has no strips of type {sorted(missing)}")
        return {'FINISHED'}


class CANARY_OT_old_sequences_api(bpy.types.Operator):
    """Uses SequenceEditor.sequences: works in 4.5, removed in 5.0 (a known regression)"""
    bl_idname = "canary_selftest.old_sequences_api"
    bl_label = "Old Sequences API"

    @classmethod
    def poll(cls, context):
        return context.scene.sequence_editor is not None

    def execute(self, context):
        return {'FINISHED'} if len(context.scene.sequence_editor.sequences) else {'CANCELLED'}


class CANARY_OT_poll_old_api(bpy.types.Operator):
    """poll() uses SequenceEditor.sequences: passes in 4.5, raises in 5.0+ (like a sequencer add-on's
    `return context.sequences`)"""
    bl_idname = "canary_selftest.poll_old_api"
    bl_label = "Poll Old API"

    @classmethod
    def poll(cls, context):
        ed = context.scene.sequence_editor
        return ed is not None and len(ed.sequences) > 0

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_needs_annotation(bpy.types.Operator):
    """poll() passes only when the scene has an annotation with a stroke"""
    bl_idname = "canary_selftest.needs_annotation"
    bl_label = "Needs Annotation"

    @classmethod
    def poll(cls, context):
        # the scene property is "grease_pencil" up to 4.5 and "annotation" since 5.0
        notes = getattr(context.scene, "annotation", None) or getattr(context.scene, "grease_pencil", None)
        return bool(notes and notes.layers and notes.layers[0].frames
                    and notes.layers[0].frames[0].strokes)

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_seq_shortcut(bpy.types.Operator):
    """poll() passes everywhere, but it only works in the Video Sequencer: its shortcut is in the
    Sequencer keymap (like a sequencer add-on whose operators call sequencer.* operators)"""
    bl_idname = "canary_selftest.seq_shortcut"
    bl_label = "Sequencer Shortcut"

    def execute(self, context):
        if context.area is None or context.area.type != 'SEQUENCE_EDITOR':
            raise RuntimeError("sequencer.select_all.poll() failed, context is incorrect")
        return {'FINISHED'}


class CANARY_PT_panel(bpy.types.Panel):
    """A panel that draws fine in both versions"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Canary"
    bl_label = "Canary"

    @classmethod
    def poll(cls, context):
        return context.object is not None

    def draw(self, context):
        col = self.layout.column(align=True)
        col.prop(context.object, "name")
        col.operator("canary_selftest.ok", icon='CHECKMARK')


def draw_strip_count(self, context):
    """Added to the sequencer header: SequenceEditor.sequences, removed in 5.0 (the header item vanishes)"""
    ed = context.scene.sequence_editor
    if ed:
        self.layout.label(text=f"{len(ed.sequences)} strips")


class CANARY_OT_import_image(bpy.types.Operator, ImportHelper):
    """Reads an image file: runs with our test file; without a file it fails"""
    bl_idname = "canary_selftest.import_image"
    bl_label = "Import Image"
    filter_glob: bpy.props.StringProperty(default="*.png;*.jpg", options={'HIDDEN'})

    def execute(self, context):
        img = bpy.data.images.load(self.filepath)   # RuntimeError for an empty or missing file
        if img.size[0] == 0:
            raise RuntimeError("canary_selftest: image has no pixels")
        return {'FINISHED'}


class CANARY_OT_write_png(bpy.types.Operator, ExportHelper):
    """Writes a file through a save dialog (ExportHelper): must be found and not run"""
    bl_idname = "canary_selftest.write_png"
    bl_label = "Write PNG"
    filename_ext = ".png"

    def execute(self, context):
        img = bpy.data.images.new("CanaryWritten", 4, 4)
        img.filepath_raw = self.filepath
        img.file_format = 'PNG'
        img.save()
        return {'FINISHED'}


def _canary_render_frames():
    """An add-on helper that renders an animation (writes frames): the operator calling it is dangerous."""
    bpy.ops.render.render(animation=True)


class _CanaryRenderJob:
    """An add-on class that renders when started (like a render queue)."""
    def start(self):
        bpy.ops.render.render(animation=True)


class CANARY_OT_renders_via_helper(bpy.types.Operator):
    """Renders through an add-on function: must be found and not run"""
    bl_idname = "canary_selftest.renders_via_helper"
    bl_label = "Renders Via Helper"

    def execute(self, context):
        _canary_render_frames()
        return {'FINISHED'}


class CANARY_OT_renders_via_class(bpy.types.Operator):
    """Renders through an add-on class: must be found and not run"""
    bl_idname = "canary_selftest.renders_via_class"
    bl_label = "Renders Via Class"

    def execute(self, context):
        _CanaryRenderJob().start()
        return {'FINISHED'}


class CANARY_OT_node_sockets(bpy.types.Operator):
    """Reads node sockets (`socket.name`): not the network, must not be marked dangerous"""
    bl_idname = "canary_selftest.node_sockets"
    bl_label = "Node Sockets"

    def execute(self, context):
        tree = bpy.data.node_groups.new("CanarySockets", 'GeometryNodeTree')
        tree.interface.new_socket("Out", in_out='OUTPUT', socket_type='NodeSocketFloat')
        names = [socket.name for socket in tree.interface.items_tree]
        bpy.data.node_groups.remove(tree)
        return {'FINISHED'} if names == ["Out"] else {'CANCELLED'}


class CANARY_OT_needs_only_images(bpy.types.Operator):
    """poll() passes only when every selected strip is an image (like a slideshow add-on)"""
    bl_idname = "canary_selftest.needs_only_images"
    bl_label = "Needs Only Images Selected"

    @classmethod
    def poll(cls, context):
        sel = getattr(context, "selected_strips", None)
        return bool(sel) and all(s.type == 'IMAGE' for s in sel)

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_needs_marker(bpy.types.Operator):
    """poll() needs exactly one selected timeline marker (like "snap the marker to the playhead")"""
    bl_idname = "canary_selftest.needs_marker"
    bl_label = "Needs One Selected Marker"

    @classmethod
    def poll(cls, context):
        return sum(m.select for m in context.scene.timeline_markers) == 1

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_mouse_strip(bpy.types.Operator):
    """invoke() only: acts on the strip under the mouse, like "select/cut the strip under the mouse"."""
    bl_idname = "canary_selftest.mouse_strip"
    bl_label = "Strip Under Mouse"

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == 'SEQUENCE_EDITOR'

    def invoke(self, context, event):
        region = context.region
        x, y = event.mouse_region_x, event.mouse_region_y
        if region is None or not (0 <= x < region.width and 0 <= y < region.height):
            return {'CANCELLED'}
        frame, channel = region.view2d.region_to_view(x, y)
        ed = context.scene.sequence_editor
        hit = [s for s in ed.strips_all if s.channel == int(channel)
               and s.frame_final_start <= frame < s.frame_final_end]
        if not hit:
            return {'CANCELLED'}
        hit[0].select = True
        return {'FINISHED'}


class CANARY_OT_modal_esc(bpy.types.Operator):
    """Modal: follows the mouse, ends on Esc (fails if it never saw the mouse move)."""
    bl_idname = "canary_selftest.modal_esc"
    bl_label = "Modal Until Esc"

    def invoke(self, context, event):
        self.moves = 0
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            self.moves += 1
        elif event.type == 'ESC':
            if not self.moves:
                raise RuntimeError("Esc before any mouse move")
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


class CANARY_OT_modal_broken(bpy.types.Operator):
    """Modal whose modal() fails on the first mouse move (Blender only prints that error)."""
    bl_idname = "canary_selftest.modal_broken"
    bl_label = "Modal Broken"

    def invoke(self, context, event):
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            return context.scene.sequence_editor.no_such_attribute
        return {'RUNNING_MODAL'}


class CANARY_OT_refuses(bpy.types.Operator):
    """Reports an error itself and cancels (a refusal, not a breakage)."""
    bl_idname = "canary_selftest.refuses"
    bl_label = "Refuses"

    def execute(self, context):
        self.report({'ERROR'}, "Nothing to work on")
        return {'CANCELLED'}


class CANARY_OT_bad_init(bpy.types.Operator):
    """Old-style __init__ without *args: Blender 4.4+ raises TypeError, with no traceback in the report."""
    bl_idname = "canary_selftest.bad_init"
    bl_label = "Bad Init"

    def __init__(self):
        pass

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_two_objects(bpy.types.Operator):
    """Copies from the active object to the other selected ones: does nothing with one object."""
    bl_idname = "canary_selftest.two_objects"
    bl_label = "Two Objects"

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and context.active_object is not None

    def execute(self, context):
        others = [o for o in context.selected_objects if o != context.active_object]
        if not others:
            self.report({'WARNING'}, "Select at least two objects")
            return {'CANCELLED'}
        for o in others:
            o.location.z = context.active_object.location.z
        return {'FINISHED'}


class CANARY_OT_two_bones(bpy.types.Operator):
    """Pose mode, the active bone and one more selected (like "copy to selected bones")."""
    bl_idname = "canary_selftest.two_bones"
    bl_label = "Two Bones"

    @classmethod
    def poll(cls, context):
        bones = context.selected_pose_bones or []
        return context.mode == 'POSE' and len(bones) == 2 and context.active_pose_bone in bones

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_curve_edit(bpy.types.Operator):
    """A curve in edit mode with selected Bezier points."""
    bl_idname = "canary_selftest.curve_edit"
    bl_label = "Curve Edit"

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        return ob is not None and ob.type == 'CURVE' and context.mode == 'EDIT_CURVE'

    def execute(self, context):
        ob = context.active_object
        ob.update_from_editmode()
        n = sum(p.select_control_point for sp in ob.data.splines for p in sp.bezier_points)
        return {'FINISHED'} if n else {'CANCELLED'}


class CANARY_OT_edit_cancels(bpy.types.Operator):
    """Any edit mode; on a mesh it does nothing, on a curve it would fail: must not be judged on a curve."""
    bl_idname = "canary_selftest.edit_cancels"
    bl_label = "Edit Cancels"

    @classmethod
    def poll(cls, context):
        return context.mode in ('EDIT_MESH', 'EDIT_CURVE')

    def execute(self, context):
        if context.active_object.type != 'MESH':
            return context.active_object.data.no_such_attribute
        return {'CANCELLED'}


class CANARY_OT_one_face(bpy.types.Operator):
    """Works on exactly one selected face (like "wrap UVs from this face"): does nothing on the cube with
    everything selected."""
    bl_idname = "canary_selftest.one_face"
    bl_label = "One Face"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        import bmesh
        bm = bmesh.from_edit_mesh(context.active_object.data)
        if sum(f.select for f in bm.faces) != 1 or not bm.loops.layers.uv:
            self.report({'WARNING'}, "Select only one face")
            return {'CANCELLED'}
        return {'FINISHED'}


class CANARY_OT_needs_saved_file(bpy.types.Operator):
    """Its poll() wants a saved .blend (files go next to it)."""
    bl_idname = "canary_selftest.needs_saved_file"
    bl_label = "Needs Saved File"

    @classmethod
    def poll(cls, context):
        return bool(bpy.data.filepath)

    def execute(self, context):
        return {'FINISHED'} if bpy.data.filepath.endswith("canary_scene.blend") else {'CANCELLED'}


class CANARY_OT_refuses_unsaved(bpy.types.Operator):
    """Refuses until the file is saved ("Save your file first")."""
    bl_idname = "canary_selftest.refuses_unsaved"
    bl_label = "Save First"

    def execute(self, context):
        if not bpy.data.is_saved:
            self.report({'WARNING'}, "Save your file first")
            return {'CANCELLED'}
        return {'FINISHED'}


class CANARY_PG_sync(bpy.types.PropertyGroup):
    """The add-on's settings, empty until the user picks them (like "master scene" of a sync tool)."""
    master_scene: bpy.props.PointerProperty(type=bpy.types.Scene)
    target_object: bpy.props.PointerProperty(type=bpy.types.Object)
    unused_scene: bpy.props.PointerProperty(type=bpy.types.Scene)


class CANARY_OT_needs_master_scene(bpy.types.Operator):
    """Its poll() wants the add-on's master scene picked."""
    bl_idname = "canary_selftest.needs_master_scene"
    bl_label = "Needs Master Scene"

    @classmethod
    def poll(cls, context):
        return context.window_manager.canary_sync.master_scene is not None

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_needs_target(bpy.types.Operator):
    """Does nothing until the add-on's target object is picked."""
    bl_idname = "canary_selftest.needs_target"
    bl_label = "Needs Target"

    def execute(self, context):
        target = context.window_manager.canary_sync.target_object
        if target is None:
            self.report({'WARNING'}, "Pick a target object first")
            return {'CANCELLED'}
        return {'FINISHED'}


class CANARY_OT_make_object(bpy.types.Operator):
    """Makes its own object and leaves it active (like "add a camera rig")."""
    bl_idname = "canary_selftest.make_object"
    bl_label = "Make Object"

    def execute(self, context):
        ob = bpy.data.objects.new("MadeByAddon", None)
        context.scene.collection.objects.link(ob)
        context.view_layer.objects.active = ob
        return {'FINISHED'}


class CANARY_OT_needs_made_object(bpy.types.Operator):
    """Works only on the add-on's own object, when it is active."""
    bl_idname = "canary_selftest.needs_made_object"
    bl_label = "Needs Made Object"

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        return ob is not None and ob.name.startswith("MadeByAddon")

    def execute(self, context):
        return {'FINISHED'}


class CANARY_OT_never_runs(bpy.types.Operator):
    """poll() never passes, so no run reaches this code: only the code scan (src/codescan.py) finds the
    removed name in it. The first use is handled by the add-on (hasattr), the second is not."""
    bl_idname = "canary_selftest.never_runs"
    bl_label = "Never Runs"

    @classmethod
    def poll(cls, context):
        return False

    def execute(self, context):
        strips = context.strips if hasattr(context, "strips") else context.sequences
        for s in context.selected_sequences:
            s.select = False
        return {'FINISHED'} if strips else {'CANCELLED'}


class CANARY_OT_value_breaks(bpy.types.Operator):
    """Works with its default values in both versions; with source='STRIPS' it reads SequenceEditor.sequences
    (removed in 5.0): only a run with that value finds it (--variants)."""
    bl_idname = "canary_selftest.value_breaks"
    bl_label = "Value Breaks"

    source: bpy.props.EnumProperty(items=[('NONE', "None", ""), ('STRIPS', "Strips", "")], default='NONE')
    twice: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        if self.source == 'STRIPS':
            ed = context.scene.sequence_editor
            return {'FINISHED'} if ed is None or len(ed.sequences) >= 0 else {'CANCELLED'}
        return {'FINISHED'}


classes = (CANARY_OT_ok, CANARY_OT_fail, CANARY_OT_handler_error, CANARY_OT_hang,
           CANARY_OT_crash, CANARY_OT_dialog, CANARY_OT_needs_mesh, CANARY_OT_writes_file,
           CANARY_OT_needs_gp_edit, CANARY_OT_needs_camera_view, CANARY_OT_make_state, CANARY_OT_needs_state, CANARY_OT_cancels_without_state,
           CANARY_OT_needs_strips, CANARY_OT_old_sequences_api, CANARY_OT_poll_old_api, CANARY_OT_needs_annotation,
           CANARY_OT_seq_shortcut, CANARY_OT_import_image, CANARY_OT_write_png, CANARY_OT_renders_via_helper,
           CANARY_OT_renders_via_class, CANARY_OT_node_sockets, CANARY_OT_needs_only_images,
           CANARY_OT_needs_marker, CANARY_OT_mouse_strip, CANARY_OT_modal_esc, CANARY_OT_modal_broken,
           CANARY_OT_refuses, CANARY_OT_bad_init,
           CANARY_OT_two_objects, CANARY_OT_two_bones, CANARY_OT_curve_edit,
           CANARY_OT_edit_cancels, CANARY_OT_one_face, CANARY_OT_needs_saved_file, CANARY_OT_refuses_unsaved,
           CANARY_OT_make_object, CANARY_OT_needs_made_object, CANARY_OT_never_runs, CANARY_OT_value_breaks, CANARY_PT_panel,
           CANARY_PG_sync, CANARY_OT_needs_master_scene, CANARY_OT_needs_target)
_keymaps = []


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.canary_sync = bpy.props.PointerProperty(type=CANARY_PG_sync)
    bpy.types.SEQUENCER_HT_header.append(draw_strip_count)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        km = kc.keymaps.new(name="Sequencer", space_type='SEQUENCE_EDITOR')
        _keymaps.append((km, km.keymap_items.new("canary_selftest.seq_shortcut", 'F5', 'PRESS', ctrl=True, shift=True)))


def unregister():
    if _broken_handler in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_broken_handler)
    for km, kmi in _keymaps:
        km.keymap_items.remove(kmi)
    _keymaps.clear()
    bpy.types.SEQUENCER_HT_header.remove(draw_strip_count)
    del bpy.types.WindowManager.canary_sync
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
