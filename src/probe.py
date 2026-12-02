"""Probe (runs inside Blender): install an add-on, list its operators, check poll(), run one operator.

Runs inside Blender, with or without a window. Normally started by run.py, which gives it a
fresh config folder, a time limit and reads the console log. Direct use:
    blender --background --python src/probe.py -- --addon addons/x.zip --out result.json
    blender --python src/probe.py -- --addon addons/x.zip --out result.json --run cat.name --area VIEW_3D

Arguments after "--":
    --addon PATH      extension zip (has blender_manifest.toml), legacy add-on zip or single .py
    --out PATH        result JSON (rewritten after every step)
    --run OP          operator to execute after listing, e.g. storypencil.setup
    --area TYPE       area to run it in (VIEW_3D, SEQUENCE_EDITOR, ...); needs a window
    --mode MODE       EXEC_DEFAULT (default) or INVOKE_DEFAULT
    --props JSON      operator properties, e.g. '{"scene_name": "Shot2"}'
    --settle SEC      wait after the operator so deferred work (modal, handlers) runs; default 3
"""
import argparse
import json
import os
import sys
import tomllib
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import Run  # noqa: E402
import testfiles  # noqa: E402

import addon_utils  # noqa: E402
import bpy  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser(prog="probe.py")
ap.add_argument("--addon", required=True)
ap.add_argument("--out", default="probe_result.json")
ap.add_argument("--run")
ap.add_argument("--area")
ap.add_argument("--mode", default="EXEC_DEFAULT")
ap.add_argument("--props", default="{}")
ap.add_argument("--settle", type=float, default=3.0)
ap.add_argument("--try", dest="try_op", help="operator to run on a cube scene, trying object modes until poll() passes")
ap.add_argument("--recipe", help="recipe file with STEPS (see chain.py), run after listing")
ap.add_argument("--crashed", default="", help="comma-separated recipe step ids that crashed in earlier runs")
ap.add_argument("--setup", default="", help="with --try: comma-separated add-on operators to run first (their state)")
ap.add_argument("--prefer", help="with --try: the operator's own editor if its keymap and name don't tell "
                                 "(e.g. SEQUENCE_EDITOR: the add-on draws its button there)")
ap.add_argument("--draw", action="store_true", help="after listing: call draw() of the add-on's panels, menus, headers")
ap.add_argument("--mouse", action="store_true",
                help="with --try: run with INVOKE_DEFAULT and a simulated mouse over its editor (needs a window "
                     "and Blender started with --enable-event-simulate); a modal operator then gets a short "
                     "drag and Esc")
ap.add_argument("--no-test-files", action="store_true",
                help="don't give file-reading operators our test files (filepath/directory/files stay empty)")
args = ap.parse_args(argv)

run = Run(args.out)


# --- operators --------------------------------------------------------------
def all_operators():
    ops = set()
    for cat in dir(bpy.ops):
        if cat.startswith("_"):
            continue
        for name in dir(getattr(bpy.ops, cat)):
            if not name.startswith("_"):
                ops.add(f"{cat}.{name}")
    return ops


def own_methods(cls):
    """Methods the add-on class defines itself (not inherited from bpy.types.Operator)."""
    names = set()
    for k in cls.__mro__:
        if k.__module__ in ("bpy.types", "bpy_types", "builtins") or k is object:
            continue
        names.update(n for n in ("execute", "invoke", "modal", "draw", "poll") if n in vars(k))
    return names


# --- dangerous operators ------------------------------------------------------
# By name: the patterns of Blender's own tests/python/bl_run_operators.py (ideas, not code).
DANGER_NAMES = [
    (r"(^|\.)export|_export$", "exports files"),
    (r"(^|\.)import|_import$", "imports files"),
    (r"\.save_|\.link_append$|\.path_open$", "opens or saves files"),
    (r"\.(read|open)_", "opens files"),
    (r"url_open|doc_", "opens a website"),
    (r"quit|window_close|\.delete$", "closes Blender or windows"),
    (r"addon_|keyconfig_|theme_install|copy_prev_settings|recover_auto_save", "changes Blender settings"),
]
# Name reasons that only mean "reads a file": waived when the operator gets our test file and its
# code (and the add-on functions it calls) passes every DANGER_CODE rule.
READ_ONLY_NAMES = {"imports files", "opens files"}
# By meaning: what the operator's own class code does.
DANGER_CODE = [
    (r"\bos\.(remove|unlink|rmdir|removedirs|rename|replace)\(|\bshutil\.(rmtree|move)\(", "deletes or moves files"),
    (r"\bopen\([^\n]*,\s*(mode\s*=\s*)?['\"](w|a|wb|ab|w\+|x)['\"]", "writes files"),
    (r"\bshutil\.(copy\w*|copytree)\(|\.extractall\(|\.write_(bytes|text)\(|libraries\.write\(|\.save_render\(",
     "copies or writes files"),
    (r"render\.(render|opengl)\(", "renders and writes images"),
    (r"wm\.(save_mainfile|save_as_mainfile|save_userpref)\(", "saves .blend or preferences"),
    (r"wm\.(quit_blender|window_close)\(|\bsys\.exit\(", "closes Blender"),
    (r"\burllib\b|\brequests\.|\bhttp\.client\b|\bsocket\.(socket|create_connection|create_server|getaddrinfo|"
     r"gethostbyname)\(|\bwebbrowser\b|wm\.url_open\(", "uses the network or a browser"),   # not node sockets
    (r"\bsubprocess\b|\bos\.system\(|\bos\.startfile\(", "starts other programs"),
]


def _source(obj):
    import inspect
    try:
        return inspect.getsource(obj)
    except (OSError, TypeError):
        return ""


def called_sources(cls, src):
    """Source of the add-on's own functions and classes that the class code calls directly (one level):
    `helper(...)`, `utils.helper(...)`, `Manager(...)` (the whole class, its methods too)."""
    import inspect
    import re
    mod = sys.modules.get(getattr(cls, "__module__", None) or "")
    if mod is None:
        return []
    parts = cls.__module__.split(".")
    top = ".".join(parts[:3]) if parts[0] == "bl_ext" else parts[0]
    g = vars(mod)
    out, seen = [], set()
    for a, b in re.findall(r"\b([A-Za-z_]\w*)(?:\.([A-Za-z_]\w*))?\s*\(", src):
        obj = g.get(a)
        if b:
            obj = getattr(obj, b, None) if inspect.ismodule(obj) else None
        if (inspect.isfunction(obj) or inspect.isclass(obj)) and obj not in seen \
                and (getattr(obj, "__module__", None) or "").startswith(top):
            seen.add(obj)
            out.append(_source(obj))
    return out


def writes_files(cls, rna):
    """An export dialog: ExportHelper, or the check_existing property only save dialogs have."""
    helpers = [k.__name__ for k in getattr(cls, "__mro__", ()) if k.__module__ == "bpy_extras.io_utils"]
    return "ExportHelper" in helpers or "check_existing" in rna.properties


def danger_reasons(idname, cls, rna=None, files=None):
    """Why the operator is not run (empty list = safe to run). files: its test file plan (testfiles.plan).
    Returns (reasons, waived): waived = name reasons dropped because it only reads our test file."""
    import re
    found = [why for pat, why in DANGER_NAMES if re.search(pat, idname)]
    src = _source(cls) if cls else ""
    found += [why for pat, why in DANGER_CODE if re.search(pat, src)]
    # the add-on's functions and classes it calls as well (a render or a file write one call away)
    for s in called_sources(cls, src) if cls else []:
        found += [why for pat, why in DANGER_CODE if re.search(pat, s)]
    gets_file = bool(files and files.get("count"))
    if gets_file:
        if rna is not None and writes_files(cls, rna):
            found.append("writes files (save dialog)")
    found = sorted(set(found))
    waived = []
    if gets_file and found and set(found) <= READ_ONLY_NAMES:
        waived, found = found, []
    return found, waived


def poll_contexts():
    """Contexts to check poll() in: no override, and every area type of the main window."""
    ctxs = [("(no area)", None)]
    win = run.window()
    if win:
        for t in sorted({a.type for a in win.screen.areas}):
            ctxs.append((t, t))
    return ctxs


def keymap_spaces(idname):
    """Editors where the add-on put a shortcut for this operator (wm.keyconfigs.addon, also in --background)."""
    kc = bpy.context.window_manager.keyconfigs.addon
    spaces = []
    for km in (kc.keymaps if kc else []):
        if km.space_type != 'EMPTY' and any(k.idname == idname for k in km.keymap_items):
            spaces.append(km.space_type)
    return spaces


# operator category -> its editor (only categories that belong to one editor)
PREFIX_SPACE = {"sequencer": "SEQUENCE_EDITOR", "view3d": "VIEW_3D", "node": "NODE_EDITOR",
                "image": "IMAGE_EDITOR", "uv": "IMAGE_EDITOR", "graph": "GRAPH_EDITOR",
                "action": "DOPESHEET_EDITOR", "nla": "NLA_EDITOR", "clip": "CLIP_EDITOR",
                "text": "TEXT_EDITOR", "outliner": "OUTLINER"}


def native_space(idname):
    """(editor, why) the operator belongs to: its keymap, else its name, else where its button is drawn."""
    ks = keymap_spaces(idname)
    if ks:
        # the editor with most keymap entries; a tie goes to the first in Blender's keymap order
        # (max over a set broke ties by string hash order, which differs from one Blender process to the next)
        return max(dict.fromkeys(ks), key=ks.count), "keymap"
    sp = PREFIX_SPACE.get(idname.split(".")[0])
    if sp:
        return sp, "name"
    if args.prefer:
        return args.prefer, "button"
    return None, None


def file_plan(idname):
    """Test files this operator would get (testfiles.plan), or None (no file field / switched off)."""
    if args.no_test_files:
        return None
    op = run.op(idname)
    rna = op.get_rna_type()
    return testfiles.plan(rna, getattr(bpy.types, rna.identifier, None))


_file_props = {}


def file_props(idname):
    """(operator properties with our test files, note for the report); ({}, None) if it gets none.
    Files go to <run folder>/canary_files. Properties given with --props win."""
    if idname in _file_props:
        return _file_props[idname]
    res = ({}, None)
    p = file_plan(idname)
    if p and p.get("count"):
        folder = os.path.join(os.path.dirname(os.path.abspath(args.out)), "canary_files")
        try:
            props, note = testfiles.make(p, folder)
            given = json.loads(args.props) if idname == (args.try_op or args.run) else {}
            res = ({k: v for k, v in props.items() if k not in given}, note)
        except Exception as exc:
            res = ({}, f"test file could not be made: {str(exc).strip()[-200:]}")
    _file_props[idname] = res
    return res


def operator_info(idname):
    op = run.op(idname)
    rna = op.get_rna_type()
    cls = getattr(bpy.types, rna.identifier, None)
    methods = own_methods(cls) if cls else set()
    if "execute" in methods:
        kind = "execute"
    elif "invoke" in methods and "modal" in methods:
        kind = "modal"
    elif "invoke" in methods:
        kind = "invoke-only"   # opens a dialog/needs the user; EXEC_DEFAULT will not run it
    else:
        kind = "unknown"
    files = file_plan(idname)
    danger, waived = danger_reasons(idname, cls, rna, files)
    poll = {}
    for label, area in poll_contexts():
        ov, problem = run.override(area)
        if ov is None:
            poll[label] = problem
            continue
        try:
            with bpy.context.temp_override(**ov):
                poll[label] = bool(op.poll())
        except Exception as exc:  # a poll() that raises is a breakage by itself
            poll[label] = f"poll error: {str(exc).strip()[-300:]}"
    return {
        "id": idname,
        "danger": danger,
        "danger_waived": waived,
        "test_files": files,
        "label": rna.name,
        "class": rna.identifier,
        "module": getattr(cls, "__module__", None),
        "kind": kind,
        "methods": sorted(methods),
        "options": sorted(getattr(cls, "bl_options", ()) or ()),
        "props": [p.identifier for p in rna.properties if p.identifier != "rna_type"],
        "variants": safe_variants(idname),
        "poll": poll,
        "keymap": sorted(set(keymap_spaces(idname))),
    }


# --- install ----------------------------------------------------------------
def read_manifest(path):
    if not path.lower().endswith(".zip"):
        return None
    with zipfile.ZipFile(path) as z:
        name = next((n for n in z.namelist() if n.endswith("blender_manifest.toml")), None)
        return tomllib.loads(z.read(name).decode("utf-8")) if name else None


def legacy_module_name(path):
    if path.lower().endswith(".py"):
        return os.path.splitext(os.path.basename(path))[0]
    with zipfile.ZipFile(path) as z:
        tops = {n.split("/")[0] for n in z.namelist()}
    tops = {t[:-3] if t.endswith(".py") else t for t in tops}
    return sorted(tops)[0]


def install(path):
    """Install + enable from a file. Returns the add-on module name."""
    path = os.path.abspath(path)
    manifest = read_manifest(path)
    errors = []
    if manifest:  # extension (Blender 4.2+): goes through the extensions system
        module = f"bl_ext.user_default.{manifest['id']}"
        how = "extension"
        bpy.ops.extensions.package_install_files(
            filepath=path, repo="user_default", enable_on_install=True)
    else:          # legacy add-on: copied into scripts/addons, then enabled by module name
        module = legacy_module_name(path)
        how = "legacy"
        bpy.ops.preferences.addon_install(filepath=path, overwrite=True)
    if module not in bpy.context.preferences.addons:
        addon_utils.enable(module, default_set=True,
                           handle_error=lambda exc: errors.append(repr(exc)))
    enabled = module in bpy.context.preferences.addons
    return module, how, enabled, errors, manifest


# --- standard scene + modes (idea from bl_run_operators.py) -------------------
# The last ones are a Grease Pencil object (object, edit, draw mode), the 3D view looking through
# the camera and the Video Sequencer. They come last, so operators that find a mode earlier always
# run the same way. The scene always has sequencer strips and an annotation (see scene_content).
MODES = ["OBJECT", "EDIT", "SCULPT", "VERTEX_PAINT", "WEIGHT_PAINT", "TEXTURE_PAINT", "POSE",
         "GP_OBJECT", "GP_EDIT", "GP_DRAW", "CAMERA_VIEW", "SEQUENCER"]
GP_MODE_SET = {"GP_OBJECT": None, "GP_EDIT": "EDIT", "GP_DRAW": "PAINT_GREASE_PENCIL"}
# Extra states, tried only after every mode above (and when an operator did nothing there): two
# selected objects ("copy from active to selected", booleans), two selected bones, a Bezier curve
# (one, two, in edit mode). Created when first entered, so the standard scene stays as it was.
STATE_MODES = {"OBJECT_TWO": "OBJECT", "POSE_TWO": "POSE", "CURVE": "OBJECT", "CURVE_TWO": "OBJECT",
               "EDIT_CURVE": "EDIT", "EDIT_ONE_FACE": "EDIT", "ADDON_OBJECT": "OBJECT"}
# ADDON_OBJECT: the object an add-on's own operator made in --setup (a camera rig, a generated mesh) is
# the active one; the standard modes make the cube active again, so "act on my rig" never saw it
_addon_objects = []
# An operator that did nothing in a mode is tried again only in the same kind of state with one
# more thing selected: a UV tool that did nothing on the mesh must not be judged on a curve.
RETRY_STATES = {"OBJECT": ("OBJECT_TWO",), "POSE": ("POSE_TWO",), "EDIT": ("EDIT_ONE_FACE",)}


def state_retry_ok(first_mode, mode):
    """May an operator first found in first_mode be run in mode (an extra state)?"""
    return mode not in STATE_MODES or first_mode in STATE_MODES or mode in RETRY_STATES.get(first_mode, ())
_scene_notes = {}      # what scene_content created (or why not), recorded once in the result
_seq_area = []         # [(area, old ui_type, workspace, old sequencer_scene)] while in SEQUENCER mode


def _files_dir():
    d = os.path.join(os.path.dirname(os.path.abspath(args.out)), "canary_media")
    os.makedirs(d, exist_ok=True)
    return d


def _write_png(path):
    img = bpy.data.images.new("CanaryImageSrc", 16, 16)
    img.pixels[:] = [0.2, 0.5, 0.8, 1.0] * (16 * 16)
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def _write_wav(path):
    import wave
    with wave.open(path, "wb") as w:   # 1 second of silence, mono, 16 bit
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(b"\0\0" * 22050)


def sequencer_strips(scene):
    """Video Sequencer of the scene: a color strip (active, selected), an image and a sound under the
    playhead (frame 1), and a scene strip (selected) from frame 60, so add-ons that act on "the strip
    under the playhead" do not jump into their scene-switching logic. Channels 1-4; same in 4.5 and
    5.x (only new_effect's length argument differs)."""
    if scene.sequence_editor and len(scene.sequence_editor.strips_all):
        return
    ed = scene.sequence_editor_create()
    made = []
    shot = bpy.data.scenes.get("CanaryShot") or bpy.data.scenes.new("CanaryShot")
    steps = [
        ("scene", lambda: ed.strips.new_scene("CanaryShot", shot, 1, 60)),
        ("color", lambda: _color_strip(ed)),
        ("image", lambda: (_write_png(os.path.join(_files_dir(), "canary.png")),
                           ed.strips.new_image("CanaryImage", os.path.join(_files_dir(), "canary.png"), 3, 1))[1]),
        ("sound", lambda: (_write_wav(os.path.join(_files_dir(), "canary.wav")),
                           ed.strips.new_sound("CanarySound", os.path.join(_files_dir(), "canary.wav"), 4, 1))[1]),
    ]
    shot.sequence_editor_create()   # the shot has its own (empty) sequencer, like a storyboard shot
    strips = {}
    for name, make in steps:
        try:
            strips[name] = make()
            strips[name].select = name in ("scene", "color")
            made.append(name)
        except Exception as exc:
            _scene_notes.setdefault("problems", []).append(f"{name} strip: {str(exc).strip()[-200:]}")
    # active: the color strip, the most neutral one (an active scene strip makes some add-ons
    # jump into their own scene-switching logic, which needs their setup first)
    active = strips.get("color") or next(iter(strips.values()), None)
    if active is not None:
        ed.active_strip = active
    _scene_notes["strips"] = made


def _color_strip(ed):
    try:
        return ed.strips.new_effect("CanaryColor", 'COLOR', 2, 1, length=50)       # 5.0+
    except TypeError:
        return ed.strips.new_effect("CanaryColor", 'COLOR', 2, 1, frame_end=51)    # 4.5


def annotation(scene):
    """An annotation (the "note" pencil) with one stroke: scene.grease_pencil up to 4.5,
    scene.annotation since 5.0. Only with a window: in 4.5 the data has no Python API to add
    strokes, so the stroke is drawn with gpencil.annotate in the 3D view, and without a window
    both versions get none (so the scene is the same in both)."""
    attr = "annotation" if hasattr(scene, "annotation") else "grease_pencil"
    if getattr(scene, attr) is not None:
        return
    win = run.window()
    if win is None:
        _scene_notes["annotation"] = "none (no window)"
        return
    try:
        if not hasattr(bpy.data, "annotations"):   # 4.5: draw it
            ov, problem = run.override('VIEW_3D')
            if ov is None:
                raise RuntimeError(problem)
            region = ov["region"]
            cx, cy = region.width // 2, region.height // 2
            pts = [{"name": "", "location": (0, 0, 0), "mouse": (cx + i * 30, cy + (i % 2) * 30),
                    "mouse_event": (0, 0), "is_start": i == 0, "pressure": 1.0, "size": 1.0,
                    "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0} for i in range(3)]
            with bpy.context.temp_override(**ov):
                bpy.ops.gpencil.annotate(mode='DRAW', stroke=pts, wait_for_input=False)
            if scene.grease_pencil is None:
                raise RuntimeError("gpencil.annotate made no annotation")
            _scene_notes["annotation"] = "scene.grease_pencil (drawn)"
            return
        notes = bpy.data.annotations.new("CanaryNotes")
        setattr(scene, attr, notes)
        frame = notes.layers.new("Note").frames.new(scene.frame_current)
        stroke = frame.strokes.new()
        stroke.points.add(3)
        for i, p in enumerate(stroke.points):
            p.co = (i * 0.5, 0.0, 1.0 + (i % 2) * 0.3)
        _scene_notes["annotation"] = f"scene.{attr}"
    except Exception as exc:
        _scene_notes.setdefault("problems", []).append(f"annotation: {str(exc).strip()[-200:]}")


def timeline_markers(scene):
    """Two timeline markers: one at the playhead (frame 1), one at frame 30, selected (exactly one
    selected marker: "snap the selected marker" operators refuse more than one)."""
    if len(scene.timeline_markers):
        return
    try:
        scene.timeline_markers.new("CanaryMarkerA", frame=1).select = False
        scene.timeline_markers.new("CanaryMarkerB", frame=30).select = True
        _scene_notes["markers"] = 2
    except Exception as exc:
        _scene_notes.setdefault("problems", []).append(f"markers: {str(exc).strip()[-200:]}")


def scene_content():
    """Sequencer strips, timeline markers and an annotation, created once in the window's scene."""
    scene = bpy.context.scene
    first = not _scene_notes
    sequencer_strips(scene)
    timeline_markers(scene)
    annotation(scene)
    if first:
        run.record({"step": "scene", "status": "INFO", **_scene_notes})


def sequencer_view(on):
    """SEQUENCER mode: the timeline area becomes a Video Sequencer, and since 5.0 the workspace's
    sequencer scene is the window scene. Any other mode puts both back."""
    if not on:
        while _seq_area:
            area, ui_type, ws, old_scene = _seq_area.pop()
            try:
                area.ui_type = ui_type
                if ws is not None:
                    ws.sequencer_scene = old_scene
            except Exception:
                pass
        return
    win = run.window()
    if win is None or _seq_area:
        return
    areas = [a for a in win.screen.areas if a.type == 'SEQUENCE_EDITOR']
    if not areas:
        area = next((a for a in win.screen.areas if a.ui_type == 'TIMELINE'), None) \
            or next((a for a in win.screen.areas if a.type in ('DOPESHEET_EDITOR', 'FILE_BROWSER')), None)
        if area is None:
            raise RuntimeError("no area to turn into a Video Sequencer")
        old = area.ui_type
        area.ui_type = 'SEQUENCE_EDITOR'
        area.spaces.active.view_type = 'SEQUENCER'
    else:
        area, old = None, None
    ws = win.workspace if hasattr(win.workspace, "sequencer_scene") else None
    old_scene = ws.sequencer_scene if ws is not None else None
    if ws is not None:
        ws.sequencer_scene = bpy.context.scene
    if area is not None or ws is not None:
        _seq_area.append((area or areas[0], old or areas[0].ui_type, ws, old_scene))


def make_active(obj):
    vl = bpy.context.view_layer
    if vl.objects.active and vl.objects.active.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    if obj.name not in vl.objects:
        # the add-on switched the window to another scene (Storypencil's Setup makes an "Edit" scene)
        bpy.context.scene.collection.objects.link(obj)
    for o in vl.objects:
        o.select_set(o == obj)
    vl.objects.active = obj


def grease_pencil_object():
    """A Grease Pencil object (GPv3, Blender 4.3+) with a layer, a frame, one stroke and a material."""
    scene = bpy.context.scene
    obj = bpy.data.objects.get("CanaryGP")
    if obj is not None:
        return obj
    # 4.3-4.5: bpy.data.grease_pencils_v3 (bpy.data.grease_pencils is the old type there); 5.0+: grease_pencils
    coll = bpy.data.grease_pencils_v3 if hasattr(bpy.data, "grease_pencils_v3") else bpy.data.grease_pencils
    gp = coll.new("CanaryGP")
    layer = gp.layers.new("Lines")
    drawing = layer.frames.new(scene.frame_current).drawing
    drawing.add_strokes([4])
    for i, p in enumerate(drawing.strokes[0].points):
        p.position = (i * 0.5 - 0.75, 0.0, (i % 2) * 0.5)
        p.radius = 0.05
    mat = bpy.data.materials.new("CanaryGPMaterial")
    bpy.data.materials.create_gpencil_data(mat)
    gp.materials.append(mat)
    obj = bpy.data.objects.new("CanaryGP", gp)
    scene.collection.objects.link(obj)
    return obj


def camera_view():
    """Every 3D view looks through the scene camera (there is one in the factory startup scene)."""
    scene = bpy.context.scene
    if scene.camera is None:
        cam = bpy.data.objects.new("CanaryCamera", bpy.data.cameras.new("CanaryCamera"))
        cam.location = (7.4, -6.9, 5.0)
        cam.rotation_euler = (1.11, 0.0, 0.81)
        scene.collection.objects.link(cam)
        scene.camera = cam
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'


def _mesh_cube(name, location):
    import bmesh
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _one_face_cube():
    """A cube with a UV map (like the factory cube) and only its top face selected (vertices and
    edges of that face too), for tools that want one face or the edges around a selection; its own
    object, so the standard cube keeps everything selected."""
    import bmesh
    mesh = bpy.data.meshes.new("CanaryCubeFace")
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_cube(bm, size=2.0, calc_uvs=True)
    top = max(bm.faces, key=lambda f: f.calc_center_median().z)
    for el in (*bm.verts, *bm.edges, *bm.faces):
        el.select = False
    top.select_set(True)
    bm.select_flush(True)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("CanaryCubeFace", mesh)
    obj.location = (0, 3, 0)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _bezier_curve(name, y):
    """A 3D Bezier curve with one spline of 4 points, all selected."""
    cu = bpy.data.curves.new(name, type='CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(3)
    for i, bp in enumerate(sp.bezier_points):
        bp.co = (i * 1.0, y, (i % 2) * 0.5)
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
        bp.select_control_point = bp.select_left_handle = bp.select_right_handle = True
    obj = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _two_bone_armature():
    """An armature with two bones, both selected, the first one active."""
    arm = bpy.data.armatures.new("CanaryArmature2")
    obj = bpy.data.objects.new("CanaryArmature2", arm)
    obj.location = (0, -3, 0)
    bpy.context.scene.collection.objects.link(obj)
    make_active(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    for i, name in enumerate(("Bone", "Bone.001")):
        b = arm.edit_bones.new(name)
        b.head = (i * 1.0, 0, 0)
        b.tail = (i * 1.0, 0, 1)
        b.select = b.select_head = b.select_tail = True
    arm.edit_bones.active = arm.edit_bones["Bone"]
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj


def _select_bones(obj):
    for pb in obj.pose.bones:
        for owner in (pb, pb.bone):   # 5.x keeps the selection on the pose bone, 4.5 on the bone
            if hasattr(owner, "select"):
                try:
                    owner.select = True
                except Exception:
                    pass
    obj.data.bones.active = obj.data.bones["Bone"]


def _note_addon_object():
    """After a setup operator: remember the active object if the add-on made it."""
    ob = bpy.context.view_layer.objects.active
    if (ob is not None and ob.name not in _standard_names and not ob.name.startswith("Canary")
            and ob.name not in _addon_objects):
        _addon_objects.append(ob.name)


_standard_names = set()   # objects in the scene before the add-on's own operators ran


def state_objects(mode):
    """(active object, other selected objects) for a STATE_MODES mode, created the first time."""
    get = bpy.data.objects.get
    if mode == "ADDON_OBJECT":
        ob = get(_addon_objects[-1]) if _addon_objects else None
        if ob is None:
            raise RuntimeError("no object made by the add-on's own operators")
        return ob, []
    if mode == "OBJECT_TWO":
        return standard_object("OBJECT"), [get("CanaryCube2") or _mesh_cube("CanaryCube2", (3, 0, 0))]
    if mode == "POSE_TWO":
        return get("CanaryArmature2") or _two_bone_armature(), []
    if mode == "EDIT_ONE_FACE":
        return get("CanaryCubeFace") or _one_face_cube(), []
    curve = get("CanaryCurve") or _bezier_curve("CanaryCurve", 3.0)
    if mode == "CURVE_TWO":
        return curve, [get("CanaryCurve2") or _bezier_curve("CanaryCurve2", 5.0)]
    return curve, []


def standard_object(mode):
    """One selected, active object for this mode: the cube, an armature with a bone for POSE,
    a Grease Pencil object for GP_* modes."""
    scene = bpy.context.scene
    if mode in GP_MODE_SET:
        return grease_pencil_object()
    if mode == "POSE":
        obj = bpy.data.objects.get("CanaryArmature")
        if obj is None:
            arm = bpy.data.armatures.new("CanaryArmature")
            obj = bpy.data.objects.new("CanaryArmature", arm)
            scene.collection.objects.link(obj)
            make_active(obj)
            bpy.ops.object.mode_set(mode='EDIT')
            bone = arm.edit_bones.new("Bone")
            bone.tail = (0, 0, 1)
            bone.select = bone.select_head = bone.select_tail = True
            arm.edit_bones.active = bone   # an active, selected bone, as after clicking it
            bpy.ops.object.mode_set(mode='OBJECT')
        return obj
    obj = bpy.data.objects.get("Cube")
    if obj is None:
        mesh = bpy.data.meshes.new("Cube")
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2.0)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new("Cube", mesh)
        scene.collection.objects.link(obj)
    return obj


ONLY = "SEQUENCER_ONLY_"   # + strip type: the sequencer with only the strips of that type selected
_strip_sel = {}             # strip name -> select before the first ONLY mode, and "\0active"


def strip_types():
    """Strip types in the window scene's sequencer (after the add-on's own operators: also theirs)."""
    ed = bpy.context.scene.sequence_editor
    return sorted({s.type for s in ed.strips_all}) if ed else []


def select_only(strip_type):
    """Select only the strips of this type (the first one active); keep the old selection for later."""
    ed = bpy.context.scene.sequence_editor
    if not _strip_sel:
        _strip_sel.update({s.name: s.select for s in ed.strips_all})
        _strip_sel["\0active"] = ed.active_strip.name if ed.active_strip else None
    first = None
    for s in ed.strips_all:
        s.select = s.type == strip_type
        if s.select and first is None:
            first = s
    if first is not None:
        ed.active_strip = first


def restore_selection():
    if not _strip_sel:
        return
    ed = bpy.context.scene.sequence_editor
    active = _strip_sel.pop("\0active", None)
    for s in (ed.strips_all if ed else []):
        if s.name in _strip_sel:
            s.select = _strip_sel[s.name]
    if ed and active in ed.strips_all:
        ed.active_strip = ed.strips_all[active]
    _strip_sel.clear()


SEQ_PREVIEW = "SEQUENCER_PREVIEW"   # the Video Sequencer showing its preview too (crop/transform tools)


def _seq_modes(mode):
    return mode in ("SEQUENCER", SEQ_PREVIEW) or mode.startswith(ONLY)


def seq_view_type(view_type):
    win = run.window()
    for area in (win.screen.areas if win else []):
        if area.type == 'SEQUENCE_EDITOR':
            try:
                area.spaces.active.view_type = view_type
            except Exception:
                pass


def enter_mode(mode):
    scene_content()
    sequencer_view(_seq_modes(mode))
    if _seq_modes(mode):
        seq_view_type('SEQUENCER_PREVIEW' if mode == SEQ_PREVIEW else 'SEQUENCER')
    if mode.startswith(ONLY):
        select_only(mode[len(ONLY):])
    else:
        restore_selection()
    if mode in STATE_MODES:
        obj, others = state_objects(mode)
        make_active(obj)
        for o in others:
            o.select_set(True)
        if STATE_MODES[mode] != "OBJECT":
            bpy.ops.object.mode_set(mode=STATE_MODES[mode])
        if mode == "POSE_TWO":
            _select_bones(obj)
        return obj.name
    obj = standard_object(mode)
    make_active(obj)
    if _seq_modes(mode):
        pass   # the cube in object mode, the work happens in the sequencer area
    elif mode == "CAMERA_VIEW":
        camera_view()
    elif mode in GP_MODE_SET:
        if GP_MODE_SET[mode]:
            bpy.ops.object.mode_set(mode=GP_MODE_SET[mode])
    elif mode != "OBJECT":
        bpy.ops.object.mode_set(mode=mode)
        if mode == "POSE":
            _select_bones(obj)
    return obj.name


MODE_AREA = {"SEQUENCER": "SEQUENCE_EDITOR", SEQ_PREVIEW: "SEQUENCE_EDITOR", "CAMERA_VIEW": "VIEW_3D",
             **{m: "VIEW_3D" for m in STATE_MODES}}   # objects, bones and curves are edited in the 3D view


def pick_area(passes, mode=None):
    """Where to run when poll() passes in several areas: the editor a mode is for (the Video
    Sequencer in SEQUENCER modes), else a real editor over "no area"."""
    want = MODE_AREA.get(mode) or ("SEQUENCE_EDITOR" if (mode or "").startswith(ONLY) else None)
    if want is None and mode in MODES and mode not in ("OBJECT", "SEQUENCER", SEQ_PREVIEW):
        # edit, sculpt, paint, pose and Grease Pencil modes are worked in in the 3D view (not the
        # first editor of the layout, the timeline): view-dependent options need its region_3d
        want = "VIEW_3D"
    if want and want in passes:
        return want
    return next((a for a in passes if a), None)


def run_setup(ops):
    """Run the add-on's own operators that worked on the standard scene, so the state they
    create (an object, a preset, a scene) exists. Errors here are not the target's.
    Each item is "op" or "op@MODE@AREA": the mode and area where it worked (tried first)."""
    for item in [o for o in ops if o]:
        if not _standard_names:
            scene_content()
            _standard_names.update(o.name for o in bpy.data.objects)
        idname, _, where = item.partition("@")
        op = run.op(idname)
        if where:
            mode, _, area = where.partition("@")
            try:
                enter_mode(mode)
                ov, _ = run.override(area or None)
                with bpy.context.temp_override(**(ov or {})):
                    ok = ov is not None and op.poll()
            except Exception:
                ok = False
            if ok:
                run.call("setup", idname, area or None, **file_props(idname)[0])
                _note_addon_object()
                yield 0.3
                continue
        for mode in MODES:
            try:
                enter_mode(mode)
            except Exception:
                continue
            passes = []
            for label, area in poll_contexts():
                ov, _ = run.override(area)
                if ov is None:
                    continue
                try:
                    with bpy.context.temp_override(**ov):
                        if op.poll():
                            passes.append(area)
                except Exception:
                    pass
            if passes:
                run.call("setup", idname, pick_area(passes, mode), **file_props(idname)[0])
                _note_addon_object()
                yield 0.3
                break
    try:
        enter_mode("OBJECT")
    except Exception:
        pass


def invoke_first(rec, cls):
    """execute() failed only because invoke() did not run: the operator's own instance lacks an
    attribute that its invoke() sets ('SOME_OT_op' object has no attribute 'hud'). Not a breakage we
    can judge without the user: NEEDS_INPUT."""
    import re
    if rec.get("status") != "ERROR" or cls is None or "invoke" not in own_methods(cls):
        return
    m = re.search(rf"AttributeError: '{re.escape(cls.__name__)}' object has no attribute '(\w+)'", rec.get("detail") or "")
    if m and re.search(rf"self\.{m.group(1)}\s*=", _source(cls)):
        rec["status"] = "NEEDS_INPUT"
        rec["detail"] = f"needs its invoke() first (it sets self.{m.group(1)}); " + rec["detail"][-1500:]
        run.save()


EDITOR_NAMES = {"VIEW_3D": "3D view", "SEQUENCE_EDITOR": "Video Sequencer", "DOPESHEET_EDITOR": "Dope Sheet",
                "GRAPH_EDITOR": "Graph Editor", "NLA_EDITOR": "NLA editor", "IMAGE_EDITOR": "Image/UV editor",
                "NODE_EDITOR": "node editor", "OUTLINER": "Outliner", "PROPERTIES": "Properties editor",
                "TEXT_EDITOR": "Text Editor", "CLIP_EDITOR": "Movie Clip editor"}


def mouse_point(area_type):
    """Window coordinates for the simulated mouse: over the active strip in the Video Sequencer,
    else the middle of the editor's main region (of the window without an editor)."""
    win = run.window()
    ov, _ = run.override(area_type) if area_type else (None, None)
    region = (ov or {}).get("region")
    if region is None:
        return win.width // 2, win.height // 2, "in the middle of the window"
    x, y = region.x + region.width // 2, region.y + region.height // 2
    where = f"in the middle of the {EDITOR_NAMES.get(area_type, area_type)}"
    if area_type == 'SEQUENCE_EDITOR':
        ed = bpy.context.scene.sequence_editor
        s = ed.active_strip if ed else None
        if s is not None:
            try:
                rx, ry = region.view2d.view_to_region(s.frame_final_start + min(5, s.frame_final_duration / 2),
                                                      s.channel + 0.5, clip=True)
                if 0 <= rx < region.width and 0 <= ry < region.height:
                    x, y, where = region.x + rx, region.y + ry, f"over the active strip ({s.type})"
                else:
                    where += " (the active strip is out of view)"
            except Exception:
                where += " (the active strip's position is unknown)"
        else:
            where += " (no active strip)"
    return int(x), int(y), where


def _running(win, rna_id):
    try:
        return any(o.bl_rna.identifier == rna_id for o in win.modal_operators)
    except Exception:
        return False


# a short drag for modal operators, sent only while the operator is still running
MODAL_EVENTS = [("MOUSEMOVE", "NOTHING", 15, 0), ("MOUSEMOVE", "NOTHING", 30, 4), ("LEFTMOUSE", "PRESS", 30, 4),
                ("MOUSEMOVE", "NOTHING", 45, 6), ("MOUSEMOVE", "NOTHING", 60, 8), ("LEFTMOUSE", "RELEASE", 60, 8)]
MODAL_ENDS = [("ESC", "Esc"), ("RIGHTMOUSE", "right click"), ("RET", "Enter")]


def mouse_call(idname, area, props, fnote):
    """INVOKE_DEFAULT with the mouse over the operator's editor (simulated events). Modal: a short
    drag, then Esc (right click, Enter) until it ends. Errors in modal() are only printed to the
    console; they fall into the settle step, which run.py counts as the operator's."""
    win = run.window()
    if win is None:
        run.record({"step": "run", "op": idname, "status": "NEEDS_INPUT", "detail": "mouse: no window"})
        return
    maximized = False
    if area == 'SEQUENCE_EDITOR':
        # the sequencer is the timeline strip at the bottom (a few pixels high): maximize it
        # (Ctrl+Space), then show all strips, so the mouse can be put over one
        ov, _ = run.override(area)
        try:
            with bpy.context.temp_override(**ov):
                bpy.ops.screen.screen_full_area()
            maximized = True
        except Exception:
            pass
        yield 0.4
        ov, _ = run.override(area)
        try:
            with bpy.context.temp_override(**ov):
                bpy.ops.sequencer.view_all()
        except Exception:
            pass
    try:
        yield from _mouse_call(win, idname, area, props, fnote)
    finally:
        if maximized:
            ov, _ = run.override(area)
            try:
                with bpy.context.temp_override(**ov):
                    bpy.ops.screen.back_to_previous()
            except Exception:
                pass


def _mouse_call(win, idname, area, props, fnote):
    yield 0.8   # the editor is drawn (and the view animation done), so frame/channel -> pixels is set
    x, y, where = mouse_point(area)
    if area == 'SEQUENCE_EDITOR' and not where.startswith("over"):
        yield 0.5
        x, y, where = mouse_point(area)
    try:
        win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    except Exception as exc:   # Blender not started with --enable-event-simulate
        run.record({"step": "run", "op": idname, "status": "NEEDS_INPUT",
                    "detail": f"mouse simulation unavailable: {str(exc).strip()[-200:]}"})
        return
    yield 0.3
    wm = bpy.context.window_manager
    n_windows = len(wm.windows)
    rec = run.call("run", idname, area, mode='INVOKE_DEFAULT', **props)
    rna_id = run.op(idname).get_rna_type().identifier
    ret = rec.get("detail") or []
    opened = None
    if rec["status"] == "NOT_FINISHED" and 'INTERFACE' in ret:
        opened = "a menu or popup"
    elif rec["status"] == "OK" and 'RUNNING_MODAL' in ret:
        if len(wm.windows) > n_windows:
            opened = "a window (file browser or dialog)"
        elif not _running(win, rna_id):
            opened = "its dialog"   # invoke_props_dialog & co: a popup, not a modal operator
    if opened:
        # invoke() ran without an error, but what it does depends on what the user picks there
        rec.update(status="NEEDS_INPUT", detail=f"opened {opened} without an error (its options are not tested)")
    rec["mouse"] = where
    if fnote:
        rec["test_files"] = fnote
    run.save()
    if rec["status"] != "OK" or 'RUNNING_MODAL' not in (rec.get("detail") or []):
        if not bpy.app.background and args.settle > 0:
            run.log(f"STEP_BEGIN settle {idname}")
            yield min(args.settle, 1.0)
            run.log("STEP_END settle")
        return
    run.log(f"STEP_BEGIN settle {idname}")
    yield 0.3
    sent = 0
    for t, v, dx, dy in MODAL_EVENTS:
        if not _running(win, rna_id):
            break
        win.event_simulate(type=t, value=v, x=x + dx, y=y + dy)
        sent += 1
        yield 0.15
    end = "ended by itself" if not _running(win, rna_id) else None
    for key, label in MODAL_ENDS:
        if end:
            break
        win.event_simulate(type=key, value='PRESS', x=x + 60, y=y + 8)
        win.event_simulate(type=key, value='RELEASE', x=x + 60, y=y + 8)
        yield 0.3
        if not _running(win, rna_id):
            end = f"ended by {label}"
    rec["modal"] = {"events": sent, "end": end or "still running after Esc, right click, Enter"}
    run.save()
    yield 0.5
    run.log("STEP_END settle")


# property values never varied: files and paths are ours or empty, and words that can mean writing,
# deleting files or the network (the operator's code was found safe with its defaults; keep it so)
RISKY_PROP = ("file", "path", "dir", "save", "export", "write", "overwrite", "url", "download", "upload",
              "network", "online", "server", "send", "quit", "delete_file", "remove_file")


def safe_variants(idname, limit=8):
    try:
        return variant_list(idname, limit)
    except Exception as exc:   # an add-on's property that can't be read: no variants, not a failure
        return {"error": str(exc).strip()[-200:]}


def variant_list(idname, limit):
    """Other values of the operator's own properties: each other item of an enum (static items only),
    each bool flipped. One value per property in turn, so 8 variants touch 8 properties first."""
    rna = run.op(idname).get_rna_type()
    per_prop = []
    for p in rna.properties:
        pid = p.identifier
        if pid == "rna_type" or p.is_hidden or p.is_readonly or any(w in pid.lower() for w in RISKY_PROP):
            continue
        if p.type == "BOOLEAN" and not getattr(p, "is_array", False):
            per_prop.append([{pid: not p.default}])
        elif p.type == "ENUM" and not p.is_enum_flag:
            vals = [{pid: i.identifier} for i in p.enum_items_static if i.identifier != p.default]
            if vals:
                per_prop.append(vals)
    out = []
    while len(out) < limit and any(per_prop):
        for vals in per_prop:
            if vals and len(out) < limit:
                out.append(vals.pop(0))
    return out


SAVED_FILE_CODE = r"\b(bpy\.data|blend_data)\.(filepath|is_saved)\b"


def wants_saved_file(cls):
    """The operator's code (or an add-on function it calls) asks whether the .blend is saved."""
    import re
    src = _source(cls) if cls else ""
    return any(re.search(SAVED_FILE_CODE, s) for s in [src, *called_sources(cls, src)]) if src else False


def empty_settings(cls):
    """The add-on's own settings that are empty and that the operator's code reads: a pointer to a scene
    or an object that is None ("master scene", "target object"), on the scene, the window manager or one
    level down in the add-on's property group. [(owner, identifier, label, fixed type)]"""
    src = _source(cls) if cls else ""
    if not src:
        return []
    text = "\n".join([src, *called_sources(cls, src)])
    found = []

    def scan(owner, label):
        for p in owner.bl_rna.properties:
            if not getattr(p, "is_runtime", False) or p.type != "POINTER":
                continue
            ident, kind = p.identifier, p.fixed_type.identifier
            if kind in ("Scene", "Object"):
                if getattr(owner, ident, None) is None and f".{ident}" in text:
                    found.append((owner, ident, f"{label}.{ident}", kind))
            elif label.count(".") < 1 and isinstance(getattr(owner, ident, None), bpy.types.PropertyGroup):
                scan(getattr(owner, ident), f"{label}.{ident}")
    for owner, label in ((bpy.context.scene, "scene"), (bpy.context.window_manager, "window_manager")):
        try:
            scan(owner, label)
        except Exception:
            pass
    return found


def fill_settings(found):
    """Set each empty setting as a user would pick it: the current scene, the active object. Returns the
    labels set ("window_manager.sync.master_scene = Scene")."""
    done = []
    for owner, ident, label, kind in found:
        # the standard cube rather than whatever object an earlier attempt left active (a one-face cube)
        value = bpy.context.scene if kind == "Scene" else (bpy.data.objects.get("Cube")
                                                           or bpy.context.view_layer.objects.active)
        try:
            setattr(owner, ident, value)
            done.append(f"{label} = {value.name}")
        except Exception:
            pass
    return done


def save_scene():
    """Save the scene as canary_scene.blend in the run folder (once), for operators that need a saved
    file ("save your file first", paths next to the .blend). False if it could not be saved."""
    if bpy.data.filepath:
        return True
    path = os.path.join(os.path.dirname(os.path.abspath(args.out)), "canary_scene.blend")
    try:
        bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    except Exception as exc:
        _scene_notes.setdefault("problems", []).append(f"save .blend: {str(exc).strip()[-200:]}")
        return False
    return bool(bpy.data.filepath)


def try_modes(idname):
    """Run the operator in its own editor if poll() passes there (editor from its keymap, its name or
    where its button is drawn), else in the first (mode, area) where poll() passes."""
    import traceback
    op = run.op(idname)
    cls = getattr(bpy.types, op.get_rna_type().identifier, None)
    py_poll = cls is not None and "poll" in own_methods(cls)
    tried = []
    poll_errors = {}   # error text -> [where]; poll() that raises in an editor area (not "no area")
    run.log(f"STEP_BEGIN try {idname}")
    found = None
    native, why = native_space(idname)
    attempts = [(m, None) for m in MODES]
    if native:
        # the Video Sequencer exists only in SEQUENCER mode; other editors are tried in object mode
        attempts.insert(0, ("SEQUENCER" if native == "SEQUENCE_EDITOR" else "OBJECT", native))
        if native == "SEQUENCE_EDITOR" and run.window() is not None:
            # tools that work on the preview (crop, transform) refuse the timeline-only view
            attempts.insert(1, (SEQ_PREVIEW, native))

    if args.mouse and run.window() is not None:
        # mouse tools live in the Video Sequencer or the 3D view: try those before the other modes
        # (a mouse over a dopesheet or an outliner gives them nothing to act on)
        early = [("SEQUENCER", None), (SEQ_PREVIEW, None), ("CAMERA_VIEW", None)]
        head = attempts[:len(attempts) - len(MODES)]   # the operator's own editor, if known
        rest = [a for a in attempts[len(head):] if a not in early and a[0] != "OBJECT"]
        attempts[:] = head + [("OBJECT", None)] + [a for a in early if a not in head] + rest

    def all_attempts():
        yield from attempts
        # last: the sequencer with only one type of strip selected ("all selected strips are images");
        # types read now, so strips made by the add-on's own operators (--setup) count
        if run.window() is not None:
            for t in strip_types():
                yield ONLY + t, (native if native == "SEQUENCE_EDITOR" else None)
        for m in STATE_MODES:
            if m != "ADDON_OBJECT" or _addon_objects:
                yield m, None

    def search():
        """(mode, area) where poll() passes, in order of the attempts; the mode is entered when yielded."""
        for mode, only in all_attempts():
            try:
                obj = enter_mode(mode)
            except Exception as exc:
                tried.append({"mode": mode, "error": str(exc).strip()[-200:]})
                continue
            passes = []
            for label, area in poll_contexts():
                if only and area != only:
                    continue
                ov, _ = run.override(area)
                if ov is None:
                    continue
                try:
                    with bpy.context.temp_override(**ov):
                        if op.poll():
                            passes.append(area)
                        elif py_poll and area:
                            # Blender prints an exception in poll() and answers False; call it directly to get it
                            try:
                                cls.poll(bpy.context)
                            except Exception:
                                poll_errors.setdefault(traceback.format_exc().strip(), []).append(f"{mode}/{area}")
                except Exception:
                    pass
            tried.append({"mode": mode, "object": obj, "poll_ok_in": [a or "(no area)" for a in passes]}
                         | ({"own_editor": only, "from": why} if only else {}))
            if passes:
                # prefer a real editor over "no area": operators usually expect one
                yield (mode, pick_area(passes, mode))
    places = search()
    found = next(places, None)
    saved = False
    if not found and not args.mouse and wants_saved_file(cls) and save_scene():
        # poll() refused everywhere, and its code asks about the saved .blend: once more, saved
        saved = True
        tried.append({"mode": "(scene saved as a .blend)"})
        places = search()
        found = next(places, None)
    settings = []
    if not found and not args.mouse:
        empty = empty_settings(cls)
        if empty:
            # poll() refused everywhere, and its code reads one of the add-on's settings that is empty
            # (a scene or object to work on): once more with it set as a user would
            settings = fill_settings(empty)
            if settings:
                tried.append({"mode": "(add-on settings: " + ", ".join(settings) + ")"})
                places = search()
                found = next(places, None)
    run.record({"step": "try", "status": "INFO", "tried": tried, "found": found,
                "own_editor": native, "own_editor_from": why} | ({"saved_file": True} if saved else {})
               | ({"addon_settings": settings} if settings else {}))
    run.log(f"STEP_END try {found}")
    if not found:
        run.log(f"STEP_BEGIN run {idname}")
        if poll_errors:
            text, where = max(poll_errors.items(), key=lambda kv: len(kv[1]))
            run.record({"step": "run", "op": idname, "status": "POLL_ERROR", "poll_raised_in": where[:20],
                        "detail": "Error: Python: " + text[-2500:]})
            run.log("STEP_END run POLL_ERROR")
            return
        run.record({"step": "run", "op": idname, "status": "POLL_FAILED",
                    "detail": "poll() failed in modes " + ", ".join(t["mode"] for t in tried)})
        run.log("STEP_END run POLL_FAILED")
        return
    yield 0.3
    fprops, fnote = file_props(idname)
    if args.mouse:
        # invoke() that does nothing here (CANCELLED: no strip under the mouse, no preview...) is
        # tried in the next places where poll() passes, up to 6 places
        done, earlier = set(), []
        first_mode = found[0]
        while found:
            if not state_retry_ok(first_mode, found[0]):
                found = next(places, None)
                continue
            if (found[1] in done and found[0] not in (SEQ_PREVIEW,) and not found[0].startswith(ONLY)
                    and found[0] not in STATE_MODES):
                found = next(places, None)
                continue
            done.add(found[1])
            yield from mouse_call(idname, found[1], {**fprops, **json.loads(args.props)}, fnote)
            rec = next((r for r in reversed(run.results) if r.get("step") == "run"), {})
            rec["object_mode"] = found[0]
            if native and found[1] == native:
                rec["own_editor"] = why
            if earlier:
                rec["cancelled_in"] = earlier[:]
            run.save()
            if rec.get("status") != "NOT_FINISHED" or len(earlier) >= 5:
                break
            earlier.append(f"{found[0]}/{found[1] or '(no area)'}")
            found = next(places, None)
            if found:
                yield 0.3
        return
    rec = run.call("run", idname, found[1], mode=args.mode, **fprops, **json.loads(args.props))
    invoke_first(rec, cls)
    rec["object_mode"] = found[0]
    if native and found[1] == native:
        rec["own_editor"] = why
    if fnote:
        rec["test_files"] = fnote
    if saved:
        rec["saved_file"] = True
    if settings:
        rec["addon_settings"] = settings
    run.save()
    if rec.get("status") == "NOT_FINISHED" and found[0] not in STATE_MODES:
        # did nothing on the standard scene ("needs two selected objects"): once more in the extra
        # states where poll() passes; the first one that does something is the result
        first = dict(rec)
        for mode, area in places:
            if mode not in RETRY_STATES.get(found[0], ()):
                continue
            yield 0.3
            r2 = run.call("run", idname, area, mode=args.mode, **fprops, **json.loads(args.props))
            invoke_first(r2, cls)
            r2.update(object_mode=mode, cancelled_in=[f"{found[0]}/{found[1] or '(no area)'}"])
            if fnote:
                r2["test_files"] = fnote
            run.save()
            if r2.get("status") != "NOT_FINISHED":
                break
        else:
            if run.results[-1] is not rec:
                run.record(first)   # nothing new: the result stays the standard scene's
    last = next((r for r in reversed(run.results) if r.get("step") == "run"), rec)
    if last.get("status") == "NOT_FINISHED" and not saved and wants_saved_file(cls) and save_scene():
        # did nothing, and its code asks about the saved .blend ("save your file first"): once more
        # in the same place with the scene saved in the run folder; nothing new -> the result stays
        first = dict(last)
        yield 0.3
        enter_mode(found[0])
        r3 = run.call("run", idname, found[1], mode=args.mode, **fprops, **json.loads(args.props))
        invoke_first(r3, cls)
        r3.update(object_mode=found[0], saved_file=True)
        if native and found[1] == native:
            r3["own_editor"] = why
        if fnote:
            r3["test_files"] = fnote
        run.save()
        if r3.get("status") == "NOT_FINISHED":
            run.record(first)
    last = next((r for r in reversed(run.results) if r.get("step") == "run"), rec)
    empty = [] if settings or last.get("status") != "NOT_FINISHED" else empty_settings(cls)
    if empty:
        # did nothing, and its code reads an empty add-on setting (no target scene/object picked yet):
        # once more in the same place with it set; nothing new -> the result stays
        first = dict(last)
        filled = fill_settings(empty)
        if filled:
            yield 0.3
            enter_mode(found[0])
            r4 = run.call("run", idname, found[1], mode=args.mode, **fprops, **json.loads(args.props))
            invoke_first(r4, cls)
            r4.update(object_mode=found[0], addon_settings=filled)
            if native and found[1] == native:
                r4["own_editor"] = why
            if fnote:
                r4["test_files"] = fnote
            if saved or first.get("saved_file"):
                r4["saved_file"] = True
            run.save()
            if r4.get("status") == "NOT_FINISHED":
                run.record(first)
    if not bpy.app.background and args.settle > 0:
        run.log(f"STEP_BEGIN settle {idname}")
        yield args.settle
        run.log("STEP_END settle")


# --- panels, menus, headers ------------------------------------------------------
def borrowed_area(space):
    """An area of this editor: an existing one, or the timeline turned into it (put back by restore())."""
    win = run.window()
    if win is None:
        return None, None
    ov, _ = run.override(space)
    if ov is not None:
        return ov, None
    area = next((a for a in win.screen.areas if a.ui_type == 'TIMELINE'), None) \
        or next((a for a in win.screen.areas if a.type == 'DOPESHEET_EDITOR'), None)
    if area is None:
        return None, None
    old = area.ui_type
    area.type = space
    ov, _ = run.override(space)

    def restore():
        try:
            area.ui_type = old
        except Exception:
            pass
    return ov, restore


def draw_pass(module, before):
    """draw() of everything the add-on draws, each in an area of its editor (SEQUENCER mode for the
    Video Sequencer, object mode otherwise). Errors are caught; a crash ends the pass at that item."""
    import drawcheck
    try:
        items = drawcheck.find(module, before)
    except Exception as exc:
        run.record({"step": "draw", "status": "ERROR", "detail": str(exc)[-1000:], "items": []})
        return
    out = []
    run.record({"step": "draw", "status": "INFO", "items": out, "count": len(items)})
    for it in items:
        mode = "SEQUENCER" if it["space"] == "SEQUENCE_EDITOR" else "OBJECT"
        run.log(f"STEP_BEGIN draw:{it['id']}")
        restore = None
        try:
            enter_mode(mode)
            if it["space"] == "SEQUENCE_EDITOR" or not it["space"]:
                ov, _ = run.override(it["space"])
            else:
                ov, restore = borrowed_area(it["space"])
            if ov is None:
                res = {"id": it["id"], "kind": it["kind"], "space": it["space"], "status": "NO_AREA",
                       "detail": f"no {it['space']} area"}
            else:
                with bpy.context.temp_override(**ov):
                    res = drawcheck.check(it, bpy.context)
        except Exception as exc:
            res = {"id": it["id"], "kind": it["kind"], "space": it["space"], "status": "NO_AREA",
                   "detail": f"could not prepare the editor: {str(exc).strip()[-300:]}"}
        finally:
            if restore:
                restore()
        res["mode"] = mode
        out.append(res)
        run.save()
        run.log(f"STEP_END draw:{it['id']} {res['status']}")
        yield 0.1
    try:
        enter_mode("OBJECT")
    except Exception:
        pass


# --- recipe (chain of steps) --------------------------------------------------
def run_recipe(module):
    import importlib.util
    from chain import Ctx, run_chain
    spec = importlib.util.spec_from_file_location("canary_recipe", os.path.abspath(args.recipe))
    recipe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recipe)
    ctx = Ctx(run, os.path.dirname(os.path.abspath(args.out)), module)
    crashed = [c for c in args.crashed.split(",") if c]
    yield from run_chain(run, ctx, recipe.STEPS, crashed, settle=getattr(recipe, "SETTLE", 2.0))


# --- scenario ---------------------------------------------------------------
def scenario():
    win = run.window()
    run.note("start", version=bpy.app.version_string, background=bpy.app.background,
             workspace=win.workspace.name if win else None,
             scene=bpy.context.scene.name,
             active=getattr(bpy.context.view_layer.objects.active, "name", None))
    yield 0.5

    before = all_operators()
    if args.draw:
        import drawcheck
        drawn_before = drawcheck.snapshot()
    run.log("STEP_BEGIN install")
    try:
        module, how, enabled, errors, manifest = install(args.addon)
    except Exception as exc:
        run.record({"step": "install", "status": "ERROR", "detail": str(exc)[-3000:]})
        run.log("STEP_END install ERROR")
        return
    run.record({"step": "install", "status": "OK" if enabled else "ERROR", "module": module,
                "how": how, "enabled": enabled, "enable_errors": errors,
                "addon_version": (manifest or {}).get("version")})
    run.log(f"STEP_END install {'OK' if enabled else 'ERROR'}")
    if not enabled:
        return
    yield 1.0

    run.log("STEP_BEGIN list")
    new_ops = sorted(all_operators() - before)
    infos = []
    for idname in new_ops:
        try:
            infos.append(operator_info(idname))
        except Exception as exc:
            infos.append({"id": idname, "error": str(exc)[-500:]})
    by_module = sum(1 for i in infos if (i.get("module") or "").startswith(module))
    run.record({"step": "list", "status": "OK", "count": len(infos),
                "count_from_addon_module": by_module, "operators": infos})
    run.log(f"STEP_END list OK ({len(infos)} operators)")
    yield 0.5

    if args.draw:
        yield from draw_pass(module, drawn_before)

    if args.recipe:
        yield from run_recipe(module)
    elif args.try_op:
        if args.setup:
            yield from run_setup(args.setup.split(","))
        yield from try_modes(args.try_op)
    elif args.run:
        if args.run not in new_ops:
            run.log(f"STEP_INFO run: {args.run} is not one of the add-on's operators")
        fprops, fnote = file_props(args.run) if args.run in new_ops else ({}, None)
        rec = run.call("run", args.run, args.area, mode=args.mode, **fprops, **json.loads(args.props))
        if fnote:
            rec["test_files"] = fnote
            run.save()
        if not bpy.app.background and args.settle > 0:
            # Deferred work (modal transforms, handlers, redraws) happens after the call returns.
            # A crash or console error here belongs to the operator above.
            run.log(f"STEP_BEGIN settle {args.run}")
            yield args.settle
            run.log("STEP_END settle")


run.start(scenario, first_interval=1.0)
