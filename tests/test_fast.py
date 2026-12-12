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
        # Blender could not open a window in one version (4.5 under WSLg): not tested there, nothing to compare
        self.assertEqual(ac.compare("NO_WINDOW", "ERROR"), "")
        self.assertEqual(ac.compare("OK", "NO_WINDOW"), "")
        self.assertEqual(ac.icon("NO_WINDOW"), "⚠️")

    def test_refine(self):
        old = {"status": "ERROR", "error": "KeyError: 'x'"}
        new = {"status": "ERROR", "error": "AttributeError: no 'sequences'"}
        self.assertEqual(ac.refine("broken in both", old, new, hint="use strips"), "fails differently")
        self.assertEqual(ac.refine("broken in both", old, new), "broken in both")
        self.assertEqual(ac.refine("broken in both", old, dict(old)), "broken in both")
        self.assertEqual(ac.refine("broken in both", old, {"status": "CRASH"}), "fails differently")


class MissingInput(unittest.TestCase):
    def r(self, msg):
        return {"status": "ERROR", "error": msg}

    def test_reads_like_missing_input(self):
        for msg in ("AttributeError: 'NoneType' object has no attribute 'bones' (a.py:1)",
                    "IndexError: bpy_prop_collection[index]: index 0 out of range, size 0 (a.py:2)",
                    "ValueError: Bone not found in rig: ``. (a.py:3)",
                    "json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0) (a.py:4)"):
            self.assertTrue(ac.looks_like_missing_input(self.r(msg), self.r(msg)), msg)

    def test_api_errors_are_not(self):
        msg = "AttributeError: 'SequenceEditor' object has no attribute 'sequences' (a.py:5)"
        self.assertFalse(ac.looks_like_missing_input(self.r(msg), self.r(msg)))

    def test_different_errors_are_not(self):
        a, b = "AttributeError: 'NoneType' object has no attribute 'x' (a.py:1)", "TypeError: boom (a.py:1)"
        self.assertFalse(ac.looks_like_missing_input(self.r(a), self.r(b)))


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

    def test_scrub_blender_dir_outside_project(self):
        old = run.BLENDER_DIR
        out = os.path.join(os.path.dirname(run.ROOT), "elsewhere-blender")
        try:
            run.BLENDER_DIR = out
            p = os.path.join(out, "blender-5.3.0-windows-x64", "5.3", "scripts", "x.py")
            self.assertEqual(run.scrub(p), "<blender-dir>/" + os.path.join("blender-5.3.0-windows-x64", "5.3", "scripts", "x.py"))
            run.BLENDER_DIR = os.path.join(run.ROOT, "blender")   # inside the project: the project rule only
            self.assertEqual(run.scrub(os.path.join(run.ROOT, "blender", "b")), os.path.join("blender", "b"))
        finally:
            run.BLENDER_DIR = old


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


class Variants(unittest.TestCase):
    def test_rows(self):
        old = {"standard": {"a.op": {"status": "OK", "variants": [
            {"props": {"mode": "OLD"}, "status": "OK"}, {"props": {"flag": True}, "status": "OK"},
            {"props": {"mode": "BAD"}, "status": "ERROR", "detail": "KeyError: 'x'"}]},
            "b.op": {"status": "OK", "variants": [{"props": {"mode": "X"}, "status": "OK"}]}}}
        new = {"standard": {"a.op": {"status": "OK", "variants": [
            {"props": {"flag": True}, "status": "OK"},
            {"props": {"mode": "OLD"}, "status": "ERROR", "detail": "AttributeError: 'SequenceEditor' object has no attribute 'sequences'"},
            {"props": {"mode": "BAD"}, "status": "ERROR", "detail": "KeyError: 'x'"}]},
            "b.op": {"status": "ERROR", "variants": []}}}
        rows = ac.variant_rows({"4.5": old, "5.3": new}, ("4.5", "5.3"), None)
        got = {(r["op"], ac.props_text(r["props"])): r["compare"] for r in rows}
        self.assertEqual(got, {("a.op", "mode='OLD'"): "REGRESSION", ("a.op", "flag=True"): "",
                               ("a.op", "mode='BAD'"): "broken in both",
                               ("b.op", "mode='X'"): ""})   # default values already fail in 5.3: no row result


class Options(unittest.TestCase):
    def test_jobs(self):
        self.assertTrue(1 <= ac.jobs_from("auto") <= 4)
        self.assertEqual(ac.jobs_from("3"), 3)
        with self.assertRaises(run.SetupError):
            ac.jobs_from("0")
        with self.assertRaises(run.SetupError):
            ac.jobs_from("many")


class Html(unittest.TestCase):
    def test_example(self):
        import json
        import tempfile
        import htmlreport
        rep = json.load(open(os.path.join(run.ROOT, "examples", "storypencil-1.2.0-with-recipe.json"), encoding="utf-8"))
        rep["operators"][0]["op"] = "x.<script>alert(1)</script>"   # names are escaped
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.html")
            htmlreport.write_html(rep, list(rep["versions"]), p, ac)
            with open(p, encoding="utf-8") as f:
                text = f.read()
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)
        self.assertEqual(text.count("<script>"), 1)
        for part in ("What to fix first", "only regressions", "REGRESSION", "<details>"):
            self.assertIn(part, text)


class CodeScan(unittest.TestCase):
    """src/codescan.py on small sources with a hand-made diff (no Blender)."""
    DIFF = {"old": "4.5.17", "new": "5.3.0", "types_removed": {"GPencilStroke": []},
            "context_removed": {"selected_sequences": [{"name": "selected_strips", "in_old": True, "sure": True}],
                                "sequences": [{"name": "strips", "in_old": True, "sure": True}]},
            "members_removed": {"SequenceEditor": {"sequences": [{"name": "strips", "in_old": True, "sure": True}]},
                                "Bone": {"select": []}},
            "members_gone": ["sequences"],
            "holders": {"sequence_editor": {"types": ["SequenceEditor"], "unsure": []},
                        "active": {"types": ["Bone"], "unsure": ["select"]}},
            "operators_removed": {"mesh.loop_multi_select": []}, "operator_props_removed": {},
            "params_removed": {}, "enum_items_removed": {}}

    def scan(self, src):
        import ast
        import codescan
        idx = codescan.Index(self.DIFF)
        hits = codescan.scan_tree(ast.parse(src), idx, "x.py", src)
        return {(h["name"], h["sure"], h["guarded"]) for h in hits}

    def test_sure(self):
        got = self.scan("import bpy\ndef f(context):\n    for s in context.selected_sequences: pass\n"
                        "    bpy.ops.mesh.loop_multi_select()\n    ed = context.scene.sequence_editor\n"
                        "    return ed.sequences, isinstance(s, bpy.types.GPencilStroke)\n")
        self.assertEqual(got, {("context.selected_sequences", True, False), ("bpy.ops.mesh.loop_multi_select", True, False),
                               ("SequenceEditor.sequences", True, False), ("bpy.types.GPencilStroke", True, False)})

    def test_handled(self):
        got = self.scan("import bpy\nNEW = bpy.app.version >= (5, 0)\ndef f(context):\n"
                        "    a = context.strips if hasattr(context, 'strips') else context.sequences\n"
                        "    b = context.strips if NEW else context.sequences\n"
                        "    if bpy.app.version < (5, 0):\n        return context.sequences\n"
                        "    try:\n        c = context.selected_sequences\n    except AttributeError:\n        c = []\n")
        self.assertTrue(got and all(g for _, _, g in got), got)

    def test_wrong_version_check(self):
        # the branch 5.3 takes uses the removed name: a finding, not "handled"
        got = self.scan("import bpy\ndef f(context):\n    if bpy.app.version >= (4, 4):\n"
                        "        return context.sequences\n    return context.strips\n")
        self.assertEqual(got, {("context.sequences", True, False)})

    def test_not_blender(self):
        # an own field, a variable named like a Blender property, a property another type keeps
        got = self.scan("class P:\n    sequences = []\ndef f(p, active):\n    p.sequences.append(1)\n"
                        "    active.select = True\n")
        self.assertEqual(got, set())


class AgainIfHung(unittest.TestCase):
    def run_seq(self, statuses):
        labels = []

        def run(label):
            labels.append(label)
            return {"status": statuses[len(labels) - 1]}
        return run, labels

    def test_hung_once(self):
        run, labels = self.run_seq(["TIMEOUT", "OK"])
        r = ac.again_if_hung(run, "4.5-s03", 30)
        self.assertEqual((r["status"], r.get("hung_once"), labels), ("OK", True, ["4.5-s03", "4.5-s03h"]))

    def test_really_hangs(self):
        run, labels = self.run_seq(["TIMEOUT", "TIMEOUT"])
        r = ac.again_if_hung(run, "x", 30)
        self.assertEqual((r["status"], r.get("hung_twice"), len(labels)), ("TIMEOUT", True, 2))

    def test_not_hung(self):
        run, labels = self.run_seq(["CRASH"])
        self.assertEqual((ac.again_if_hung(run, "x", 30)["status"], len(labels)), ("CRASH", 1))

    def test_report_names_it(self):
        r = {"4.5": {"status": "OK", "mode": "OBJECT"}, "5.3": {"status": "OK", "mode": "OBJECT", "hung_once": True,
                                                               "limit": 30}}
        self.assertIn("second try in 5.3", ac.source_text(r, ("4.5", "5.3")))


class InParallel(unittest.TestCase):
    def test_same_as_one_at_a_time(self):
        import time
        items = [5, 1, 4, 2, 3]

        def fn(x):
            time.sleep(x / 200)   # later items finish first: the result must still be per item
            return x * 10
        old = ac.WINDOW_JOBS
        try:
            for n in (1, 4):
                ac.WINDOW_JOBS = n
                got = ac.in_parallel(fn, items)
                self.assertEqual(got, {x: x * 10 for x in items})
                self.assertEqual(list(got), items)
        finally:
            ac.WINDOW_JOBS = old

    def test_jobs_from(self):
        self.assertEqual(ac.jobs_from("3"), 3)
        self.assertTrue(1 <= ac.jobs_from("auto") <= 4)
        with self.assertRaises(ac.SetupError):
            ac.jobs_from("0")


if __name__ == "__main__":
    unittest.main()
