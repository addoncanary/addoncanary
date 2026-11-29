"""Recipe: Storypencil - Storyboard Tools (its whole workflow as a chain of steps, see src/chain.py).

The file name is the extension id from blender_manifest.toml, so addoncanary.py finds it by itself.
Runs with a real window from the 2D Animation template: windows, workspaces and the deferred strip
move that crashes 5.3 only exist there.
"""
import math
import os
import struct
import wave

import bpy

from chain import Check, Prep, Test

GUI = True
TEMPLATE = "2D_Animation"
SETTLE = 1.5


# --- helpers ----------------------------------------------------------------
def window_id(ctx, win):
    return ctx.addon("synchro").window_id(win)


def edit_scene(ctx):
    return ctx.data.get("edit") or ctx.win.scene


def strips(scene):
    se = scene.sequence_editor
    return [(s.name, s.type, s.frame_final_start, s.frame_final_end) for s in se.strips_all] if se else []


def duration(scene):
    return getattr(scene, "storypencil_scene_duration", 48) or 48


def second_window(ctx):
    return next((w for w in bpy.context.window_manager.windows if w != ctx.win), None)


def back_to_edit(ctx):
    """Return the main window to the edit scene and the sequencer workspace."""
    win, edit = ctx.win, edit_scene(ctx)
    if win.scene != edit:
        win.scene = edit
        win.workspace = edit.storypencil_main_workspace or win.workspace
        yield 1.0
    return {"scene": win.scene.name, "workspace": win.workspace.name}


def cursor_on_first_strip(ctx):
    edit = edit_scene(ctx)
    edit.frame_current = edit.frame_start + 1


# --- steps ------------------------------------------------------------------
def manual_setup(ctx):
    """What storypencil.setup leaves behind, built without sequencer.scene_strip_add
    (the call that crashes Blender 5.3). Used only after setup has crashed."""
    win = ctx.win
    base = win.scene
    if "Video Editing" not in bpy.data.workspaces:
        tpl = os.path.join(list(bpy.utils.app_template_paths())[-1], "Video_Editing", "startup.blend")
        with bpy.context.temp_override(window=win, screen=win.screen):
            bpy.ops.workspace.append_activate(idname="Video Editing", filepath=tpl)
        yield 0.5
    shot = base.copy()
    shot.name = "Scene"
    shot.frame_end = shot.frame_start + duration(base) - 1
    edit = bpy.data.scenes.new("Edit")
    base.name = "Base"
    edit.storypencil_main_workspace = bpy.data.workspaces["Video Editing"]
    edit.storypencil_main_scene = edit
    edit.storypencil_base_scene = base
    edit.storypencil_edit_workspace = bpy.data.workspaces["2D Animation"]
    edit.sequence_editor_create()
    edit.sequence_editor.strips.new_scene(name="Scene", scene=shot, channel=1, frame_start=edit.frame_start)
    win.scene = edit
    win.workspace = bpy.data.workspaces["Video Editing"]
    yield 1.0
    return {"scene": win.scene.name, "strips": strips(edit)}


def after_setup(ctx):
    ctx.data["edit"] = ctx.win.scene
    return {"workspace": ctx.win.workspace.name, "scene": ctx.win.scene.name,
            "scenes": [s.name for s in bpy.data.scenes], "strips": strips(ctx.win.scene)}


def add_shot(ctx):
    """A second shot strip through the data API (new_scene is tested last, see below)."""
    edit = ctx.data["edit"] = ctx.win.scene
    shot = edit.storypencil_base_scene.copy()
    shot.name = "Shot"
    shot.frame_end = shot.frame_start + duration(edit) - 1
    end = max((s[3] for s in strips(edit)), default=edit.frame_start)
    edit.sequence_editor.strips.new_scene(name="Shot", scene=shot, channel=1, frame_start=end)
    return {"strips": strips(edit)}


def add_sound(ctx):
    edit = edit_scene(ctx)
    wav = os.path.join(ctx.out_dir, "tone.wav")
    rate = 22050
    with wave.open(wav, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i * 440 * 2 * math.pi / rate)))
                               for i in range(2 * rate)))
    se = edit.sequence_editor
    snd = se.strips.new_sound(name="tone", filepath=wav, channel=5, frame_start=edit.frame_start)
    for s in se.strips_all:
        s.select = s.type == 'SCENE'
    edit.storypencil_selected_scn_only = False
    ctx.data["sound"] = snd.name


def remove_sound(ctx):
    edit = edit_scene(ctx)
    result = {"strips_in_shot_scenes": {s.name: strips(s) for s in bpy.data.scenes if s != edit}}
    snd = edit.sequence_editor.strips.get(ctx.data.get("sound", ""))
    if snd:
        edit.sequence_editor.strips.remove(snd)
    return result


def render_settings(ctx):
    edit = edit_scene(ctx)
    ctx.data["render_dir"] = os.path.join(ctx.out_dir, "render") + os.sep
    edit.storypencil_render_render_path = ctx.data["render_dir"]   # our temp folder, not the user's
    edit.render.image_settings.file_format = 'PNG'
    edit.storypencil_add_render_strip = False


def rendered_files(ctx):
    d = ctx.data["render_dir"]
    files = sorted(os.listdir(d)) if os.path.isdir(d) else []
    return {"rendered_files": len(files), "sample": files[:5]}


def window_mode(ctx):
    edit = edit_scene(ctx)
    edit.storypencil_mode = 'WINDOW'
    yield 0.5
    cursor_on_first_strip(ctx)
    ctx.data["windows_before"] = len(bpy.context.window_manager.windows)


def windows_after(ctx):
    wm = bpy.context.window_manager
    return {"windows_before": ctx.data.get("windows_before"), "windows_after": len(wm.windows),
            "sync_active": wm.storypencil_settings.active}


def frame_changes(ctx):
    """With sync on, every frame change runs the add-on's frame_change_post handler."""
    edit = edit_scene(ctx)
    for f in range(edit.frame_start, edit.frame_start + 4):
        edit.frame_set(f)
        yield 0.2
    return {"frames": 4}


def switch_mode_back(ctx):
    """Mode New Window -> Switch while a second window is open (the add-on's save_mode update)."""
    n = len(bpy.context.window_manager.windows)
    edit_scene(ctx).storypencil_mode = 'SWITCH'
    yield 1.0
    return {"windows_before": n, "windows_after": len(bpy.context.window_manager.windows)}


def before_new_scene(ctx):
    yield from back_to_edit(ctx)
    edit = edit_scene(ctx)
    edit.frame_current = max((s[3] for s in strips(edit)), default=edit.frame_start)


def after_new_scene(ctx):
    return {"strips": strips(edit_scene(ctx))}


def moved_away(ctx):
    return ctx.win.scene != edit_scene(ctx)


STEPS = [
    Test("setup", "storypencil.setup", area="VIEW_3D", settle=3.0, fallback=manual_setup, after=after_setup),
    Prep("add_shot", add_shot),
    Test("switch", "storypencil.switch", area="SEQUENCE_EDITOR", before=cursor_on_first_strip),
    Test("switch_back", "storypencil.switch", area="DOPESHEET_EDITOR", when=moved_away),
    Prep("back_1", back_to_edit),
    Test("tabswitch", "storypencil.tabswitch", area="SEQUENCE_EDITOR", mode="INVOKE_DEFAULT",
         before=cursor_on_first_strip),
    Prep("back_2", back_to_edit),
    Prep("add_sound", add_sound),
    Test("sounds_to_scenes", "storypencil.duplicate_sound_in_edit_scene", area="SEQUENCE_EDITOR",
         after=remove_sound),
    Prep("render_settings", render_settings),
    Test("render", "storypencil.render_vse", area="SEQUENCE_EDITOR", after=rendered_files),
    Prep("window_mode", window_mode),
    Test("sync_set_main", "storypencil.sync_set_main", area="SEQUENCE_EDITOR",
         props=lambda ctx: {"win_id": window_id(ctx, ctx.win)}, after=windows_after),
    Check("frame_change_post", frame_changes,
          label="frame_change_post handler while sync is on"),
    Test("bring_front", "storypencil.sync_window_bring_front", when=second_window,
         props=lambda ctx: {"win_id": window_id(ctx, second_window(ctx))}),
    Test("toggle_secondary", "storypencil.sync_toggle_secondary", when=second_window,
         props=lambda ctx: {"win_id": window_id(ctx, second_window(ctx))}),
    Test("close_window", "storypencil.close_secondary_window", when=second_window,
         props=lambda ctx: {"win_id": window_id(ctx, second_window(ctx))}),
    Test("create_secondary", "storypencil.create_secondary_window", area="SEQUENCE_EDITOR",
         after=windows_after),
    Check("save_mode", switch_mode_back, when=second_window,
          label="Mode New Window -> Switch with a second window open (save_mode)"),
    Test("new_scene", "storypencil.new_scene", area="SEQUENCE_EDITOR", settle=2.0,
         props={"scene_name": "Shot2", "num_strips": 1}, before=before_new_scene, after=after_new_scene),
]
