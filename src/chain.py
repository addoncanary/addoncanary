"""Chains of steps for one add-on, run inside one Blender (with a window or in the background).

Many add-on commands only make sense after other commands have built some state (Storypencil:
almost everything needs "Setup Storyboard Session" first). A recipe lists the steps in order:

    Test(id, op, ...)   run an add-on operator; its result goes into the report
    Prep(id, fn)        build state for later steps (not a test); fn(ctx) may yield seconds
    Check(id, fn, label) something that is not an operator (a handler, a property update);
                        fails if fn raises or the console shows a Python error during it

If Blender crashes or hangs on a step, the outer runner (addoncanary.py) restarts Blender and
passes the crashed step ids back with --crashed: a crashed Test is replaced by its `fallback`
(a Prep that builds the same state by hand), crashed Prep/Check steps are skipped.

Console markers: every step is wrapped in STEP_BEGIN/STEP_END "c:<id>" (plus "c:<id>:before",
"c:<id>:settle", "c:<id>:after", "c:<id>:fallback"), so console errors can be attributed.
"""
import sys
import traceback
import types

import bpy


class Ctx:
    """What recipe functions get: the harness Run, the main window, a dict for shared state."""

    def __init__(self, run, out_dir, module):
        self.run = run
        self.out_dir = out_dir
        self.module = module   # add-on module name, e.g. bl_ext.user_default.storypencil
        self.data = {}

    @property
    def win(self):
        return self.run.window()

    def addon(self, sub=""):
        return sys.modules[self.module + ("." + sub if sub else "")]

    def note(self, **info):
        self.run.log(f"STEP_INFO {info}")
        self.data.setdefault("_notes", []).append(info)


class Step:
    kind = "prep"

    def __init__(self, id, fn=None, op=None, area=None, mode="EXEC_DEFAULT", props=None, win=None,
                 settle=None, fallback=None, when=None, before=None, after=None, label=None):
        self.id, self.fn, self.op, self.area, self.mode = id, fn, op, area, mode
        self.props, self.win, self.settle, self.fallback = props, win, settle, fallback
        self.when, self.before, self.after, self.label = when, before, after, label

    def plan(self):
        return {"id": self.id, "kind": self.kind, "op": self.op, "area": self.area,
                "label": self.label, "has_fallback": self.fallback is not None}


class Test(Step):
    kind = "test"

    def __init__(self, id, op, **kw):
        super().__init__(id, op=op, **kw)


class Prep(Step):
    kind = "prep"

    def __init__(self, id, fn, **kw):
        super().__init__(id, fn=fn, **kw)


class Check(Step):
    kind = "check"

    def __init__(self, id, fn, label=None, **kw):
        super().__init__(id, fn=fn, label=label, **kw)


def _call_fn(run, ctx, name, fn):
    """Run a recipe function between STEP markers; it may be a generator that yields seconds."""
    run.log(f"STEP_BEGIN {name}")
    ctx.data["_notes"] = []
    rec = {"step": name, "status": "OK"}
    try:
        res = fn(ctx)
        if isinstance(res, types.GeneratorType):
            res = yield from res
        if isinstance(res, dict):
            rec["info"] = res
    except Exception:
        rec.update(status="ERROR", detail=traceback.format_exc()[-3000:])
    if ctx.data["_notes"]:
        rec["notes"] = ctx.data["_notes"]
    run.record(rec)
    run.log(f"STEP_END {name} {rec['status']}")
    return rec


def run_chain(run, ctx, steps, crashed=(), settle=2.0):
    crashed = set(crashed)
    run.record({"step": "chain_plan", "status": "INFO", "steps": [s.plan() for s in steps],
                "crashed": sorted(crashed)})
    for st in steps:
        name = f"c:{st.id}"
        if st.id in crashed:
            if st.kind == "test" and st.fallback:
                run.record({"step": name, "status": "REPLACED", "detail": "crashed earlier, fallback used"})
                yield from _call_fn(run, ctx, f"{name}:fallback", st.fallback)
            else:
                run.record({"step": name, "status": "SKIPPED", "detail": "crashed earlier"})
            continue
        if st.when is not None:
            try:
                ok = st.when(ctx)
            except Exception:
                ok = False
            if not ok:
                run.record({"step": name, "op": st.op, "status": "SKIPPED",
                            "detail": "condition for this step not met (see earlier steps)"})
                run.log(f"STEP_INFO {name} skipped")
                continue
        if st.before:
            yield from _call_fn(run, ctx, f"{name}:before", st.before)
            yield 0.3
        if st.kind == "test":
            try:
                props = st.props(ctx) if callable(st.props) else dict(st.props or {})
                win = st.win(ctx) if st.win else None
            except Exception:
                run.record({"step": name, "op": st.op, "status": "RECIPE_ERROR",
                            "detail": traceback.format_exc()[-2000:]})
                continue
            rec = run.call(name, st.op, st.area, win=win, mode=st.mode, **props)
            wait = st.settle if st.settle is not None else settle
            if not bpy.app.background and wait > 0:
                # deferred work (modal transforms, timers, redraws) belongs to this step
                run.log(f"STEP_BEGIN {name}:settle")
                yield wait
                run.log(f"STEP_END {name}:settle")
            del rec
        else:
            yield from _call_fn(run, ctx, name, st.fn)
            yield 0.3
        if st.after:
            yield from _call_fn(run, ctx, f"{name}:after", st.after)
            yield 0.3
