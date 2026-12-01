"""Fast checks of the pure functions, no Blender needed (a few seconds):

    python -m unittest discover -s tests -p "test_*.py"

The Blender cases are in src/selftest.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import addoncanary as ac  # noqa: E402
import apidiff  # noqa: E402
import run  # noqa: E402

TB = '''Traceback (most recent call last):
  File "C:\\\\x\\\\bl_ext\\\\user_default\\\\my_addon\\\\ops.py", line 42, in execute
    for s in context.scene.sequence_editor.sequences:
AttributeError: 'SequenceEditor' object has no attribute 'sequences\''''


class Compare(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(ac.compare("OK", "ERROR"), "REGRESSION")
        self.assertEqual(ac.compare("OK", "CRASH"), "REGRESSION")
        self.assertEqual(ac.compare("OK", "NOT_FINISHED"), "suspicious")
        self.assertEqual(ac.compare("ERROR", "POLL_ERROR"), "broken in both")
        self.assertEqual(ac.compare("ERROR", "OK"), "fixed")
        self.assertEqual(ac.compare("NOT_FINISHED", "ERROR"), "fails in new (old not tested)")
        self.assertEqual(ac.compare("OK", "OK"), "")
        self.assertEqual(ac.compare("POLL_FAILED", "POLL_FAILED"), "")

    def test_refine(self):
        old = {"status": "ERROR", "error": "KeyError: 'x'"}
        new = {"status": "ERROR", "error": "AttributeError: no 'sequences'"}
        self.assertEqual(ac.refine("broken in both", old, new, hint="use strips"), "fails differently")
        self.assertEqual(ac.refine("broken in both", old, new), "broken in both")
        self.assertEqual(ac.refine("broken in both", old, dict(old)), "broken in both")
        self.assertEqual(ac.refine("broken in both", old, {"status": "CRASH"}), "fails differently")


class ErrorText(unittest.TestCase):
    def test_short_error(self):
        msg, where = ac.short_error(TB)
        self.assertEqual(msg, "AttributeError: 'SequenceEditor' object has no attribute 'sequences'")
        self.assertEqual(where, "ops.py:42")

    def test_python_prefix(self):
        msg, _ = ac.short_error("Error: Python: TypeError: X.__init__() takes 1 positional argument")
        self.assertEqual(msg, "TypeError: X.__init__() takes 1 positional argument")

    def test_empty(self):
        self.assertEqual(ac.short_error(None), ("", None))


class Log(unittest.TestCase):
    def test_parse_log(self):
        text = "\n".join(["start", "STEP_BEGIN run my.op", TB, "STEP_END run ERROR", "after"])
        step_at, tbs = run.parse_log(text)
        self.assertEqual(step_at[0], "(outside)")
        self.assertEqual(len(tbs), 1)
        self.assertEqual(tbs[0]["step"], "run")
        self.assertTrue(tbs[0]["text"].endswith("'sequences'"))
        self.assertEqual(run.last_step(text), "run")

    def test_ui_draw_error(self):
        draw_tb = 'Traceback (most recent call last):\n  File "x.py", line 3, in draw\n    a.b\nAttributeError: b'
        self.assertTrue(run.ui_draw_error(draw_tb))
        self.assertFalse(run.ui_draw_error(TB))

    def test_scrub(self):
        p = os.path.join(run.ROOT, "reports", "x.json")
        self.assertEqual(run.scrub({"f": [p]}), {"f": ["reports" + os.sep + "x.json"]})
        self.assertEqual(run.scrub("reports/tmp/a"), "reports/tmp/a")   # /tmp inside a path stays


class FixFirst(unittest.TestCase):
    def rep(self):
        def row(op, comp, err, where, hint=None):
            r = {"op": op, "compare": comp, "4.5": {"status": "OK"},
                 "5.3": {"status": "ERROR", "error": err, "where": where}}
            if hint:
                r["hint"] = hint
            return r
        return {"operators": [
            row("a.one", "REGRESSION", "AttributeError: no 'sequences'", "a.py:1", "use strips"),
            row("a.two", "REGRESSION", "AttributeError: no 'sequences'", "b.py:2", "use strips"),
            row("a.three", "REGRESSION", "KeyError: 'x'", "c.py:3"),
            row("a.four", "broken in both", "KeyError: 'y'", "d.py:4"),
            row("a.five", "", "", None),
        ], "draw": [], "checks": []}

    def test_groups(self):
        gs = ac.fix_groups(self.rep(), ("4.5", "5.3"))
        self.assertEqual([len(g["items"]) for g in gs], [2, 1])
        self.assertEqual(gs[0]["where"], ["a.py:1", "b.py:2"])
        self.assertEqual(gs[0]["hint"], "use strips")

    def test_lines(self):
        text = "\n".join(ac.fix_first_lines(self.rep(), ("4.5", "5.3")))
        self.assertIn("3 items broken in 5.3 come from 2 causes", text)
        self.assertNotIn("a.four", text)
        self.assertEqual(ac.fix_first_lines({"operators": [], "draw": [], "checks": []}, ("4.5", "5.3")), [])


class Hints(unittest.TestCase):
    def empty_diff(self):
        return {"old": "4.5.17", "new": "5.3.0", "context_removed": {}, "members_removed": {},
                "types_removed": {}, "operators_removed": {}, "params_removed": {}, "enums_removed": {}}

    def test_notes(self):
        d = self.empty_diff()
        h = apidiff.hint(d, "AttributeError: 'BMLoopUV' object has no attribute 'select'")
        self.assertIn("uv_select_vert", h or "")
        h = apidiff.hint(d, 'Calling operator "bpy.ops.mesh.loop_multi_select" error, could not be found')
        self.assertIn("select_edge_ring_multi", h or "")
        self.assertIsNone(apidiff.hint(d, "KeyError: 'nothing known'"))


if __name__ == "__main__":
    unittest.main()
