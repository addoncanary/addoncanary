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
    (r"(^|\.)(export|import)|_(export|import)$", "imports or exports files"),
    (r"\.(save|read|open)_|\.link_append$|\.path_open$", "opens or saves files"),
    (r"url_open|doc_", "opens a website"),
    (r"quit|window_close|\.delete$", "closes Blender or windows"),
    (r"addon_|keyconfig_|theme_install|copy_prev_settings|recover_auto_save", "changes Blender settings"),
]
# By meaning: what the operator's own class code does.
DANGER_CODE = [
    (r"\bos\.(remove|unlink|rmdir|removedirs|rename|replace)\(|\bshutil\.(rmtree|move)\(", "deletes or moves files"),
    (r"\bopen\([^\n]*,\s*['\"](w|a|wb|ab|w\+|x)['\"]", "writes files"),
    (r"render\.(render|opengl)\(", "renders and writes images"),
    (r"wm\.(save_mainfile|save_as_mainfile|save_userpref)\(", "saves .blend or preferences"),
    (r"wm\.(quit_blender|window_close)\(|\bsys\.exit\(", "closes Blender"),
    (r"\burllib\b|\brequests\.|\bhttp\.client\b|\bsocket\.|\bwebbrowser\b|wm\.url_open\(", "uses the network or a browser"),
    (r"\bsubprocess\b|\bos\.system\(|\bos\.startfile\(", "starts other programs"),
]


def danger_reasons(idname, cls):
    import inspect
    import re
    found = [why for pat, why in DANGER_NAMES if re.search(pat, idname)]
    try:
        src = inspect.getsource(cls) if cls else ""
    except (OSError, TypeError):
        src = ""
    found += [why for pat, why in DANGER_CODE if re.search(pat, src)]
    return sorted(set(found))


def poll_contexts():
    """Contexts to check poll() in: no override, and every area type of the main window."""
    ctxs = [("(no area)", None)]
    win = run.window()
    if win:
        for t in sorted({a.type for a in win.screen.areas}):
            ctxs.append((t, t))
    return ctxs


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
        "danger": danger_reasons(idname, cls),
        "label": rna.name,
        "class": rna.identifier,
        "module": getattr(cls, "__module__", None),
        "kind": kind,
        "methods": sorted(methods),
        "options": sorted(getattr(cls, "bl_options", ()) or ()),
        "props": [p.identifier for p in rna.properties if p.identifier != "rna_type"],
        "poll": poll,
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
# The last ones are a Grease Pencil object (object, edit, draw mode) and the 3D view looking through
# the camera. They come last, so operators that find a mode earlier always run the same way.
MODES = ["OBJECT", "EDIT", "SCULPT", "VERTEX_PAINT", "WEIGHT_PAINT", "TEXTURE_PAINT", "POSE",
         "GP_OBJECT", "GP_EDIT", "GP_DRAW", "CAMERA_VIEW"]
GP_MODE_SET = {"GP_OBJECT": None, "GP_EDIT": "EDIT", "GP_DRAW": "PAINT_GREASE_PENCIL"}


def make_active(obj):
    vl = bpy.context.view_layer
    if vl.objects.active and vl.objects.active.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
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


def enter_mode(mode):
    obj = standard_object(mode)
    make_active(obj)
    if mode == "CAMERA_VIEW":
        camera_view()
    elif mode in GP_MODE_SET:
        if GP_MODE_SET[mode]:
            bpy.ops.object.mode_set(mode=GP_MODE_SET[mode])
    elif mode != "OBJECT":
        bpy.ops.object.mode_set(mode=mode)
    return obj.name


def pick_area(passes):
    """Where to run when poll() passes in several areas: a real editor over "no area"."""
    return next((a for a in passes if a), None)


def run_setup(ops):
    """Run the add-on's own operators that worked on the standard scene, so the state they
    create (an object, a preset, a scene) exists. Errors here are not the target's."""
    for idname in [o for o in ops if o]:
        op = run.op(idname)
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
                run.call("setup", idname, pick_area(passes))
                yield 0.3
                break
    try:
        enter_mode("OBJECT")
    except Exception:
        pass


def try_modes(idname):
    """Find the first (mode, area) where poll() passes and run the operator there."""
    op = run.op(idname)
    tried = []
    run.log(f"STEP_BEGIN try {idname}")
    found = None
    for mode in MODES:
        try:
            obj = enter_mode(mode)
        except Exception as exc:
            tried.append({"mode": mode, "error": str(exc).strip()[-200:]})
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
        tried.append({"mode": mode, "object": obj, "poll_ok_in": [a or "(no area)" for a in passes]})
        if passes:
            # prefer a real editor over "no area": operators usually expect one
            found = (mode, pick_area(passes))
            break
    run.record({"step": "try", "status": "INFO", "tried": tried, "found": found})
    run.log(f"STEP_END try {found}")
    if not found:
        run.log(f"STEP_BEGIN run {idname}")
        run.record({"step": "run", "op": idname, "status": "POLL_FAILED",
                    "detail": "poll() failed in modes " + ", ".join(t["mode"] for t in tried)})
        run.log("STEP_END run POLL_FAILED")
        return
    yield 0.3
    rec = run.call("run", idname, found[1], mode=args.mode, **json.loads(args.props))
    rec["object_mode"] = found[0]
    run.save()
    if not bpy.app.background and args.settle > 0:
        run.log(f"STEP_BEGIN settle {idname}")
        yield args.settle
        run.log("STEP_END settle")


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

    if args.recipe:
        yield from run_recipe(module)
    elif args.try_op:
        if args.setup:
            yield from run_setup(args.setup.split(","))
        yield from try_modes(args.try_op)
    elif args.run:
        if args.run not in new_ops:
            run.log(f"STEP_INFO run: {args.run} is not one of the add-on's operators")
        run.call("run", args.run, args.area, mode=args.mode, **json.loads(args.props))
        if not bpy.app.background and args.settle > 0:
            # Deferred work (modal transforms, handlers, redraws) happens after the call returns.
            # A crash or console error here belongs to the operator above.
            run.log(f"STEP_BEGIN settle {args.run}")
            yield args.settle
            run.log("STEP_END settle")


run.start(scenario, first_interval=1.0)
