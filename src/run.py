"""Outer runner: start Blender as a separate process with a time limit and judge the result.

Plain Python (3.11+), no packages needed. One call = one Blender process with its own fresh
config folder, so runs never share add-ons or preferences.

    python src/run.py 5.3 addons/storypencil-1.2.0.zip
    python src/run.py 5.3 addons/storypencil-1.2.0.zip --gui --template 2D_Animation --op storypencil.setup --area VIEW_3D
    python src/run.py 4.5 tests/fixtures/canary_selftest.py --op canary_selftest.hang --timeout 15

It catches three kinds of failure:
  1. the operator raises            -> from result.json written by probe.py
  2. errors only printed to console -> Python tracebacks in the log between STEP markers
  3. Blender crashes or hangs       -> exit code / crash report / time limit
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "src", "probe.py")
TOOL_VERSION = "0.5.0"
# Where portable Blender builds live: blender/blender-<version>-<platform>/ (see README).
BLENDER_DIR = os.environ.get("ADDONCANARY_BLENDER_DIR") or os.path.join(ROOT, "blender")
WINDOWS = os.name == "nt"
WSL = not WINDOWS and "microsoft" in os.uname().release.lower()
PLATFORM, BLENDER_EXE = ("windows-x64", "blender.exe") if WINDOWS else ("linux-x64", "blender")

DEAD_PROXY = "http://127.0.0.1:9"   # port 9 (discard): connections fail at once
ICON = {"OK":"✅", "ERROR": "❌", "CONSOLE_ERROR": "❌", "POLL_ERROR": "❌", "CRASH": "💥", "TIMEOUT": "💥",
        "POLL_FAILED": "⚠️", "NO_AREA": "⚠️", "NOT_FINISHED": "⚠️", "NOT_RUN": "⚠️", "NO_WINDOW": "⚠️"}


class SetupError(Exception):
    """Something the user has to fix before a run (no Blender, no add-on file...). Plain words."""


def _natural(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


def find_blender(version):
    """'4.5' -> newest blender/blender-4.5*-<platform>/blender(.exe); or a path to the executable."""
    looks_like_path = any(c in version for c in "/\\") or version.lower().endswith(".exe")
    if os.path.isfile(version):
        return os.path.abspath(version)
    if looks_like_path:
        raise SetupError(f"Blender not found at {version}")
    dirs = sorted(glob.glob(os.path.join(BLENDER_DIR, f"blender-{version}*-{PLATFORM}")), key=_natural)
    exes = [os.path.join(d, BLENDER_EXE) for d in dirs if os.path.isfile(os.path.join(d, BLENDER_EXE))]
    if exes:
        return exes[-1]
    series = ".".join(version.split(".")[:2])
    raise SetupError(
        f"Blender {version} not found: no folder blender-{version}*-{PLATFORM} with {BLENDER_EXE} in {BLENDER_DIR}\n"
        f"  Download the portable archive (.zip on Windows, .tar.xz on Linux; not the installer) from\n"
        f"  https://download.blender.org/release/Blender{series}/ and unpack it into that folder,\n"
        f"  or pass the executable: --old PATH / --new PATH, or the folder: --blender-dir DIR.\n"
        f"  To download it this way: python tools/get_blender.py {series}")


def check_addon(path):
    """Raise SetupError in plain words if `path` does not look like a Blender add-on."""
    name = os.path.basename(path)
    if not os.path.exists(path):
        raise SetupError(f"Add-on file not found: {path}")
    if os.path.isdir(path):
        raise SetupError(f"{name} is a folder. Pass the add-on .zip (or a single-file .py add-on).")
    low = path.lower()
    if low.endswith(".py"):
        src = open(path, encoding="utf-8", errors="replace").read()
        if "bl_info" not in src or "def register" not in src:
            raise SetupError(f"{name} is not a Blender add-on: a single-file add-on needs bl_info and register().")
        return
    if not low.endswith(".zip"):
        raise SetupError(f"{name}: expected an add-on .zip (or .py), got {os.path.splitext(name)[1] or 'no extension'}.")
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            manifest = next((n for n in names if n.endswith("blender_manifest.toml")), None)
            if manifest:
                import tomllib
                try:
                    man = tomllib.loads(z.read(manifest).decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as e:
                    raise SetupError(f"{name}: blender_manifest.toml cannot be read ({e}).")
                if not man.get("id"):
                    raise SetupError(f"{name}: blender_manifest.toml has no id.")
                return
            legacy = [n for n in names if (n.count("/") == 1 and n.endswith("/__init__.py"))
                      or (n.count("/") == 0 and n.endswith(".py"))]
            if any("bl_info" in z.read(n).decode("utf-8", "replace") for n in legacy):
                return
            inner = [n for n in names if n.lower().endswith(".zip")]
    except zipfile.BadZipFile:
        raise SetupError(f"{name} is not a valid zip archive (damaged or not fully downloaded?).")
    hint = (f" It contains another archive ({inner[0]}): unpack that one and pass it." if inner else
            " Is this a source repository archive rather than the add-on itself?")
    raise SetupError(f"{name} is not a Blender add-on: no blender_manifest.toml (extension) and no "
                     f"__init__.py with bl_info (legacy add-on).{hint}")


# --- no paths of this computer in reports --------------------------------------
def _path_re(p):
    """A folder as a regex: either slash, whole path components only (/tmp must not match reports/tmp)."""
    p = p.rstrip("\\/")
    lead = r"[\\/]+" if p[:1] in ("\\", "/") else ""
    parts = [re.escape(x) for x in re.split(r"[\\/]+", p) if x]
    return re.compile(r"(?<![\w.-])" + lead + r"[\\/]+".join(parts) + r"(?![\w.-])(?:[\\/]+)?", re.I)


_SCRUB = [(_path_re(ROOT), ""), (_path_re(tempfile.gettempdir()), "<temp>/"),
          (_path_re(os.path.expanduser("~")), "~/")]
_SCRUB_BLENDER = {}   # BLENDER_DIR (it can change with --blender-dir) -> its rule, or None inside the project


def _scrub_rules():
    """The rules above, plus the folder of the portable builds when it is outside the project
    (--blender-dir D:/blender: Blender's own files in tracebacks)."""
    d = BLENDER_DIR
    if d not in _SCRUB_BLENDER:
        inside = _SCRUB[0][0].match(os.path.abspath(d)) is not None
        _SCRUB_BLENDER[d] = None if inside else (_path_re(os.path.abspath(d)), "<blender-dir>/")
    extra = _SCRUB_BLENDER[d]
    return _SCRUB[:1] + [extra] + _SCRUB[1:] if extra else _SCRUB


def scrub(obj):
    """Copy of obj with this computer's folders made relative: <project>/x -> x, home -> ~, temp -> <temp>,
    the folder of the portable builds (when outside the project) -> <blender-dir>."""
    if isinstance(obj, str):
        for rx, rep in _scrub_rules():
            obj = rx.sub(rep.replace("\\", "\\\\"), obj)
        return obj
    if isinstance(obj, dict):
        return {scrub(k): scrub(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [scrub(v) for v in obj]
    return obj


# --- console log ------------------------------------------------------------
STEP_RE = re.compile(r"^STEP_(BEGIN|END) (\S+)")
CRASH_MARKERS = ("EXCEPTION_ACCESS_VIOLATION", "Error   : EXCEPTION", "Segmentation fault")


def parse_log(text):
    """Split the console log into sections by STEP markers and find Python tracebacks.

    Returns (sections, tracebacks): sections is a list of [step, first_line, last_line];
    each traceback is {"step": ..., "text": ...}. Lines outside any step belong to "(outside)".
    """
    lines = text.splitlines()
    step_at = []          # step name for every line
    current = "(outside)"
    for line in lines:
        m = STEP_RE.match(line)
        if m and m.group(1) == "BEGIN":
            current = m.group(2)
        step_at.append(current)
        if m and m.group(1) == "END":
            current = "(outside)"
    tracebacks = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("Traceback (most recent call last)"):
            j = i + 1
            while j < len(lines) and (lines[j].startswith((" ", "\t")) or not lines[j].strip()):
                j += 1
            end = min(j + 1, len(lines))   # the "SomeError: message" line
            tracebacks.append({"step": step_at[i], "text": "\n".join(lines[i:end]).strip()})
            i = end
        else:
            i += 1
    return step_at, tracebacks


_FRAME_RE = re.compile(r'^\s*File "[^"]*", line \d+, in (\S+)', re.M)
UI_DRAW_FUNCS = {"draw", "draw_header", "draw_header_preset", "draw_item", "draw_ls"}


def ui_draw_error(text):
    """A traceback from drawing a panel, menu or header (its first frame is draw(), or Blender's
    draw_ls that calls functions appended to its menus): Blender redraws the editors while an
    operator runs, but such an error belongs to the panel. The draw check reports it on its own."""
    frames = _FRAME_RE.findall(text)
    return bool(frames) and frames[0] in UI_DRAW_FUNCS


def last_step(text):
    """The step that was running (or had just ended) when the log stopped."""
    begun = [m.group(2) for m in (STEP_RE.match(l) for l in text.splitlines()) if m and m.group(1) == "BEGIN"]
    return begun[-1] if begun else None


def crash_in_log(path, markers=CRASH_MARKERS):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:   # WSL reading /mnt/<drive> while Blender writes: ENODATA now and then; next poll retries
        return False
    return any(m in text for m in markers)


# Blender could not open its window (e.g. Blender 4.5 under WSLg: the graphics driver refuses the
# context). The process then hangs until the time limit; it says nothing about the add-on.
NO_WINDOW_MARKERS = ("EGL_BAD_MATCH", "The Wayland connection broke", "Unable to open a display")


def is_crash_exit(code):
    # Windows NTSTATUS crash codes are >= 0xC0000000 (e.g. 0xC0000005 access violation).
    return code is not None and (code < 0 or code >= 0xC0000000)


def kill_tree(proc):
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:   # Blender was started in its own session (start_new_session=True): kill the group
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proc.wait(10)
    except subprocess.TimeoutExpired:
        proc.kill()


# --- one run ----------------------------------------------------------------
def run_once(version, addon, gui=False, template=None, op=None, area=None, mode="EXEC_DEFAULT",
             props=None, settle=3.0, timeout=60, out_root=None, label=None, try_modes=False,
             probe_args=None, idle_timeout=None, blender_args=None):
    # Short folder names: Windows paths over 260 characters break Blender (an add-on's bundled wheels
    # are unpacked deep inside config/). The operator name is in summary.json, not in the path.
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
    root = out_root or os.path.join(ROOT, "reports", "tmp", "runs")
    out_dir = os.path.join(root, label or f"{version}-{'gui' if gui else 'bg'}-{stamp}")
    if os.path.exists(out_dir):
        out_dir += f"-{stamp}"
    config = os.path.join(out_dir, "config")
    os.makedirs(config)
    result_json = os.path.join(out_dir, "result.json")
    log_path = os.path.join(out_dir, "console.log")

    cmd = [find_blender(version)]
    if not gui:
        cmd += ["--background", "--factory-startup"]
    if template:
        cmd += ["--app-template", template]
    cmd += list(blender_args or [])
    cmd += ["--python", PROBE, "--", "--addon", os.path.abspath(addon), "--out", result_json,
            "--settle", str(settle)]
    if op:
        cmd += ["--try" if try_modes else "--run", op, "--mode", mode, "--props", json.dumps(props or {})]
        if area:
            cmd += ["--area", area]
    cmd += list(probe_args or [])

    env = dict(os.environ, BLENDER_USER_RESOURCES=config, PYTHONUNBUFFERED="1")
    if not os.environ.get("ADDONCANARY_ALLOW_NETWORK"):
        # No network for the add-on: a proxy that nothing listens on. Python's urllib, requests and
        # most HTTP clients honour these variables, also in code our danger check does not see.
        env.update({k: DEAD_PROXY for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
                                            "http_proxy", "https_proxy", "all_proxy")})
        env.update(NO_PROXY="", no_proxy="")
    if WSL and gui:
        env.pop("WAYLAND_DISPLAY", None)   # WSLg's Wayland drops Blender 4.5 windows; its X server works
    crash_txt = os.path.join(tempfile.gettempdir(), "blender.crash.txt")
    t0 = time.time()
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=out_dir,
                                start_new_session=not WINDOWS)
        timed_out = crash_seen = no_window = False
        last_size, last_change = 0, t0
        # Poll instead of a plain wait: with a window, a crash opens a "Blender has stopped
        # working" dialog and the process stays alive until someone clicks. So we watch the log
        # for the crash report, give it a moment to finish writing blender.crash.txt, then kill.
        while proc.poll() is None:
            if time.time() - t0 > timeout:
                timed_out = True
                break
            if idle_timeout:
                try:
                    size = os.path.getsize(log_path)
                except OSError:
                    size = last_size
                if size != last_size:
                    last_size, last_change = size, time.time()
                elif time.time() - last_change > idle_timeout:
                    timed_out = True   # nothing printed for too long: one step hangs
                    break
            if not crash_seen and crash_in_log(log_path):
                crash_seen = time.time()
            if crash_seen and time.time() - crash_seen > 2:
                break
            if gui and not no_window and crash_in_log(log_path, NO_WINDOW_MARKERS):
                no_window = time.time()
            if no_window and time.time() - no_window > 3:
                break
            time.sleep(0.3)
        if proc.poll() is None:
            kill_tree(proc)
        code = proc.returncode
    seconds = round(time.time() - t0, 1)

    text = open(log_path, encoding="utf-8", errors="replace").read()
    try:
        records = json.load(open(result_json, encoding="utf-8"))
    except (OSError, ValueError):
        records = []
    by_step = {r.get("step"): r for r in records}

    # Crash = crash exit code, a crash report in the log, or the process ended before probe.py
    # wrote its final result (e.g. raise(SIGSEGV) on Windows exits with code 3 and no report).
    finished = "RESULT_WRITTEN" in text
    crash_marker = any(m in text for m in CRASH_MARKERS)
    if crash_marker:
        timed_out = False  # a crash dialog kept the process alive; it is a crash, not a hang
    crashed = crash_marker or (not timed_out and (is_crash_exit(code) or not finished))
    no_window = bool(no_window) and not finished and not crash_marker
    if no_window:
        timed_out = crashed = False
    crash_stack = None
    if crashed and os.path.exists(crash_txt) and os.path.getmtime(crash_txt) >= t0 - 1:
        shutil.copy(crash_txt, os.path.join(out_dir, "blender.crash.txt"))
        crash_stack = [l.strip() for l in open(crash_txt, errors="replace") if "blender::" in l][:8]

    _, tracebacks = parse_log(text)
    install = by_step.get("install", {})
    listing = by_step.get("list", {})
    ran = by_step.get("run")

    # Verdict for the operator that was asked to run.
    verdict = None
    if op:
        op_tbs = [t for t in tracebacks if t["step"] in ("run", "settle") and not ui_draw_error(t["text"])]
        if no_window:
            mark = next((m for m in NO_WINDOW_MARKERS if m in text), "")
            verdict = {"status": "NO_WINDOW", "detail": f"Blender could not open a window on this machine ({mark})"}
        elif timed_out:
            verdict = {"status": "TIMEOUT", "detail": f"no exit within {timeout}s (or silent for {idle_timeout}s), killed",
                       "during": last_step(text)}
        elif crashed:
            verdict = {"status": "CRASH", "detail": (f"exit code {code} ({code:#x})" if code is not None else "")
                       + ("" if finished else ", ended before writing the result"),
                       "during": last_step(text), "stack": crash_stack}
        elif ran is None:
            verdict = {"status": "NOT_RUN", "detail": "probe did not reach the run step"}
        else:
            verdict = {"status": ran["status"], "detail": ran.get("detail")}
            if ran["status"] == "OK" and op_tbs:
                verdict = {"status": "CONSOLE_ERROR", "detail": op_tbs[0]["text"][-1500:],
                           "count": len(op_tbs)}

    summary = {
        "version": version, "gui": gui, "template": template, "addon": addon,
        "exit_code": code, "timed_out": timed_out, "crashed": crashed, "no_window": no_window, "seconds": seconds,
        "blender_version": by_step.get("start", {}).get("version"),
        "install": {k: install.get(k) for k in ("status", "how", "module", "enabled", "enable_errors", "detail")},
        "operators": listing.get("operators", []),
        "op": op, "area": area, "verdict": verdict,
        "last_step": last_step(text), "crash_stack": crash_stack, "finished": finished,
        "try": by_step.get("try"), "run_record": ran, "draw": by_step.get("draw"),
        "setup_statuses": [r.get("status") for r in records if r.get("step") == "setup"] or None,
        "console_tracebacks": tracebacks,
        "dir": out_dir,
    }
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1, ensure_ascii=False)
    return summary


def print_summary(s):
    print(f"\n=== Blender {s['blender_version'] or s['version']} "
          f"({'window' if s['gui'] else 'background'}) · {os.path.basename(s['addon'])} · {s['seconds']}s")
    ins = s["install"]
    print(f"install: {ins.get('status')} ({ins.get('how')}, {ins.get('module')})"
          + (f" {ins.get('enable_errors') or ins.get('detail')}" if ins.get("status") != "OK" else ""))
    ops = s["operators"]
    print(f"operators added by the add-on: {len(ops)}")
    for o in ops:
        passes = [k for k, v in o.get("poll", {}).items() if v is True]
        errs = [f"{k}: {v}" for k, v in o.get("poll", {}).items() if isinstance(v, str) and v.startswith("poll error")]
        print(f"  {o['id']:<45} {o.get('kind', '?'):<12} poll ok in: {', '.join(passes) or '—'}"
              + (f"  !! {errs[0]}" if errs else ""))
    v = s["verdict"]
    if v:
        print(f"run {s['op']}" + (f" in {s['area']}" if s['area'] else "") + f": {ICON.get(v['status'], '?')} {v['status']}")
        if v.get("during"):
            print(f"  during step: {v['during']}")
        for line in (v.get("stack") or []):
            print(f"  {line}")
        if v.get("detail") and v["status"] != "OK":
            detail = v["detail"] if isinstance(v["detail"], str) else json.dumps(v["detail"])
            print("  " + detail.strip().replace("\n", "\n  ")[-1200:])
    other = [t for t in s["console_tracebacks"] if t["step"] not in ("run", "settle")]
    if other:
        steps = sorted({t["step"] for t in other})
        print(f"console tracebacks outside the run step: {len(other)} in {', '.join(steps)}"
              + (" (in 'list' = some poll() raised while we checked it outside its editor)" if "list" in steps else ""))
    print(f"files: {s['dir']}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version", help="4.5 or 5.3 (matches blender\\blender-<version>*)")
    ap.add_argument("addon", help="extension zip, legacy add-on zip or .py")
    ap.add_argument("--gui", action="store_true", help="real window instead of --background")
    ap.add_argument("--template", help="app template, e.g. 2D_Animation")
    ap.add_argument("--op", help="operator to execute, e.g. storypencil.setup")
    ap.add_argument("--area", help="area to run it in, e.g. VIEW_3D (window only)")
    ap.add_argument("--mode", default="EXEC_DEFAULT")
    ap.add_argument("--props", default="{}", help="operator properties as JSON")
    ap.add_argument("--settle", type=float, default=3.0)
    ap.add_argument("--timeout", type=float, default=60)
    a = ap.parse_args()
    try:
        find_blender(a.version)
        check_addon(os.path.abspath(a.addon))
    except SetupError as e:
        sys.exit(f"error: {e}")
    s = run_once(a.version, a.addon, a.gui, a.template, a.op, a.area, a.mode, json.loads(a.props),
                 a.settle, a.timeout)
    print_summary(s)


if __name__ == "__main__":
    main()
