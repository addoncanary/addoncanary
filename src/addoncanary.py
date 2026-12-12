"""AddonCanary: run every operator of one add-on in two Blender versions and show what broke.

    python src/addoncanary.py path/to/your-addon.zip
    python src/addoncanary.py your-addon.zip --versions 4.5 5.3 --timeout 30
    python src/addoncanary.py your-addon.zip --blender-dir D:/blender
    python src/addoncanary.py your-addon.zip --old C:/b/4.5/blender.exe --new C:/b/5.3/blender.exe

Portable Blender builds are looked up in blender/blender-<version>*-windows-x64/ (or -linux-x64/);
another folder: --blender-dir DIR or the ADDONCANARY_BLENDER_DIR environment variable.

Per version:
  1. listing: install the add-on in a fresh Blender, list its operators (poll, kind, danger);
  2. standard pass: every operator in its own Blender process on a standard scene, trying modes
     and editors until poll() passes (dangerous operators are not run); an operator that worked is
     run again with up to 8 other values of its enum and bool properties (--variants);
  3. recipe pass (if recipes/<add-on id>.py exists): a chain of steps in one Blender with a
     window; after a crash Blender is restarted and the chain goes on without the crashed step.
Then both versions are compared; the report goes to the console and to reports/<id>-<date>.md,
.html (one file for a browser) and .json. Errors in the new version get a 💡 fix hint when the Python
API diff of the two builds explains them (src/apidiff.py; the API of each build is read once and
cached), and the add-on's code is searched for names removed in the new version (src/codescan.py,
"Found in the code"); --no-hints skips both.
With --expect FILE the result is also checked against a hand-made table (see tests/expected/).
"""
import sys

if sys.version_info < (3, 11):
    sys.exit(f"AddonCanary needs Python 3.11 or newer (this is {sys.version.split()[0]}).")

import argparse  # noqa: E402
import datetime  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
import tomllib  # noqa: E402
import zipfile  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apidiff  # noqa: E402
import codescan  # noqa: E402
import htmlreport  # noqa: E402
import run as runner  # noqa: E402
from run import (ROOT, TOOL_VERSION, SetupError, check_addon, find_blender, last_step,  # noqa: E402
                 parse_log, run_once, scrub)

# --- statuses ----------------------------------------------------------------
GROUP = {  # status -> ok / fail / crash / warn
    "OK": "ok",
    "ERROR": "fail", "CONSOLE_ERROR": "fail", "POLL_ERROR": "fail", "MISSING": "fail", "RECIPE_ERROR": "warn",
    "DRAW_ERROR": "fail",
    "CRASH": "crash", "TIMEOUT": "crash",
}
ICON = {"ok": "✅", "fail": "❌", "crash": "💥", "warn": "⚠️"}
WHY = {  # plain words for ⚠️ and errors
    "POLL_FAILED": "poll() did not pass in any mode/area",
    "POLL_ERROR": "poll() raised an error and never passed",
    "NO_AREA": "needed editor area is missing",
    "NOT_FINISHED": "did nothing with default values (needs a dialog or some state)",
    "NEEDS_INPUT": "needs the user (did nothing with a simulated mouse, or no window)",
    "SKIPPED_DANGER": "skipped as dangerous",
    "SKIPPED": "recipe condition not met",
    "NOT_RUN": "did not get to the operator",
    "NOT_TESTED": "not tested",
    "RECIPE_ERROR": "recipe error (our side)",
    "MISSING": "operator is gone in this version",
    "CONSOLE_ERROR": "returned OK, but Python errors in the console",
    "TIMEOUT": "Blender hung (killed by time limit)",
    "CRASH": "Blender crashed",
    "DRAW_ERROR": "draw() raised an error or drew a missing property/operator",
    "POLL_FALSE": "poll() is False on the standard scene (not shown, not drawn)",
    "FILE_DIALOG": "options of a file dialog (drawn only while that dialog is open)",
    "ABSENT": "not registered in this version",
    "NO_WINDOW": "Blender could not open a window on this machine (not tested here)",
}
# when one operator is tested by several recipe steps, the worst one counts
SEVERITY = ["CRASH", "TIMEOUT", "ERROR", "CONSOLE_ERROR", "POLL_ERROR", "MISSING", "OK", "NOT_FINISHED",
            "POLL_FAILED", "NO_AREA", "NEEDS_INPUT", "SKIPPED_DANGER", "RECIPE_ERROR",
            "SKIPPED", "NOT_RUN", "NO_WINDOW", "NOT_TESTED"]


def group(status):
    return GROUP.get(status, "warn")


def icon(status):
    return ICON[group(status)]


def worst(results):
    return min(results, key=lambda r: SEVERITY.index(r["status"]) if r["status"] in SEVERITY else 99)


# --- error text -----------------------------------------------------------------
FILE_LINE = re.compile(r'File "([^"]+)", line (\d+)')


def _file_name(path):
    """File name from a path of either OS (a report made on Windows can be rebuilt on Linux)."""
    return re.split(r"[\\/]", path)[-1]


def short_error(detail, addon_dirs=("bl_ext", "addons", "extensions")):
    """Last line of a traceback + the add-on's own file:line, e.g. "synchro.py:716"."""
    if not detail:
        return "", None
    text = detail if isinstance(detail, str) else json.dumps(detail)
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    msg = next((l for l in reversed(lines) if not l.startswith(("File ", "Traceback", "^", "~", "Location:"))),
               lines[-1] if lines else "")
    where = None
    for path, line in FILE_LINE.findall(text):
        p = path.replace("\\", "/")
        if any(f"/{d}/" in p for d in addon_dirs) or p.startswith("<"):
            where = f"{_file_name(path)}:{line}"
    if where is None:
        hits = FILE_LINE.findall(text)
        if hits:
            where = f"{_file_name(hits[-1][0])}:{hits[-1][1]}"
    msg = re.sub(r"^Error: Python: ", "", msg)
    return msg[:300], where


# --- add-on info ------------------------------------------------------------------
def addon_info(path):
    info = {"file": os.path.basename(path), "id": os.path.splitext(os.path.basename(path))[0],
            "name": None, "version": None}
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            m = next((n for n in z.namelist() if n.endswith("blender_manifest.toml")), None)
            if m:
                man = tomllib.loads(z.read(m).decode("utf-8"))
                info.update(id=man.get("id"), name=man.get("name"), version=man.get("version"))
    return info


def find_recipe(addon_id):
    p = os.path.join(ROOT, "recipes", f"{addon_id}.py")
    return p if os.path.exists(p) else None


def recipe_flags(path):
    """GUI / TEMPLATE constants of a recipe without importing it (it needs bpy)."""
    src = open(path, encoding="utf-8").read()
    gui = re.search(r"^GUI\s*=\s*(True|False)", src, re.M)
    tpl = re.search(r"^TEMPLATE\s*=\s*['\"]([^'\"]+)['\"]", src, re.M)
    return (gui.group(1) == "True") if gui else True, tpl.group(1) if tpl else None


# --- passes ------------------------------------------------------------------------
def say(msg):
    print(msg, flush=True)


def listing_pass(version, addon, out_root, timeout, gui=False):
    s = run_once(version, addon, gui=gui, timeout=max(timeout, 60), out_root=out_root,
                 label=f"{version}-list" + ("-gui" if gui else ""), probe_args=["--draw"])
    return s


def draw_results(s):
    """Per-item draw() results of a listing run; a crash during one item marks that item."""
    items = list((s.get("draw") or {}).get("items") or [])
    step = s.get("last_step") or ""
    if (s["crashed"] or s["timed_out"]) and step.startswith("draw:"):
        did = step[len("draw:"):]
        if not any(i["id"] == did for i in items):
            items.append({"id": did, "status": "TIMEOUT" if s["timed_out"] else "CRASH",
                          "detail": f"exit code {s['exit_code']}", "stack": s.get("crash_stack")})
    return items


def drawn_in(items):
    """operator -> editor whose panel/menu/header draws a button for it (first one found)."""
    where = {}
    for i in items:
        for op in i.get("ops") or []:
            if i.get("space"):
                where.setdefault(op, i["space"])
    return where


def std_result(s):
    v = s["verdict"] or {"status": "NOT_RUN"}
    rec = s.get("run_record") or {}
    return {"status": v["status"], "detail": v.get("detail"), "stack": v.get("stack"),
            "mode": rec.get("object_mode"), "area": rec.get("area"), "own_editor": rec.get("own_editor"),
            "test_files": rec.get("test_files"), "mouse": mouse_note(rec), "saved_file": rec.get("saved_file"),
            "addon_settings": rec.get("addon_settings"),
            "seconds": s["seconds"], "dir": s["dir"], "during": v.get("during"),
            "setup_statuses": s.get("setup_statuses")}


def mouse_note(rec):
    """'simulated mouse over the active strip (COLOR), modal: ended by Esc' for a --mouse run."""
    if not rec.get("mouse"):
        return None
    m = rec.get("modal")
    return f"simulated mouse {rec['mouse']}" + (f", modal: {m['end']}" if m else "")


class Progress:
    """Operators done / planned in both versions, and a rough time left from the pace so far."""
    def __init__(self):
        self.t0, self.total, self.done = time.time(), 0, 0

    def tick(self):
        self.done += 1

    def text(self):
        if not self.done or not self.total:
            return ""
        left = (time.time() - self.t0) / self.done * max(0, self.total - self.done)
        if self.done >= self.total:
            return f"[all: {self.done}/{self.total}]"
        return f"[all: {self.done}/{self.total}, ~{round(left)} s left]" if left < 90 else \
            f"[all: {self.done}/{self.total}, ~{round(left / 60)} min left]"


PROGRESS = Progress()


def say_result(oid, r, prefix="    "):
    where = f" in {r.get('mode')}/{r.get('area') or '(no area)'}" if r.get("mode") else ""
    if r.get("own_editor"):
        where += f" (its editor, by {r['own_editor']})"
    if r.get("saved_file"):
        where += " (scene saved as a .blend)"
    if r.get("addon_settings"):
        where += f" (add-on settings: {', '.join(r['addon_settings'])})"
    if r.get("test_files"):
        where += f" with our {r['test_files']}"
    if r.get("mouse"):
        where += f" ({r['mouse']})"
    if r.get("hung_once"):
        where += " (second try: Blender hung on the first)"
    say(f"{prefix}{icon(r['status'])} {oid:<45} {r['status']}{where}  {PROGRESS.text()}".rstrip())


def again_if_hung(run, label, timeout):
    """run(label) -> result; a TIMEOUT is run once more (run folder <label>h).
    Blender now and then hangs at start or while a window opens, more often when several run at once
    (an operator that takes 2 s hit the 30 s limit once in each of three runs of 40 add-ons). An operator
    that really hangs hangs again and keeps its TIMEOUT."""
    r = run(label)
    if r["status"] != "TIMEOUT":
        return r
    again = run(label + "h")
    if again["status"] != "TIMEOUT":
        again["hung_once"], again["limit"] = True, timeout
        return again
    r["hung_twice"] = True
    return r


def in_parallel(fn, items):
    """{item: fn(item)}, WINDOW_JOBS at a time (each fn call runs its own Blender processes)."""
    if WINDOW_JOBS > 1 and len(items) > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=WINDOW_JOBS) as pool:
            return dict(zip(items, pool.map(fn, items)))
    return {x: fn(x) for x in items}


def standard_pass(version, addon, ops, out_root, timeout, settle, gui=False, setup_ops=None, prefer=None,
                  variant_lists=None):
    """One Blender process per operator, cube scene, modes tried until poll() passes.

    gui=True: with a window (for add-ons that register nothing in --background).
    Then every operator whose poll() failed is tried once more after the add-on's own operators
    that worked (they create the state it needs: an object, a preset). setup_ops: that list; the
    new version gets the old version's list, so both run the same chain. prefer: operator -> editor
    where its button is drawn (tried first if its keymap and name don't tell). Returns (results, setup_ops).
    Run folders are numbered (<version>-s01...), short enough for Windows paths."""
    results = {}
    prefer = prefer or {}
    num = {o["id"]: n for n, o in enumerate(ops, 1)}

    def extra(oid):
        return ["--prefer", prefer[oid]] if oid in prefer else []

    def run_std(oid, label, pa, mouse=False, window_retry=True, props=None):
        return again_if_hung(lambda lab: run_std_once(oid, lab, pa, mouse, window_retry, props), label, timeout)

    def run_std_once(oid, label, pa, mouse=False, window_retry=True, props=None):
        if mouse:
            # INVOKE with a simulated mouse: needs a window and Blender's event simulation
            s = run_once(version, addon, gui=True, op=oid, try_modes=True, settle=max(settle, 1.0),
                         timeout=timeout, out_root=out_root, label=label + "m", probe_args=pa + ["--mouse"],
                         blender_args=["--enable-event-simulate"])
            r = std_result(s)
            if r["status"] == "NOT_FINISHED":
                r.update(status="NEEDS_INPUT", detail=f"with a simulated mouse it did nothing ({r.get('detail')})")
            return r
        s = run_once(version, addon, gui=gui, op=oid, try_modes=True, settle=settle, timeout=timeout,
                     out_root=out_root, label=label, probe_args=pa, props=props)
        r = std_result(s)
        return crash_retry(oid, label, pa, r, props) if window_retry else r

    def crash_retry(oid, label, pa, r, props=None):
        if r["status"] == "CRASH" and not gui:
            # Some Blender code crashes only without a window (e.g. adding a scene strip in 5.3):
            # what a user sees is the run with a window.
            w = std_result(run_once(version, addon, gui=True, op=oid, try_modes=True, settle=max(settle, 1.0),
                                    timeout=timeout, out_root=out_root, label=label + "w", probe_args=pa,
                                    props=props))
            if w["status"] == "NO_WINDOW":   # no window on this machine: the crash without one stays
                r["no_window_retry"] = w.get("detail")
                return r
            if w["status"] != "CRASH":
                w["background_crash"] = clean_stack(r.get("stack"))[:1]
                return w
            r["crash_with_window"] = True
        return r
    mouse = set()   # operators run with INVOKE and a simulated mouse (also in the retry below)
    early = {}      # --jobs > 1: the background runs, done first, several at a time
    if JOBS > 1 and not gui:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        todo = [o["id"] for o in ops if not o.get("danger") and o.get("kind") not in ("invoke-only", "modal")]
        if todo:
            say(f"    {len(todo)} background runs, {JOBS} at a time ...")
        with ThreadPoolExecutor(max_workers=JOBS) as pool:
            futures = {pool.submit(run_std, oid, f"{version}-s{num[oid]:02d}", extra(oid), window_retry=False): oid
                       for oid in todo}
            step = max(1, len(todo) // 5)
            for k, f in enumerate(as_completed(futures), 1):
                early[futures[f]] = f.result()
                PROGRESS.tick()
                if k % step == 0 and k < len(todo):
                    say(f"    ... {k}/{len(todo)} of this pass done  {PROGRESS.text()}")
    def needs_invoke(o, r):
        return ("invoke" in (o.get("methods") or [])
                and (r["status"] == "NOT_FINISHED"
                     or (r["status"] == "NEEDS_INPUT" and str(r.get("detail") or "").startswith("needs its invoke()"))))
    win = {}   # the runs with a window, done ahead several at a time (WINDOW_JOBS > 1)
    if WINDOW_JOBS > 1 and early:
        def win_run(o):
            oid, label = o["id"], f"{version}-s{num[o['id']]:02d}"
            if o.get("kind") in ("invoke-only", "modal"):
                return {"mouse": run_std(oid, label, extra(oid), mouse=True)}
            r = crash_retry(oid, label, extra(oid), early[oid])
            return {"first": r, "mouse": run_std(oid, label, extra(oid), mouse=True) if needs_invoke(o, r) else None}
        todo_w = [o for o in ops if not o.get("danger") and (o.get("kind") in ("invoke-only", "modal") or (
            o["id"] in early and (early[o["id"]]["status"] == "CRASH" or needs_invoke(o, early[o["id"]]))))]
        if todo_w:
            say(f"    {len(todo_w)} runs with a window, {WINDOW_JOBS} at a time ...")
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=WINDOW_JOBS) as pool:
                win = {o["id"]: x for o, x in zip(todo_w, pool.map(win_run, todo_w))}
    for o in ops:
        oid = o["id"]
        label = f"{version}-s{num[oid]:02d}"
        if o.get("danger"):
            results[oid] = {"status": "SKIPPED_DANGER", "detail": "; ".join(o["danger"])}
        elif o.get("kind") in ("invoke-only", "modal"):
            mouse.add(oid)
            results[oid] = win[oid]["mouse"] if oid in win else run_std(oid, label, extra(oid), mouse=True)
        else:
            if oid in win:
                results[oid] = win[oid]["first"]
            elif oid in early:   # a crash without a window is run again with one
                results[oid] = crash_retry(oid, label, extra(oid), early[oid])
            else:
                results[oid] = run_std(oid, label, extra(oid))
            r = results[oid]
            if needs_invoke(o, r):
                # execute() alone did nothing (or failed for lack of invoke()): once more as a user
                # starts it, with invoke() and the mouse over its editor
                m = win[oid]["mouse"] if oid in win and win[oid]["mouse"] is not None else run_std(oid, label, extra(oid), mouse=True)
                if m["status"] not in ("NEEDS_INPUT", "NOT_FINISHED", "POLL_FAILED", "NOT_RUN", "NO_AREA", "NO_WINDOW"):
                    mouse.add(oid)
                    results[oid] = m
        if oid not in early:
            PROGRESS.tick()
        say_result(oid, results[oid])
    if setup_ops is None:
        setup_ops = [oid for oid, r in results.items() if r["status"] == "OK" and oid not in mouse]
    # Other property values: each one in its own fresh Blender on the standard scene, like the default run
    # (one process for all of them let an earlier value change the scene of the next one). The old
    # version picks them (the listing's list); the new version runs the old version's list.
    todo = []
    for o in ops:
        oid, r = o["id"], results.get(o["id"]) or {}
        if VARIANTS and not gui and oid not in mouse and r.get("status") == "OK" and not r.get("setup"):
            lst = variant_lists.get(oid) if variant_lists is not None else o.get("variants")
            lst = lst[:VARIANTS] if isinstance(lst, list) else []
            r["variant_list"], r["variants"] = lst, []
            todo += [(oid, i, v) for i, v in enumerate(lst)]
    if todo:
        say(f"  other property values: {len(todo)} runs of {len({t[0] for t in todo})} operators that worked ...")
        if variant_lists is None:   # the old version: its runs and (about) as many in the new version
            PROGRESS.total += 2 * len(todo)

        def one(t):
            oid, i, v = t
            x = run_std(oid, f"{version}-v{num[oid]:02d}{i}", extra(oid), props=v)
            x["props"] = v
            return t, x
        if JOBS > 1:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=JOBS) as pool:
                done = list(pool.map(one, todo))
        else:
            done = [one(t) for t in todo]
        for (oid, i, v), x in sorted(done, key=lambda d: (d[0][0], d[0][1])):
            PROGRESS.tick()
            results[oid]["variants"].append(x)
            if group(x["status"]) != "ok":
                say(f"    {icon(x['status'])} {oid} ({props_text(v)}): {x['status']}  {PROGRESS.text()}")
        say(f"    done  {PROGRESS.text()}")
    def where(x):
        # repeat each setup operator in the mode and area where it ran in this version
        r = results.get(x) or {}
        return f"{x}@{r['mode']}@{r.get('area') or ''}" if r.get("mode") else x
    retry = [oid for oid, r in results.items() if r["status"] in ("POLL_FAILED", "POLL_ERROR")]
    if retry and setup_ops:
        say(f"  poll() failed: again after the add-on's own operators ({', '.join(setup_ops)}):")
        runs = in_parallel(lambda oid: run_std(oid, f"{version}-t{num[oid]:02d}",
                                               ["--setup", ",".join(map(where, [x for x in setup_ops if x != oid]))]
                                               + extra(oid), mouse=oid in mouse),
                           [oid for oid in retry if [x for x in setup_ops if x != oid]])
        for oid in retry:
            chain = [x for x in setup_ops if x != oid]
            if not chain:
                continue
            r = runs[oid]
            if r["status"] in ("POLL_FAILED", "POLL_ERROR") or (r.get("during") or "").startswith("setup"):
                # still no state for it, or a setup operator crashed: the first result stays
                results[oid]["after_setup"] = r["status"] + (" during setup" if r["status"] not in ("POLL_FAILED", "POLL_ERROR") else "")
                say(f"    {icon(results[oid]['status'])} {oid:<45} still {results[oid]['status']}"
                    + ("" if r["status"] in ("POLL_FAILED", "POLL_ERROR") else f" (setup {r['status']})"))
                continue
            r["setup"] = chain
            results[oid] = r
            say_result(oid, r)
    # did nothing on the standard scene ("no boolean cutter", "no brushstrokes yet"): once more after the
    # add-on's own operators. Counts only if every one of them worked here too, so a difference is the
    # operator's own, not one of a setup operator that broke in this version.
    idle = [oid for oid, r in results.items() if r["status"] == "NOT_FINISHED" and oid not in mouse]
    if idle and setup_ops:
        say("  did nothing: again after the add-on's own operators:")
        runs = in_parallel(lambda oid: run_std(oid, f"{version}-u{num[oid]:02d}",
                                               ["--setup", ",".join(map(where, [x for x in setup_ops if x != oid]))]
                                               + extra(oid)),
                           [oid for oid in idle if [x for x in setup_ops if x != oid]])
        for oid in idle:
            chain = [x for x in setup_ops if x != oid]
            if not chain:
                continue
            r = runs[oid]
            setup_bad = [x for x in r.get("setup_statuses") or [] if x != "OK"]
            if (r["status"] in ("NOT_FINISHED", "POLL_FAILED", "POLL_ERROR", "NEEDS_INPUT", "NOT_RUN", "NO_AREA")
                    or (r.get("during") or "").startswith("setup") or setup_bad):
                results[oid]["after_setup"] = (r["status"] if not setup_bad and not (r.get("during") or "").startswith("setup")
                                               else f"setup did not work here ({', '.join(setup_bad) or r['status']})")
                say(f"    {icon(results[oid]['status'])} {oid:<45} still {results[oid]['status']}")
                continue
            r["setup"] = chain
            r["after_nothing"] = True
            results[oid] = r
            say_result(oid, r)
    return results, setup_ops


def recipe_pass(version, addon, recipe, out_root, timeout):
    """Run the recipe chain; restart after a crash/hang without the crashed step."""
    gui, template = recipe_flags(recipe)
    crashed = {}          # step id -> {"status", "detail", "stack", "attempt"}
    attempts = []
    for attempt in range(1, 30):
        s = run_once(version, addon, gui=gui, template=template, timeout=600, idle_timeout=timeout,
                     out_root=out_root, label=f"{version}-recipe-{attempt}",
                     probe_args=["--recipe", recipe, "--crashed", ",".join(crashed)])
        try:
            records = json.load(open(os.path.join(s["dir"], "result.json"), encoding="utf-8"))
        except (OSError, ValueError):
            records = []
        text = open(os.path.join(s["dir"], "console.log"), encoding="utf-8", errors="replace").read()
        _, tbs = parse_log(text)
        attempts.append({"attempt": attempt, "records": records, "tracebacks": tbs, "summary": s})
        if not (s["crashed"] or s["timed_out"]):
            break
        step = last_step(text) or ""
        sid = step.split(":")[1] if step.startswith("c:") else None
        status = "TIMEOUT" if s["timed_out"] else "CRASH"
        if sid is None or sid in crashed:
            say(f"    {ICON['crash']} {status} outside a recipe step ({step or 'before the chain'}), stopping")
            crashed[f"(outside: {step})"] = {"status": status, "attempt": attempt}
            break
        crashed[sid] = {"status": status, "attempt": attempt, "stack": s.get("crash_stack"),
                        "detail": f"exit code {s['exit_code']}" + (" (killed)" if s["timed_out"] else ""),
                        "during": step}
        say(f"    {ICON['crash']} {status} during step {step}; restarting without it")
    return collect_recipe(attempts, crashed)


def collect_recipe(attempts, crashed):
    """Per-step results: each step is taken from the first run that got to it."""
    plan = next((r for a in attempts for r in a["records"] if r.get("step") == "chain_plan"), {"steps": []})
    steps = {}
    for st in plan["steps"]:
        sid = st["id"]
        res = dict(st)
        if sid in crashed and crashed[sid]["status"] in ("CRASH", "TIMEOUT"):
            res.update(status=crashed[sid]["status"], detail=crashed[sid].get("detail"),
                       stack=crashed[sid].get("stack"), during=crashed[sid].get("during"))
            a = attempts[crashed[sid]["attempt"] - 1]
            main = next((r for r in a["records"] if r.get("step") == f"c:{sid}"), None)
            if main:
                res["returned"] = main.get("status")   # e.g. returned OK, then crashed in settle
            res["console"] = [t["text"] for t in a["tracebacks"] if t["step"].startswith(f"c:{sid}")]
            steps[sid] = res
            continue
        for a in attempts:
            if crashed.get(sid, {}).get("attempt") == a["attempt"]:
                continue
            main = next((r for r in a["records"] if r.get("step") == f"c:{sid}"), None)
            if main is None:
                continue
            own = [t["text"] for t in a["tracebacks"] if t["step"] in (f"c:{sid}", f"c:{sid}:settle")]
            hooks = [t["text"] for t in a["tracebacks"]
                     if t["step"].startswith(f"c:{sid}:") and t["step"] != f"c:{sid}:settle"]
            res.update(status=main["status"], detail=main.get("detail"), info=main.get("info"),
                       attempt=a["attempt"], console=own, hook_console=hooks)
            if main["status"] == "OK" and own:
                res.update(status="CONSOLE_ERROR", detail=own[0][-1500:], console_count=len(own))
            if st["kind"] == "check" and main["status"] == "OK" and own:
                res["status"] = "ERROR"
            after = next((r for r in a["records"] if r.get("step") == f"c:{sid}:after"), None)
            if after:
                res["after"] = after.get("info") or after.get("detail")
            break
        res.setdefault("status", "NOT_RUN")
        steps[sid] = res
    problems = [{"step": r["step"], "detail": r.get("detail")} for a in attempts[:1] for r in a["records"]
                if r.get("status") in ("ERROR", "RUNNER_CRASH") and r.get("step", "").count(":") >= 2
                or r.get("status") == "RUNNER_CRASH"]
    return {"steps": steps, "crashed": crashed, "attempts": len(attempts),
            "runs": [a["summary"]["dir"] for a in attempts], "recipe_problems": problems,
            "seconds": round(sum(a["summary"]["seconds"] for a in attempts), 1)}


JOBS = 1   # --jobs: background standard-scene runs at the same time
WINDOW_JOBS = int(os.environ.get("ADDONCANARY_WINDOW_JOBS", "1"))   # runs with a window (and retries) at the same time
VARIANTS = 8   # --variants: other property values per operator that worked


def run_version(version, addon, recipe, out_root, timeout, settle, no_standard, setup_ops=None, variant_lists=None):
    say(f"\n== Blender {version}")
    t0 = time.time()
    lst = listing_pass(version, addon, out_root, timeout)
    ops = lst["operators"]
    say(f"  installed: {lst['install'].get('status')} · Blender {lst['blender_version']} · {len(ops)} operators")
    gui = False
    if lst["install"].get("status") == "OK" and not ops:
        # Some add-ons register nothing in --background (e.g. `if bpy.app.background: return`).
        # Without this the report would say "0 operators, all fine".
        lst_gui = listing_pass(version, addon, out_root, timeout, gui=True)
        if lst_gui["install"].get("status") == "OK" and lst_gui["operators"]:
            lst, ops, gui = lst_gui, lst_gui["operators"], True
            settle = max(settle, 1.0)
        say(f"  0 operators without a window; with a window: {len(lst_gui['operators'])} operators")
    # progress: this version's operators, and as many again for the new version until its listing tells
    PROGRESS.total = PROGRESS.done + len(ops) * (2 if setup_ops is None else 1) + sum(
        len(x) for x in (variant_lists or {}).values() if isinstance(x, list))
    draws = draw_results(lst)
    if draws:
        say(f"  panels, menus, headers: {len(draws)} · "
            + ", ".join(f"{k} {sum(d['status'] == k for d in draws)}" for k in sorted({d['status'] for d in draws})))
    out = {"version": version, "blender_version": lst["blender_version"], "install": lst["install"],
           "operators": {o["id"]: o for o in ops}, "standard": {}, "recipe": None, "gui": gui, "draw": draws}
    if lst["install"].get("status") != "OK":
        return out
    if not no_standard:
        say("  standard scene, one process per operator" + (", with a window:" if gui else ":"))
        out["standard"], out["setup_ops"] = standard_pass(version, addon, ops, out_root, timeout, settle,
                                                          gui=gui, setup_ops=setup_ops, prefer=drawn_in(draws),
                                                          variant_lists=variant_lists)
    if recipe:
        say(f"  recipe {os.path.basename(recipe)}:")
        out["recipe"] = recipe_pass(version, addon, recipe, out_root, timeout)
        for sid, r in out["recipe"]["steps"].items():
            say(f"    {icon(r['status'])} {sid:<22} {r.get('op') or r.get('label') or r['kind']:<45} {r['status']}")
    out["seconds"] = round(time.time() - t0, 1)
    return out


# --- merge + compare ------------------------------------------------------------------
def final_results(v):
    """One result per operator: the recipe if it tested it (and did not end in ⚠️), else the standard scene."""
    res = {}
    rsteps = (v["recipe"] or {}).get("steps", {})
    for oid in v["operators"]:
        std = v["standard"].get(oid)
        tests = [dict(r, step=sid) for sid, r in rsteps.items() if r.get("kind") == "test" and r.get("op") == oid]
        rec = worst(tests) if tests else None
        if rec and (group(rec["status"]) != "warn" or not std or group(std["status"]) == "warn"):
            pick = dict(rec, source="recipe", steps=[t["step"] for t in tests])
        elif std:
            pick = dict(std, source="standard scene")
        else:
            pick = {"status": "NOT_TESTED", "source": None}
        msg, where = short_error(pick.get("detail")) if group(pick["status"]) in ("fail",) else ("", None)
        pick["error"], pick["where"] = msg, where
        res[oid] = pick
    return res


def compare(old, new):
    if "NO_WINDOW" in (old, new):   # not tested in one version: nothing to compare
        return ""
    go, gn = group(old), group(new)
    bad = ("fail", "crash")
    if go == "ok" and gn in bad:
        return "REGRESSION"
    if go == "ok" and gn == "warn":
        return "suspicious"
    if go in bad and gn in bad:
        return "broken in both"
    if go in bad and gn == "ok":
        return "fixed"
    if go == "warn" and gn in bad:
        return "fails in new (old not tested)"
    return ""


def _err_key(r):
    """What a failure looks like, for comparing two failures: group + error text without numbers."""
    msg = r.get("error")
    if msg is None:
        msg = short_error(r.get("detail"))[0] if group(r.get("status")) == "fail" else ""
    return group(r.get("status")), re.sub(r"0x[0-9A-Fa-f]+|\d+", "#", msg or "")


INPUT_PATTERNS = (
    r"'NoneType' object (has no attribute|is not (iterable|subscriptable))",   # the thing it works on is not there
    r"(''|``|\"\")",                                                             # an empty name in the message
    r"index \d+ out of range, size 0",                                            # an empty collection
    r"JSONDecodeError",                                                          # an empty string where text is read
)


def looks_like_missing_input(old, new):
    """"Broken in both" with the same error, and the error reads like the operator got nothing to work on
    (a None, an empty name, an empty list, an empty string): run with default values and no setup, so
    probably not an API change. A guess from the message only; the report says so."""
    if _err_key(old) != _err_key(new):
        return False
    msg = new.get("error") or ""
    return bool(msg) and any(re.search(p, msg) for p in INPUT_PATTERNS)


def refine(comp, old, new, hint=None):
    """"broken in both", but the new version fails another way, and that way is a removed name (it has
    a 💡 hint) or a crash: shown apart, it is a regression hidden behind an older error. Other
    differences (the add-on's own logic, an API the old version doesn't have yet) stay "broken in both"."""
    if comp != "broken in both" or _err_key(old) == _err_key(new):
        return comp
    if hint or (group(new.get("status")) == "crash" and group(old.get("status")) != "crash"):
        return "fails differently"
    return comp


def fix_hint(api, *results):
    """💡 text for an error in the new version, from the API diff; None if the diff can't explain it."""
    if not api:
        return None
    texts = []
    for r in results:
        if r and group(r.get("status")) in ("fail", "crash"):
            for x in (r.get("detail"), r.get("error")):
                if x:
                    texts.append(x if isinstance(x, str) else json.dumps(x))
    return apidiff.hint(api, "\n".join(texts)) if texts else None


def draw_rows(runs, versions, api):
    """Panels, menus, headers and menu items: draw() in the old vs the new version."""
    old, new = versions
    by = {v: {d["id"]: d for d in runs[v].get("draw") or []} for v in versions}
    rows = []
    for did in sorted(set(by[old]) | set(by[new])):
        res = {}
        for v in versions:
            d = dict(by[v].get(did) or {"status": "ABSENT"})
            d["status"] = {"ERROR": "DRAW_ERROR"}.get(d["status"], d["status"])
            d["error"], d["where"] = short_error(d.get("detail")) if group(d["status"]) == "fail" else ("", None)
            res[v] = d
        any_ = res[new] if res[new]["status"] != "ABSENT" else res[old]
        h = fix_hint(api, res[new])
        comp = "" if "ABSENT" in (res[old]["status"], res[new]["status"]) else \
            refine(compare(res[old]["status"], res[new]["status"]), res[old], res[new], h)
        row = {"id": did, "kind": any_.get("kind"), "space": any_.get("space"), old: res[old], new: res[new],
               "compare": comp}
        if h:
            row["hint"] = h
        rows.append(row)
    return rows


def props_text(props):
    return ", ".join(f"{k}={v!r}" for k, v in (props or {}).items())


def variant_rows(runs, versions, api):
    """--variants: the same operator with other property values, old vs new. Only operators whose default
    values ran OK in the old version have them; the new version ran the old version's list."""
    old, new = versions
    rows = []
    for oid, a in runs[old]["standard"].items():
        b = runs[new]["standard"].get(oid) or {}
        bv = {json.dumps(x.get("props"), sort_keys=True): x for x in b.get("variants") or []}
        for x in a.get("variants") or []:
            y = bv.get(json.dumps(x.get("props"), sort_keys=True))
            if y is None:   # the new version didn't get to it: its default run failed, or it crashed earlier
                y = {"status": "NOT_RUN", "detail": "the new version did not run this value"
                     + (" (the default values already fail)" if group(b.get("status")) in ("fail", "crash") else "")}
            res = {}
            for v, r in ((old, x), (new, y)):
                r = dict(r)
                r["error"], r["where"] = short_error(r.get("detail")) if group(r["status"]) == "fail" else ("", None)
                res[v] = r
            h = fix_hint(api, res[new])
            row = {"op": oid, "props": x.get("props"), old: res[old], new: res[new],
                   "compare": refine(compare(res[old]["status"], res[new]["status"]), res[old], res[new], h)
                   if y.get("status") not in ("NOT_RUN", "NOT_APPLICABLE") else ""}
            if h:
                row["hint"] = h
            rows.append(row)
    return rows


def build_report(addon, info, versions, runs, expect_path, api=None, scan=None):
    old, new = versions
    finals = {v: final_results(runs[v]) for v in versions}
    ids = sorted(set(finals[old]) | set(finals[new]))
    rows = []
    for oid in ids:
        a = finals[old].get(oid) or {"status": "MISSING", "source": None, "error": "", "where": None}
        b = finals[new].get(oid) or {"status": "MISSING", "source": None, "error": "", "where": None}
        sa = runs[old]["standard"].get(oid) or {"status": "NOT_TESTED"}
        sb = runs[new]["standard"].get(oid) or {"status": "NOT_TESTED"}
        h = fix_hint(api, b, sb)
        row = {"op": oid, old: a, new: b, "compare": refine(compare(a["status"], b["status"]), a, b, h),
               "standard": {old: sa["status"], new: sb["status"],
                            "compare": refine(compare(sa["status"], sb["status"]), sa, sb, fix_hint(api, sb))}}
        if h:
            row["hint"] = h
        if row["compare"] == "broken in both" and looks_like_missing_input(a, b):
            row["missing_input"] = True
        rows.append(row)
    checks = []
    rec_old = (runs[old]["recipe"] or {}).get("steps", {})
    rec_new = (runs[new]["recipe"] or {}).get("steps", {})
    for sid in list(dict.fromkeys(list(rec_old) + list(rec_new))):
        a, b = rec_old.get(sid, {"status": "NOT_RUN"}), rec_new.get(sid, {"status": "NOT_RUN"})
        if (a.get("kind") or b.get("kind")) == "check":
            c = {"id": sid, "label": a.get("label") or b.get("label"), old: a, new: b,
                 "compare": compare(a["status"], b["status"])}
            h = fix_hint(api, b)
            if h:
                c["hint"] = h
            checks.append(c)
    draws = draw_rows(runs, versions, api)
    variants = variant_rows(runs, versions, api)
    summary = {}
    for v in versions:
        cnt = {"ok": 0, "fail": 0, "crash": 0, "warn": 0}
        for r in rows:
            cnt[group(r[v]["status"])] += 1
        summary[v] = cnt
    why = {}
    for r in rows:
        for v in versions:
            if group(r[v]["status"]) == "warn":
                why[WHY.get(r[v]["status"], r[v]["status"])] = why.get(WHY.get(r[v]["status"], r[v]["status"]), 0) + 1
    report = {
        "tool": f"AddonCanary {TOOL_VERSION}", "date": datetime.date.today().isoformat(),
        "addon": info, "versions": {v: runs[v]["blender_version"] for v in versions},
        "summary": {"operators": len(rows), "per_version": summary,
                    "regressions": sum(r["compare"] == "REGRESSION" for r in rows),
                    "suspicious": sum(r["compare"] == "suspicious" for r in rows),
                    "broken_in_both": sum(r["compare"] in ("broken in both", "fails differently") for r in rows),
                    "fails_differently": sum(r["compare"] == "fails differently" for r in rows),
                    "broken_in_both_missing_input": sum(bool(r.get("missing_input")) for r in rows),
                    "regressions_standard_scene_only": sum(r["standard"]["compare"] == "REGRESSION" for r in rows),
                    "regressions_with_hint": sum(r["compare"] == "REGRESSION" and "hint" in r for r in rows),
                    "variants": {"ran": sum(group(x[versions[0]]["status"]) != "warn" for x in variants),
                                 "operators": len({x["op"] for x in variants}),
                                 "regressions": sum(x["compare"] == "REGRESSION" for x in variants),
                                 "regressed_operators": len({x["op"] for x in variants if x["compare"] == "REGRESSION"}),
                                 "broken_in_both": sum(x["compare"] in ("broken in both", "fails differently")
                                                       for x in variants)},
                    "warn_reasons": why,
                    "draw": {"items": len(draws),
                             "regressions": sum(d["compare"] == "REGRESSION" for d in draws),
                             "broken_in_both": sum(d["compare"] in ("broken in both", "fails differently") for d in draws),
                             "per_version": {v: {g: sum(group(d[v]["status"]) == g for d in draws)
                                                 for g in ("ok", "fail", "crash", "warn")} for v in versions}}},
        "draw": draws, "variants": variants,
        "hints": ({"from": f"Python API diff {api['old']} → {api['new']}"} if api else None),
        "operators": rows, "checks": checks,
        "install": {v: runs[v]["install"] for v in versions},
        "gui": {v: runs[v].get("gui", False) for v in versions},
        "recipe": {v: {k: (runs[v]["recipe"] or {}).get(k) for k in ("attempts", "crashed", "runs", "seconds", "recipe_problems")}
                   for v in versions},
        "seconds": {v: runs[v].get("seconds") for v in versions},
    }
    if scan:
        mark_seen(scan, report, versions)
        report["code_scan"] = scan
        sure = [i for i in scan["items"] if i["sure"]]
        report["summary"]["code_scan"] = {
            "sure": len(sure), "sure_places": sum(len(i["where"]) for i in sure),
            "possible": len(scan["items"]) - len(sure),
            "possible_places": sum(len(i["where"]) for i in scan["items"] if not i["sure"]),
            "not_seen_in_runs": sum(not i["seen"] for i in sure), "handled": scan["guarded"]}
    if expect_path:
        report["expected"] = check_expected(report, versions, expect_path)
    return report


def _scan_token(name):
    """What an error text of a run shows for this removed name: 'sequences', 'mesh.loop_multi_select'..."""
    if name.startswith("bpy.ops."):
        return name[len("bpy.ops."):].split("(")[0]
    if "(" in name:                       # Type.func(arg=) -> arg
        return name.split("(")[1].split("=")[0]
    return name.split(" ")[0].split(".")[-1]


def mark_seen(scan, rep, versions):
    """item["seen"]: a run already failed on this name in the new version (same hint, or the name in the error)."""
    new = versions[1]
    rows = rep["operators"] + (rep.get("draw") or []) + rep["checks"]
    fails = [r for r in rows if group(r[new]["status"]) in ("fail", "crash")]
    hints = {r.get("hint") for r in fails if r.get("hint")}
    text = " | ".join(str(r[new].get("detail") or "") + " " + str(r[new].get("error") or "") for r in fails)
    for i in scan["items"]:
        tok = _scan_token(i["name"])
        i["seen"] = bool(i.get("hint") and i["hint"] in hints) or (len(tok) > 3 and (
            f"'{tok}'" in text or f'"{tok}"' in text or f"({tok})" in text or f"bpy.ops.{tok}" in text))


def check_expected(report, versions, path):
    exp = json.load(open(path, encoding="utf-8"))
    out = {"source": exp.get("source"), "items": [], "mismatches": 0}
    for oid, by_v in exp.get("operators", {}).items():
        row = next((r for r in report["operators"] if r["op"] == oid), None)
        for v in versions:
            want = by_v.get(v)
            got = icon(row[v]["status"]) if row else "—"
            ok = want == got
            out["mismatches"] += not ok
            out["items"].append({"what": oid, "version": v, "expected": want, "got": got, "match": ok})
    for cid, by_v in exp.get("checks", {}).items():
        row = next((c for c in report["checks"] if c["id"] == cid), None)
        for v in versions:
            want = by_v.get(v)
            got = icon(row[v]["status"]) if row else "—"
            ok = want == got
            out["mismatches"] += not ok
            out["items"].append({"what": cid, "version": v, "expected": want, "got": got, "match": ok})
    return out


# --- output ----------------------------------------------------------------------
def clean_stack(stack):
    """'blender.exe   :0x00007FF7...  blender::seq::foo' -> 'blender::seq::foo'"""
    return [re.sub(r"^\S+\s*:0x[0-9A-Fa-f]+\s+", "", l) for l in stack or []]


def cell(r):
    s = f"{icon(r['status'])} {r['status']}"
    return s


def note_for(r, v):
    x = r[v]
    if group(x["status"]) == "fail":
        return f"{x.get('error', '')}" + (f" ({x['where']})" if x.get("where") else "")
    if group(x["status"]) == "crash":
        stack = clean_stack(x.get("stack"))
        return WHY[x["status"]] + (f": {stack[0]}" if stack else "") + (" (after returning OK)" if x.get("returned") == "OK" else "")
    if group(x["status"]) == "warn":
        if x["status"] == "NEEDS_INPUT" and str(x.get("detail") or "").startswith("needs its invoke()"):
            return x["detail"].split(";")[0]
        if x["status"] == "NEEDS_INPUT" and str(x.get("detail") or "").startswith("with a simulated mouse"):
            return x["detail"]
        if x["status"] == "NOT_FINISHED" and str(x.get("detail") or "").startswith("refused: "):
            return "it refused on the standard scene: " + x["detail"][len("refused: "):].split("\n")[0][:200]
        return WHY.get(x["status"], x["status"]) + (f": {x['detail']}" if x["status"] == "SKIPPED_DANGER" else "")
    return ""


def print_report(rep, versions):
    old, new = versions
    s = rep["summary"]
    say(f"\n=== {rep['addon']['name'] or rep['addon']['id']} {rep['addon']['version'] or ''} · "
        f"Blender {rep['versions'][old]} vs {rep['versions'][new]}")
    for v in versions:
        if install_problem(rep, v):
            say(f"THE ADD-ON DOES NOT INSTALL IN {v}: {install_problem(rep, v)}")
    say(f"operators: {s['operators']} · regressions: {s['regressions']} · suspicious: {s['suspicious']} · "
        f"broken in both: {s['broken_in_both']}"
        + (f" (fails differently in {new}: {s['fails_differently']})" if s.get("fails_differently") else "")
        + (f" (look like missing input: {s['broken_in_both_missing_input']})" if s.get("broken_in_both_missing_input") else "")
        + f" · standard scene alone finds: {s['regressions_standard_scene_only']}"
        + (f" · with a fix hint: {s.get('regressions_with_hint', 0)}" if rep.get("hints") else ""))
    for v in versions:
        c = s["per_version"][v]
        say(f"  {v}: ✅ {c['ok']}  ❌ {c['fail']}  💥 {c['crash']}  ⚠️ {c['warn']}")
    gs = fix_groups(rep, versions)
    if gs:
        say("  what to fix first (regressions by cause):")
        for g in gs:
            say(f"    {len(g['items']):>3} × {g['cause'][:100]}" + (f"  [{g['where'][0]}]" if g["where"] else ""))
    vr = [r for r in rep.get("variants") or [] if r["compare"]]
    if rep.get("variants"):
        vs = s["variants"]
        say(f"  other property values: {vs['ran']} runs of {vs['operators']} operators, regressions {vs['regressions']}, "
            f"broken in both {vs['broken_in_both']}")
        for r in vr[:12]:
            say(f"    {r['op']} ({props_text(r['props'])[:60]}): {cell(r[old])} → {cell(r[new])} {r['compare']}"
                + (f"  {note_for(r, new)[:90]}" if note_for(r, new) else ""))
    cs = rep.get("code_scan")
    if cs:
        c = s["code_scan"]
        say(f"  found in the code (not run, not counted above): {c['sure']} sure in {c['sure_places']} places "
            f"({c['not_seen_in_runs']} not seen in any run), {c['possible']} possible")
        for i in cs["items"][:12]:
            say(f"    {'sure    ' if i['sure'] else 'possible'} {i['name']:<45} {', '.join(i['where'][:3])}"
                + (f" +{len(i['where']) - 3}" if len(i["where"]) > 3 else "") + ("" if i["seen"] else "  (no run saw it)"))
    say("")
    w = max(len(r["op"]) for r in rep["operators"]) if rep["operators"] else 20
    say(f"{'operator':<{w}}  {old:<18} {new:<18} {'compare':<14} source / {new} details")
    for r in rep["operators"]:
        detail = note_for(r, new) or note_for(r, old)
        say(f"{r['op']:<{w}}  {cell(r[old]):<18} {cell(r[new]):<18} {r['compare'] + (' ◌' if r.get('missing_input') else ''):<14} "
            f"[{r[new].get('source') or '-'}] {detail[:110]}")
        if r.get("hint"):
            say(f"{'':<{w}}  💡 {r['hint']}")
    if rep["checks"]:
        say("\nother checks (not operators):")
        for c in rep["checks"]:
            say(f"  {c['label'] or c['id']}: {old} {cell(c[old])} · {new} {cell(c[new])}  {c['compare']}")
            if c.get("hint"):
                say(f"    💡 {c['hint']}")
    if rep.get("draw"):
        d = s["draw"]
        say(f"\npanels, menus, headers: {d['items']} · regressions: {d['regressions']} · "
            f"broken in both: {d['broken_in_both']}")
        wd = max(len(r["id"]) for r in rep["draw"])
        for r in rep["draw"]:
            say(f"  {r['id']:<{wd}}  {cell(r[old]):<16} {cell(r[new]):<16} {r['compare']:<14} "
                f"{(note_for(r, new) or note_for(r, old))[:110]}")
            if r.get("hint"):
                say(f"  {'':<{wd}}  💡 {r['hint']}")
    if s["warn_reasons"]:
        say("\n⚠️ reasons: " + "; ".join(f"{k} × {n}" for k, n in sorted(s["warn_reasons"].items(), key=lambda x: -x[1])))
    e = rep.get("expected")
    if e:
        say(f"\ncheck against {e['source']}: "
            + ("ALL MATCH" if not e["mismatches"] else f"{e['mismatches']} MISMATCH(ES)"))
        for it in e["items"]:
            if not it["match"]:
                say(f"  {it['what']} {it['version']}: expected {it['expected']}, got {it['got']}")


# extra states of the standard scene (probe.STATE_MODES), as the report names them
MODE_TEXT = {"OBJECT_TWO": "two selected objects", "POSE_TWO": "pose mode, two selected bones",
             "CURVE": "a Bezier curve", "CURVE_TWO": "two selected Bezier curves",
             "EDIT_CURVE": "a Bezier curve in edit mode", "EDIT_ONE_FACE": "edit mode, one selected face",
             "ADDON_OBJECT": "the object made by the add-on's own operator, active"}


def md_escape(t):
    return str(t or "").replace("|", "\\|").replace("\n", " ")


def install_problem(rep, v):
    """'Extension ... is incompatible (This Python version (3.13) ...)' when the add-on did not install or
    enable in version v, else None."""
    ins = (rep.get("install") or {}).get(v) or {}
    if not ins or ins.get("status") == "OK":
        return None
    errs = ins.get("enable_errors") or []
    text = ins.get("detail") or (errs[0] if errs else "") or f"install {ins.get('status')}"
    return re.sub(r"^Error: ", "", str(text).strip().splitlines()[-1] if "Traceback" in str(text) else str(text).strip())[:400]


def fix_groups(rep, versions):
    """Regressions ("fails differently", "fails in new" too) grouped by cause: the same 💡 hint, else the same error
    text in the new version. One fix in the add-on's code usually fixes the whole group.
    Returns [{"cause", "hint", "items": [names], "where": [file:line]}], biggest group first."""
    old, new = versions
    groups = {}
    rows = [(f"`{r['op']}`", r) for r in rep["operators"]]
    rows += [(f"`{r['id']}` (draw)", r) for r in rep.get("draw") or []]
    rows += [(c["label"] or c["id"], c) for c in rep["checks"]]
    rows += [(f"`{r['op']}` ({props_text(r['props'])})", r) for r in rep.get("variants") or []]
    for name, r in rows:
        if r.get("compare") not in ("REGRESSION", "fails differently", "fails in new (old not tested)"):
            continue
        x = r[new]
        if group(x["status"]) == "crash":
            stack = clean_stack(x.get("stack"))
            cause, where = WHY[x["status"]] + (f": {stack[0]}" if stack else ""), None
        elif x["status"] == "MISSING" and install_problem(rep, new):
            cause, where = f"the add-on does not install in {new}: {install_problem(rep, new)}", None
        else:
            cause, where = x.get("error"), x.get("where")
            if not cause:
                cause, where = short_error(x.get("detail"))
            cause = cause or WHY.get(x["status"], x["status"])
        key = r.get("hint") or cause
        g = groups.setdefault(key, {"cause": cause, "hint": r.get("hint"), "items": [], "where": []})
        g["items"].append(name)
        if where and where not in g["where"]:
            g["where"].append(where)
    return sorted(groups.values(), key=lambda g: -len(g["items"]))


def fix_first_lines(rep, versions):
    gs = fix_groups(rep, versions)
    if not gs:
        return []
    n = sum(len(g["items"]) for g in gs)
    L = ["## What to fix first", "",
         f"{n} item{'s' if n != 1 else ''} broken in {versions[1]} come{'s' if n == 1 else ''} from "
         f"{len(gs)} cause{'s' if len(gs) != 1 else ''}, biggest first. One change in the code often fixes "
         "the whole group.", ""]
    for i, g in enumerate(gs, 1):
        items = g["items"]
        shown = ", ".join(items[:8]) + (f" and {len(items) - 8} more" if len(items) > 8 else "")
        line = f"{i}. **{len(items)}** · {md_escape(g['cause'])}"
        if g["where"]:
            line += " · in " + ", ".join(f"`{w}`" for w in g["where"][:6]) + (" …" if len(g["where"]) > 6 else "")
        L.append(line)
        if g["hint"]:
            L.append("   💡 " + g["hint"].replace(". Use `", ". **Use** `").replace(". Maybe `", ". *Maybe* `"))
        L.append(f"   Affects: {shown}")
    return L + [""]


def variant_lines(rep, versions):
    vr = rep.get("variants") or []
    if not vr:
        return []
    old, new = versions
    shown = [r for r in vr if r["compare"]]
    vs = rep["summary"]["variants"]
    L = ["", "## Other property values", "",
         f"Every operator that ran ✅ in {old} with its default values was run again, in the same mode and editor, with "
         "other values of its own properties: each other item of an enum, each bool flipped, up to "
         f"{max(len([x for x in vr if x['op'] == o]) for o in {x['op'] for x in vr})} per operator (nothing that names "
         f"files, paths or the network). {new} ran the same values. {vs['ran']} runs of {vs['operators']} operators; "
         + (f"{len(shown)} differ:" if shown else "all give the same result in both versions.")]
    if shown:
        L += ["", f"| Operator | Values | {old} | {new} | Compare | Details ({new}) |", "| --- | --- | --- | --- | --- | --- |"]
        for r in shown:
            comp = f"**{r['compare']}**" if r["compare"] == "REGRESSION" else r["compare"]
            L.append(f"| `{r['op']}` | `{md_escape(props_text(r['props']))}` | {cell(r[old])} | {cell(r[new])} | {comp} | "
                     f"{md_escape(note_for(r, new) or note_for(r, old))} |")
    return L


def code_scan_lines(rep, versions):
    cs = rep.get("code_scan")
    if not cs:
        return []
    old, new = versions
    L = ["## Found in the code", "",
         f"Names that exist in {old} but not in {new}, found by reading the add-on's code (nothing is run). "
         "They also show what the runs above can't reach: operators that were not run, menus, handlers. "
         "**Sure**: only Blender has this name there (`context.X`, `bpy.ops.x.y`, `scene.sequence_editor.X`); "
         "*possible*: a short name on something we can't tell, maybe the add-on's own, or a use the add-on "
         "may handle with its own `hasattr()` check. Not counted in the numbers above.", ""]
    if not cs["items"]:
        L.append(f"Nothing found in {cs['files']} file{'s' if cs['files'] != 1 else ''}.")
    else:
        L += ["| Name | | Where | Seen in a run | 💡 |", "| --- | --- | --- | --- | --- |"]
        for i in cs["items"]:
            where = ", ".join(f"`{w}`" for w in i["where"][:6]) + (f" and {len(i['where']) - 6} more" if len(i["where"]) > 6 else "")
            h = (i.get("hint") or "").replace(". Use `", ". **Use** `").replace(". Maybe `", ". *Maybe* `")
            L.append(f"| `{md_escape(i['name'])}` | {'**sure**' if i['sure'] else '*possible*'} | {where} | "
                     f"{'yes' if i['seen'] else '**no**'} | {md_escape(h)} |")
    if cs["guarded"]:
        L += ["", f"{cs['guarded']} more use{'s' if cs['guarded'] != 1 else ''} the add-on already handles "
                  f"(a version check that sends {new} elsewhere, `hasattr()`, `try/except AttributeError`): not listed."]
    if cs.get("not_parsed"):
        L += ["", "Not parsed as Python (searched as text only): " + ", ".join(f"`{f}`" for f in cs["not_parsed"])]
    return L + [""]


def source_text(r, versions):
    """How an operator was tested, in words: 'standard scene (two selected objects, VIEW_3D), its editor ...'."""
    old, new = versions
    src = r[new].get("source") or r[old].get("source") or "—"
    if src == "recipe":
        src = "recipe: " + ", ".join(r[new].get("steps") or r[old].get("steps") or [])
    elif r[new].get("mode"):
        src += f" ({MODE_TEXT.get(r[new]['mode'], r[new]['mode'])}, {r[new].get('area') or 'no area'})"
    if r[new].get("background_crash") or r[old].get("background_crash"):
        src += ", with a window (crashed without one)"
    hung = [v for v in versions if r[v].get("hung_once")]
    if hung:
        src += f", on the second try in {' and '.join(hung)} (Blender hung on the first, the limit is {r[hung[0]].get('limit', 30):g} s)"
    if r[new].get("own_editor") or r[old].get("own_editor"):
        src += f", its editor (by {r[new].get('own_editor') or r[old].get('own_editor')})"
    if r[new].get("setup") or r[old].get("setup"):
        src += ", after the add-on's own operators" + (
            " (before them it did nothing)" if r[new].get("after_nothing") or r[old].get("after_nothing") else "")
    if r[new].get("addon_settings") or r[old].get("addon_settings"):
        src += ", with the add-on's empty settings filled in (" + ", ".join(
            r[new].get("addon_settings") or r[old].get("addon_settings")) + ")"
    if r[new].get("saved_file") or r[old].get("saved_file"):
        src += ", with the scene saved as a .blend in the run folder"
    if r[new].get("test_files") or r[old].get("test_files"):
        src += f", with our {r[new].get('test_files') or r[old].get('test_files')}"
    if r[new].get("mouse") or r[old].get("mouse"):
        src += f", {r[new].get('mouse') or r[old].get('mouse')}"
    return src


def write_markdown(rep, versions, path):
    old, new = versions
    s = rep["summary"]
    a = rep["addon"]
    L = [f"# AddonCanary: {a['name'] or a['id']} {a['version'] or ''}", "",
         f"{rep['date']} · Blender **{rep['versions'][old]}** vs **{rep['versions'][new]}** · file `{a['file']}`", "",
         "## Summary", ""]
    for v in versions:
        if install_problem(rep, v):
            L.append(f"- **The add-on does not install in {rep['versions'][v]}:** {md_escape(install_problem(rep, v))}")
    L += [f"- Operators: **{s['operators']}**",
         f"- **Regressions (✅ in {old}, ❌/💥 in {new}): {s['regressions']}**",
         f"- Suspicious (✅ in {old}, ⚠️ in {new}): {s['suspicious']}",
         f"- Broken in both: {s['broken_in_both']}"
         + (f", of them failing differently in {new}: **{s['fails_differently']}** (a removed name is hit "
            "before the old error, see the 💡 hints, or Blender crashes)" if s.get("fails_differently") else "")
         + (f", of them {s['broken_in_both_missing_input']} with an error that reads like missing input (a None, an empty "
            "name, an empty list): probably the operator was run without what it needs, not an API change (a guess from the "
            "message, marked ◌ in the table)" if s.get("broken_in_both_missing_input") else ""),
         f"- Regressions the standard scene alone finds (without the recipe): {s['regressions_standard_scene_only']}"]
    if rep.get("hints"):
        L.append(f"- Regressions with a 💡 fix hint: {s.get('regressions_with_hint', 0)} (see Fix hints below)")
    if rep.get("draw"):
        d = s["draw"]
        L.append(f"- Panels, menus, headers: {d['items']}, **regressions: {d['regressions']}**, "
                 f"broken in both: {d['broken_in_both']} (see Panels and menus below)")
    if rep.get("variants"):
        vs = s["variants"]
        L.append(f"- Other property values: {vs['ran']} runs of {vs['operators']} operators, **regressions: "
                 f"{vs['regressions']}** (in {vs['regressed_operators']} operator{'s' if vs['regressed_operators'] != 1 else ''} "
                 f"whose default values work in both), broken in both: {vs['broken_in_both']} (see Other property values below)")
    if rep.get("code_scan"):
        c = s["code_scan"]
        L.append(f"- Found in the code, without running it (not counted above): **{c['sure']} removed "
                 f"name{'s' if c['sure'] != 1 else ''}** in {c['sure_places']} place{'s' if c['sure_places'] != 1 else ''}"
                 + (f", {c['not_seen_in_runs']} of them not seen in any run" if c["sure"] else "")
                 + (f"; {c['possible']} possible" if c["possible"] else "") + " (see Found in the code below)")
    L += ["",
         "| Version | ✅ | ❌ | 💥 | ⚠️ |", "| --- | --- | --- | --- | --- |"]
    for v in versions:
        c = s["per_version"][v]
        L.append(f"| {rep['versions'][v]} | {c['ok']} | {c['fail']} | {c['crash']} | {c['warn']} |")
    L += ["", "Legend: ✅ ran without errors · ❌ Python error (in the operator or in the console) · "
          "💥 Blender crashed or hung · ⚠️ not tested, with the reason.", ""]
    L += fix_first_lines(rep, versions)
    L += code_scan_lines(rep, versions)
    L += ["## Operators", "",
          f"| Operator | {old} | {new} | Compare | Tested by | Details ({new}) | Standard scene only |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rep["operators"]:
        src = source_text(r, versions)
        comp =(f"**{r['compare']}**" if r["compare"] == "REGRESSION"
                else f"*{r['compare']}*" if r["compare"] == "fails differently" else r["compare"])
        if r.get("missing_input"):
            comp += " ◌"
        L.append(f"| `{r['op']}` | {cell(r[old])} | {cell(r[new])} | {comp} | {md_escape(src)} | "
                 f"{md_escape(note_for(r, new) or note_for(r, old))} | "
                 f"{icon(r['standard'][old])} → {icon(r['standard'][new])} |")
    L += variant_lines(rep, versions)
    if rep.get("draw"):
        L += ["", "## Panels and menus", "",
              "Everything the add-on draws: its panels, menus and headers, and the items it adds to Blender's own "
              "menus and headers. Each draw() is called in an area of its editor on the standard scene (panels: "
              "after their poll()). Blender hides these errors in the interface: the panel or menu item just "
              "disappears and the error is only printed to the console.", "",
              f"| Item | Kind | Editor | {old} | {new} | Compare | Details |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in rep["draw"]:
            comp = f"**{r['compare']}**" if r["compare"] == "REGRESSION" else r["compare"]
            L.append(f"| `{r['id']}` | {r.get('kind') or ''} | {r.get('space') or '—'} | {cell(r[old])} | "
                     f"{cell(r[new])} | {comp} | {md_escape(note_for(r, new) or note_for(r, old))} |")
    hinted = [(f"`{r['op']}`", r) for r in rep["operators"] if r.get("hint")]
    hinted += [(f"`{r['id']}` (draw)", r) for r in rep.get("draw") or [] if r.get("hint")]
    hinted += [(md_escape(c["label"] or c["id"]), c) for c in rep["checks"] if c.get("hint")]
    if hinted:
        L += ["", "## 💡 Fix hints", "",
              f"From the {rep['hints']['from']}: names that exist in {old} but not in {new}, and what replaced them. "
              "**Use** = a known rename; *maybe* = a guess by name and type, check it.", ""]
        for name, r in hinted:
            h = r["hint"].replace(". Use `", ". **Use** `").replace(". Maybe `", ". *Maybe* `")
            L.append(f"- {name} ({r['compare'] or icon(r[new]['status'])}): {h}")
    if rep["checks"]:
        L += ["", "## Other checks (not operators)", "", f"| Check | {old} | {new} | Details |", "| --- | --- | --- | --- |"]
        for c in rep["checks"]:
            d = c[new].get("detail") or c[old].get("detail")
            msg, where = short_error(d)
            L.append(f"| {md_escape(c['label'] or c['id'])} | {cell(c[old])} | {cell(c[new])} | "
                     f"{md_escape(msg)}{f' ({where})' if where else ''} |")
    if s["warn_reasons"]:
        L += ["", "## Why ⚠️", ""] + [f"- {k}: {n}" for k, n in sorted(s["warn_reasons"].items(), key=lambda x: -x[1])]
    crashes = [(v, r) for r in rep["operators"] for v in versions if group(r[v]["status"]) == "crash" and r[v].get("stack")]
    if crashes:
        L += ["", "## Crash stacks", ""]
        for v, r in crashes:
            L += [f"**`{r['op']}` in {rep['versions'][v]}**", "", "```"] + clean_stack(r[v]["stack"]) + ["```", ""]
    fails = [(v, r) for r in rep["operators"] + (rep.get("draw") or []) for v in versions
             if group(r[v]["status"]) == "fail"]
    if fails:
        L += ["", "## Error texts", ""]
        for v, r in fails:
            d = r[v].get("detail")
            d = d if isinstance(d, str) else json.dumps(d)
            L += [f"**`{r.get('op') or r['id']}` in {rep['versions'][v]}** ({WHY.get(r[v]['status'], r[v]['status'])})", "",
                  "```", (d or "").strip()[-1500:], "```", ""]
    e = rep.get("expected")
    if e:
        L += ["", f"## Check against the manual table ({e['source']})", "",
              "All match." if not e["mismatches"] else f"**{e['mismatches']} mismatch(es).**", "",
              "| What | Version | Expected | Got | |", "| --- | --- | --- | --- | --- |"]
        for it in e["items"]:
            L.append(f"| `{it['what']}` | {it['version']} | {it['expected']} | {it['got']} | {'✓' if it['match'] else '✗'} |")
    rc = rep["recipe"]
    L += ["", "## How it was run", "",
          "- Standard scene: every operator in its own Blender process (`--background`, fresh config folder), "
          "cube selected and active, an annotation and Video Sequencer strips in the scene, modes tried in order "
          "until poll() passes: object, edit, sculpt, vertex/weight/texture paint, pose (armature with a bone), "
          "Grease Pencil object/edit/draw, 3D view through the camera, Video Sequencer. Default property values. "
          "Before that, the operator's own editor is tried (from the add-on's shortcut for it, its name such as "
          "`sequencer.*`, or the editor where the add-on draws its button), if poll() passes there.",
          "- Blender runs without network: a proxy nothing listens on (`HTTP(S)_PROXY=127.0.0.1:9`).",
          "- An operator that crashes Blender in `--background` is run again with a window; the report shows "
          "the run with a window (some Blender code crashes only without one).",
          "- poll() that raises an error (in an editor area) and never passes counts as an error (POLL_ERROR), "
          "not as \"not tested\": the add-on can't be used there.",
          "- Dangerous operators (files, network, closing Blender, by name and by the operator's code) are not run there.",
          "- An operator whose poll() failed everywhere, or that did nothing, is tried again after the add-on's own "
          f"operators that worked in {old} (same chain in both versions); after \"did nothing\" the new result counts "
          "only if all of those operators worked in that version too.",
          "- A recipe (if any) is a chain of steps in one Blender with a window, written for this add-on."]
    for v in versions:
        if rep.get("gui", {}).get(v):
            L.append(f"- {rep['versions'][v]}: the add-on registers no operators in `--background`, "
                     "so the listing and the standard scene ran with a window.")
    for v in versions:
        if rc[v].get("attempts"):
            cr = ", ".join(f"{k} ({x['status']})" for k, x in (rc[v].get("crashed") or {}).items()) or "none"
            L.append(f"- Recipe in {rep['versions'][v]}: {rc[v]['attempts']} Blender start(s), "
                     f"crashed steps: {cr}, {rc[v]['seconds']} s.")
    L.append(f"- Time: " + ", ".join(f"{rep['versions'][v]} {rep['seconds'][v]} s" for v in versions))
    L += ["", f"Made with {rep['tool']}."]
    open(path, "w", encoding="utf-8", newline="\n").write(scrub("\n".join(L)) + "\n")


# --- main --------------------------------------------------------------------------
def existing_file(path, what):
    p = os.path.abspath(path)
    if not os.path.isfile(p):
        raise SetupError(f"{what} not found: {path}")
    return p


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="addoncanary", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("addon", help="the add-on to check: extension .zip, legacy add-on .zip or single .py")
    ap.add_argument("--versions", nargs=2, default=["4.5", "5.3"], metavar=("OLD", "NEW"),
                    help="portable Blender versions to compare (default: 4.5 5.3)")
    ap.add_argument("--old", metavar="PATH", help="path to the old Blender executable (instead of --versions)")
    ap.add_argument("--new", metavar="PATH", help="path to the new Blender executable")
    ap.add_argument("--blender-dir", metavar="DIR",
                    help="folder with portable Blender builds (default: blender/ in this project)")
    ap.add_argument("--recipe", default="auto",
                    help="recipe file, 'auto' (recipes/<add-on id>.py if it exists) or 'none'")
    ap.add_argument("--no-standard", action="store_true", help="skip the standard-scene pass (recipe only)")
    ap.add_argument("--timeout", type=float, default=30, help="seconds per operator (default: 30)")
    ap.add_argument("--settle", type=float, default=0, help="seconds to wait after each operator (window runs only)")
    ap.add_argument("--jobs", default="auto", metavar="N",
                    help="background runs of the standard scene at the same time (default: auto = half the CPU "
                         "cores, at most 4). Runs with a window or the mouse and the retries go N at a time too. "
                         "1 = one at a time (for a slow machine or when a run hits the time limit)")
    ap.add_argument("--variants", type=int, default=8, metavar="N",
                    help="after an operator ran OK, run it with up to N other values of its own properties (each "
                         "other enum item, each bool flipped) in both versions (default: 8; 0 = off)")
    ap.add_argument("--out", metavar="DIR", default=os.path.join(ROOT, "reports"),
                    help="where to write the report (default: reports/)")
    ap.add_argument("--name", help="report file name without extension (default: <add-on id>-<date>)")
    ap.add_argument("--expect", default="auto",
                    help="table to check against, 'auto' (tests/expected/<id>.json if it exists) or 'none'")
    ap.add_argument("--fail-on-regressions", action="store_true",
                    help="exit code 3 when the report has regressions (for CI: the build fails)")
    ap.add_argument("--no-hints", action="store_true",
                    help="no 💡 fix hints (they need one extra Blender start per build, cached afterwards)")
    ap.add_argument("--no-code-scan", action="store_true",
                    help="don't search the add-on's code for names removed in the new version")
    ap.add_argument("--rebuild", metavar="JSON", help="rebuild the report from an earlier JSON report, no Blender runs")
    ap.add_argument("--version", action="version", version=f"AddonCanary {TOOL_VERSION}")
    a = ap.parse_args()
    try:
        return check(a)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nstopped (Ctrl+C); Blender runs so far are in reports/tmp/canary/", file=sys.stderr)
        return 130


def jobs_from(text):
    if str(text).lower() == "auto":
        return min(4, max(1, (os.cpu_count() or 2) // 2))
    try:
        n = int(text)
    except ValueError:
        raise SetupError(f"--jobs: a number or 'auto', not {text!r}")
    if n < 1:
        raise SetupError("--jobs: at least 1")
    return n


def check(a):
    if a.blender_dir:
        if not os.path.isdir(a.blender_dir):
            raise SetupError(f"--blender-dir: folder not found: {a.blender_dir}")
        runner.BLENDER_DIR = os.path.abspath(a.blender_dir)
    addon = os.path.abspath(a.addon)
    check_addon(addon)
    info = addon_info(addon)
    versions = list(a.versions)
    if a.old:
        versions[0] = a.old
    if a.new:
        versions[1] = a.new
    if a.recipe == "auto":
        recipe = find_recipe(info["id"])
    else:
        recipe = None if a.recipe == "none" else existing_file(a.recipe, "Recipe")
    expect = a.expect
    if expect == "auto":
        p = os.path.join(ROOT, "tests", "expected", f"{info['id']}.json")
        expect = p if os.path.exists(p) else None
    elif expect == "none":
        expect = None
    else:
        expect = existing_file(expect, "Expected table (--expect)")

    if a.rebuild:
        try:
            old_rep = json.load(open(existing_file(a.rebuild, "Report to rebuild"), encoding="utf-8"))
        except ValueError:
            raise SetupError(f"{a.rebuild} is not a JSON file (--rebuild needs the .json report AddonCanary wrote)")
        if not isinstance(old_rep, dict) or "raw" not in old_rep:
            raise SetupError(f"{a.rebuild} has no raw run data (not an AddonCanary JSON report?)")
        runs, out_root = old_rep["raw"], old_rep.get("runs_dir")
        versions = list(runs)
    else:
        for v in versions:   # fail now, in plain words, not after the first Blender run
            find_blender(v)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        out_root = os.path.join(ROOT, "reports", "tmp", "canary", f"{info['id']}-{stamp}")
    say(f"AddonCanary {TOOL_VERSION} · {info['name'] or info['id']} {info['version'] or ''} · "
        f"{scrub(versions[0])} vs {scrub(versions[1])}")
    globals()["JOBS"] = jobs_from(a.jobs)
    # runs with a window and the retries: as many at a time as --jobs (each its own Blender and window);
    # ADDONCANARY_WINDOW_JOBS=1 keeps them one at a time
    globals()["WINDOW_JOBS"] = jobs_from(os.environ.get("ADDONCANARY_WINDOW_JOBS") or JOBS)
    say(f"recipe: {scrub(recipe) if recipe else 'none'} · {JOBS} background run{'s' if JOBS > 1 else ''} at a time"
        f" · runs in {scrub(out_root)}")
    globals()["VARIANTS"] = max(0, a.variants)
    if not a.rebuild:
        runs = {}
        for v in versions:   # the new version reuses the old version's setup chain and variants (see standard_pass)
            first = runs.get(versions[0])
            runs[v] = run_version(v, addon, recipe, out_root, a.timeout, a.settle, a.no_standard,
                                  setup_ops=first.get("setup_ops") if first else None,
                                  variant_lists={oid: r.get("variant_list") for oid, r in first["standard"].items()}
                                  if first else None)
    api = None
    if not a.no_hints:
        try:
            api = apidiff.get_diff(versions[0], versions[1])
        except Exception as e:   # hints are extra: never lose the report because of them
            say(f"fix hints skipped: {scrub(str(e))[:300]}")
    scan = None
    if api and not a.no_code_scan:
        try:
            scan = codescan.scan(addon, api)
        except Exception as e:   # the scan is extra, like the hints
            say(f"code scan skipped: {scrub(str(e))[:300]}")
    rep = build_report(addon, info, versions, runs, expect, api, scan)
    rep["runs_dir"] = out_root
    rep["raw"] = runs
    rep = scrub(rep)   # no folders of this computer in the report (user name, drive): relative paths
    versions = scrub(versions)   # dict keys too, when --old/--new are paths
    print_report(rep, versions)

    os.makedirs(a.out, exist_ok=True)
    base = os.path.join(os.path.abspath(a.out), a.name or f"{info['id']}-{rep['date']}")
    with open(base + ".json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False, default=str)
    write_markdown(rep, versions, base + ".md")
    htmlreport.write_html(rep, versions, base + ".html", sys.modules[__name__])
    say(f"\nreport: {scrub(base)}.md\n        {scrub(base)}.html (one file, opens in a browser)\n        {scrub(base)}.json")
    e = rep.get("expected")
    if e and e["mismatches"]:
        return 1
    sm = rep.get("summary", {})
    if a.fail_on_regressions and (sm.get("regressions") or (sm.get("draw") or {}).get("regressions")):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
