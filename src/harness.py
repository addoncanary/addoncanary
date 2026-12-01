"""In-Blender helpers shared by probe.py and the recipes (runs inside Blender's Python).

- Every result is saved to JSON right away, so a crash keeps what was collected so far.
- Every step prints STEP_BEGIN / STEP_END markers. Errors from handlers and draw callbacks
  are only printed to the console, so the outer runner (run.py) attributes them by these markers.
- Steps are a generator: each `yield <seconds>` gives Blender time to update windows.
  With a window the generator runs on timers; in --background it runs straight through
  (timers do not fire there) and yields are ignored.
"""
import json
import sys
import time
import traceback

import bpy


class Run:
    def __init__(self, out_path):
        self.out = out_path
        self.results = []

    # --- output -------------------------------------------------------------
    def save(self):
        with open(self.out, "w", encoding="utf-8") as f:
            json.dump(self.results, f, indent=1, ensure_ascii=False)

    def record(self, rec):
        self.results.append(rec)
        self.save()
        return rec

    @staticmethod
    def log(msg):
        print(msg, flush=True)
        sys.stderr.flush()

    def note(self, step, **info):
        self.record({"step": step, "status": "INFO", **info})
        self.log(f"STEP_INFO {step} {info}")

    # --- context ------------------------------------------------------------
    @staticmethod
    def window():
        wm = bpy.context.window_manager
        return wm.windows[0] if wm and wm.windows else None

    @staticmethod
    def find_area(win, area_type):
        for area in win.screen.areas:
            if area.type == area_type:
                region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                return area, region
        return None, None

    def override(self, area_type=None, win=None):
        """Context override for a window (and one of its areas). Returns (dict, problem)."""
        win = win or self.window()
        if win is None:
            return ({}, "no window (background mode)") if area_type else ({}, None)
        ov = {"window": win, "screen": win.screen}
        if area_type:
            area, region = self.find_area(win, area_type)
            if area is None:
                return None, f"no {area_type} area in workspace {win.workspace.name}"
            ov.update(area=area, region=region)
        return ov, None

    @staticmethod
    def op(op_path):
        cat, name = op_path.split(".")
        return getattr(getattr(bpy.ops, cat), name)

    # --- calling operators --------------------------------------------------
    def call(self, step, op_path, area_type=None, win=None, mode='EXEC_DEFAULT', **props):
        """Call bpy.ops.<op_path> in a window/area override and record the outcome."""
        rec = {"step": step, "op": op_path, "area": area_type, "mode": mode}
        ov, problem = self.override(area_type, win)
        if ov is None or (problem and area_type):
            rec.update(status="NO_AREA", detail=problem)
            self.log(f"STEP_BEGIN {step} {op_path}")
            self.log(f"STEP_END {step} NO_AREA")
            return self.record(rec)
        op = self.op(op_path)
        self.log(f"STEP_BEGIN {step} {op_path}")
        t0 = time.perf_counter()
        try:
            with bpy.context.temp_override(**ov):
                if not op.poll():
                    rec.update(status="POLL_FAILED")
                else:
                    ret = op(mode, **props)
                    # PASS_THROUGH from EXEC_DEFAULT usually means "no execute(), nothing ran"
                    # (dialog-only operator), so it is not counted as a success.
                    ok = 'FINISHED' in ret or 'RUNNING_MODAL' in ret
                    rec.update(status="OK" if ok else "NOT_FINISHED", detail=sorted(ret))
        except Exception as exc:  # RuntimeError wraps the operator's Python traceback
            text = str(exc).strip()
            # "Error: Python: TypeError: X.__init__() takes 1 positional argument..." has no traceback
            # (raised while Blender creates the operator), but it is a Python error, not a refusal
            python_error = ("Traceback" in text or text.startswith("Python: ")
                            or text.split(": ", 1)[-1].startswith("Python: "))
            if isinstance(exc, RuntimeError) and not python_error:
                # no Python error: the operator reported an error itself and cancelled ("Scene not
                # found", "Select at least one sound strip"): it refused, it did not break
                rec.update(status="NOT_FINISHED", detail="refused: " + text[-500:])
            else:
                rec.update(status="ERROR", detail=text[-3000:])
        rec["seconds"] = round(time.perf_counter() - t0, 3)
        self.record(rec)
        self.log(f"STEP_END {step} {rec['status']}")
        return rec

    # --- driving ------------------------------------------------------------
    def start(self, scenario, first_interval=2.0, quit_when_done=True):
        gen = scenario()

        def finish():
            self.save()
            self.log(f"RESULT_WRITTEN {self.out}")
            if quit_when_done and not bpy.app.background:
                bpy.app.timers.register(lambda: bpy.ops.wm.quit_blender() and None, first_interval=0.5)

        def runner_crash():
            self.record({"step": "runner", "status": "RUNNER_CRASH", "detail": traceback.format_exc()})
            self.log("STEP_END runner RUNNER_CRASH")

        if bpy.app.background:
            try:
                for _ in gen:
                    pass
            except Exception:
                runner_crash()
            finish()
            return

        def tick():
            try:
                return next(gen)
            except StopIteration:
                finish()
            except Exception:
                runner_crash()
                finish()
            return None

        bpy.app.timers.register(tick, first_interval=first_interval)
