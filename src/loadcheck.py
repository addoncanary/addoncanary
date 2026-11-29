"""Load check, the way blender-addon-check does it: install, enable, poll() every operator,
disable, enable again. No buttons pressed. Used to count which regressions a load check misses.

    python src/loadcheck.py addons/x.zip [addons/y.zip ...] [--versions 4.5 5.3]

Outside Blender this file starts Blender (background, factory startup, fresh config folder) and
runs itself inside it. Verdict per version: LOADS (no errors anywhere), or what went wrong.
"""
import json
import os
import sys

try:
    import bpy  # noqa: F401
    INSIDE = True
except ImportError:
    INSIDE = False


def inside():
    import addon_utils
    import tomllib
    import traceback
    import zipfile
    import bpy

    path = sys.argv[sys.argv.index("--") + 1]
    res = {"install": None, "enabled": False, "poll": {}, "poll_errors": [], "reenable": None, "errors": []}
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith("blender_manifest.toml"))
        man = tomllib.loads(z.read(name).decode("utf-8"))
    module = f"bl_ext.user_default.{man['id']}"
    before = {f"{c}.{n}" for c in dir(bpy.ops) if not c.startswith("_") for n in dir(getattr(bpy.ops, c))}
    print("LOADCHECK_STEP install", flush=True)
    try:
        bpy.ops.extensions.package_install_files(filepath=path, repo="user_default", enable_on_install=True)
        res["install"] = "OK"
    except Exception:
        res["install"] = "ERROR"
        res["errors"].append(traceback.format_exc()[-1500:])
    res["enabled"] = module in bpy.context.preferences.addons
    if res["enabled"]:
        print("LOADCHECK_STEP poll", flush=True)
        after = {f"{c}.{n}" for c in dir(bpy.ops) if not c.startswith("_") for n in dir(getattr(bpy.ops, c))}
        for oid in sorted(after - before):
            c, n = oid.split(".", 1)
            try:
                res["poll"][oid] = bool(getattr(getattr(bpy.ops, c), n).poll())
            except Exception as exc:
                res["poll_errors"].append(f"{oid}: {str(exc).strip()[-300:]}")
        print("LOADCHECK_STEP reenable", flush=True)
        errs = []
        try:
            addon_utils.disable(module, default_set=True, handle_error=lambda e: errs.append(repr(e)))
            addon_utils.enable(module, default_set=True, handle_error=lambda e: errs.append(repr(e)))
        except Exception:
            errs.append(traceback.format_exc()[-1500:])
        res["reenable"] = "OK" if not errs and module in bpy.context.preferences.addons else "ERROR"
        res["errors"] += errs
    print("LOADCHECK_RESULT " + json.dumps(res), flush=True)


def outside():
    import argparse
    import subprocess
    import tempfile
    import zipfile
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import run as runner
    from run import SetupError, check_addon, find_blender, parse_log

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="loadcheck", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("addons", nargs="+", help="extension .zip files")
    ap.add_argument("--versions", nargs="+", default=["4.5", "5.3"], help="Blender versions or executables")
    ap.add_argument("--blender-dir", metavar="DIR", help="folder with portable Blender builds (default: blender/)")
    a = ap.parse_args()
    try:
        if a.blender_dir:
            runner.BLENDER_DIR = os.path.abspath(a.blender_dir)
        for v in a.versions:
            find_blender(v)
        for addon in a.addons:
            check_addon(os.path.abspath(addon))
            if not addon.lower().endswith(".zip") or not any(
                    n.endswith("blender_manifest.toml") for n in zipfile.ZipFile(addon).namelist()):
                raise SetupError(f"{os.path.basename(addon)}: the load check supports extensions "
                                 "(.zip with blender_manifest.toml) only")
    except SetupError as e:
        sys.exit(f"error: {e}")

    for addon in a.addons:
        for v in a.versions:
            with tempfile.TemporaryDirectory(prefix="canary-load-") as cfg:
                env = dict(os.environ, BLENDER_USER_RESOURCES=cfg, PYTHONUNBUFFERED="1")
                p = subprocess.run([find_blender(v), "--background", "--factory-startup", "--python",
                                    os.path.abspath(__file__), "--", os.path.abspath(addon)],
                                   env=env, capture_output=True, timeout=300, cwd=cfg)
            text = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
            line = next((l for l in text.splitlines() if l.startswith("LOADCHECK_RESULT ")), None)
            r = json.loads(line.split(" ", 1)[1]) if line else {"install": "NO_RESULT", "errors": []}
            _, tbs = parse_log(text)
            r["console_tracebacks"] = [t["text"][-800:] for t in tbs]
            r["exit_code"] = p.returncode
            ok = (r.get("install") == "OK" and r.get("enabled") and r.get("reenable") == "OK"
                  and not r.get("poll_errors") and not r["errors"] and not tbs and p.returncode == 0)
            r["verdict"] = "LOADS" if ok else "PROBLEM"

            npoll = len(r.get("poll", {}))
            print(f"{os.path.basename(addon):45} {v}: {r['verdict']:8} install={r.get('install')} "
                  f"enabled={r.get('enabled')} ops={npoll} poll_errors={len(r.get('poll_errors', []))} "
                  f"reenable={r.get('reenable')} tracebacks={len(tbs)} exit={p.returncode}", flush=True)
            for e in r.get("poll_errors", []) + r["errors"] + r["console_tracebacks"]:
                print("    " + e.replace("\n", "\n    "))


if __name__ == "__main__":
    if INSIDE:
        inside()
    else:
        outside()
