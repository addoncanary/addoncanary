"""Self-check: run every case (operator errors, console errors, crashes, hangs, mode search, danger
check, recipe chain with restarts, Grease Pencil and camera scenes, the add-on's own state) in both
Blender versions and compare with what we expect.
Exit code 0 = everything as expected.

    python src/selftest.py            # all cases, a few minutes, opens Blender windows briefly
    python src/selftest.py --no-gui   # background cases only
    python src/selftest.py --jobs 1   # one Blender at a time (default: auto, as in addoncanary.py)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run import ICON, ROOT, run_once  # noqa: E402
from addoncanary import recipe_pass  # noqa: E402

SELFTEST = os.path.join(ROOT, "tests", "fixtures", "canary_selftest.py")
SELFTEST_RECIPE = os.path.join(ROOT, "tests", "fixtures", "canary_selftest_recipe.py")
STORYPENCIL = os.path.join(ROOT, "addons", "storypencil-1.2.0.zip")

MOUSE = ["--enable-event-simulate"]

# (name, run_once kwargs, expected status in 4.5, expected status in 5.3)
CASES = [
    ("selftest ok", dict(addon=SELFTEST, op="canary_selftest.ok"), "OK", "OK"),
    ("selftest exception", dict(addon=SELFTEST, op="canary_selftest.fail"), "ERROR", "ERROR"),
    ("selftest handler error", dict(addon=SELFTEST, op="canary_selftest.handler_error"),
     "CONSOLE_ERROR", "CONSOLE_ERROR"),
    ("selftest dialog only", dict(addon=SELFTEST, op="canary_selftest.dialog"), "NOT_FINISHED", "NOT_FINISHED"),
    ("selftest poll fails", dict(addon=SELFTEST, op="canary_selftest.needs_mesh"), "POLL_FAILED", "POLL_FAILED"),
    ("v1: modes tried until poll ok", dict(addon=SELFTEST, op="canary_selftest.needs_mesh", try_modes=True),
     "OK in EDIT", "OK in EDIT"),
    ("v1: danger check", dict(addon=SELFTEST), "only renders_via_class,renders_via_helper,write_png,writes_file",
     "only renders_via_class,renders_via_helper,write_png,writes_file"),
    ("v1: recipe chain + restarts", dict(addon=SELFTEST, recipe=SELFTEST_RECIPE), "steps as expected",
     "steps as expected"),
    ("v4: Grease Pencil edit mode", dict(addon=SELFTEST, op="canary_selftest.needs_gp_edit", try_modes=True),
     "OK in GP_EDIT", "OK in GP_EDIT"),
    ("v4: 3D view through camera", dict(addon=SELFTEST, op="canary_selftest.needs_camera_view", try_modes=True),
     "OK in CAMERA_VIEW", "OK in CAMERA_VIEW"),
    ("v5: sequencer with strips", dict(addon=SELFTEST, op="canary_selftest.needs_strips", try_modes=True, gui=True),
     "OK in SEQUENCER", "OK in SEQUENCER"),
    ("v5: removed sequences API", dict(addon=SELFTEST, op="canary_selftest.old_sequences_api", try_modes=True),
     "OK in OBJECT", "ERROR in OBJECT"),
    ("v5: poll() uses removed API", dict(addon=SELFTEST, op="canary_selftest.poll_old_api", try_modes=True),
     "OK in OBJECT", "POLL_ERROR in None"),
    ("v5: annotation", dict(addon=SELFTEST, op="canary_selftest.needs_annotation", try_modes=True, gui=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v4: no state, poll fails", dict(addon=SELFTEST, op="canary_selftest.needs_state", try_modes=True),
     "POLL_FAILED in None", "POLL_FAILED in None"),
    ("v4: state from add-on's own op", dict(addon=SELFTEST, op="canary_selftest.needs_state", try_modes=True,
                                            probe_args=["--setup", "canary_selftest.make_state"]),
     "OK in OBJECT", "OK in OBJECT"),
    ("v6: operator in its own editor", dict(addon=SELFTEST, op="canary_selftest.seq_shortcut", try_modes=True),
     "OK in SEQUENCER", "OK in SEQUENCER"),
    ("v6: panels and menus (draw)", dict(addon=SELFTEST, probe_args=["--draw"]),
     "CANARY_PT_panel OK, SEQUENCER_HT_header:draw_strip_count OK",
     "CANARY_PT_panel OK, SEQUENCER_HT_header:draw_strip_count ERROR"),
    ("v7: reads our test file", dict(addon=SELFTEST, op="canary_selftest.import_image", try_modes=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v7: same without a test file", dict(addon=SELFTEST, op="canary_selftest.import_image", try_modes=True,
                                          probe_args=["--no-test-files"]), "ERROR in OBJECT", "ERROR in OBJECT"),
    ("v7: only images selected", dict(addon=SELFTEST, op="canary_selftest.needs_only_images", try_modes=True,
                                      gui=True), "OK in SEQUENCER_ONLY_IMAGE", "OK in SEQUENCER_ONLY_IMAGE"),
    ("v8: timeline marker", dict(addon=SELFTEST, op="canary_selftest.needs_marker", try_modes=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v8: invoke, strip under mouse", dict(addon=SELFTEST, op="canary_selftest.mouse_strip", try_modes=True, gui=True,
                                           probe_args=["--mouse"], blender_args=MOUSE),
     "OK in SEQUENCER", "OK in SEQUENCER"),
    ("v8: modal, ends on Esc", dict(addon=SELFTEST, op="canary_selftest.modal_esc", try_modes=True, gui=True,
                                    probe_args=["--mouse"], blender_args=MOUSE), "OK in OBJECT", "OK in OBJECT"),
    ("v8: invoke opens a dialog", dict(addon=SELFTEST, op="canary_selftest.dialog", try_modes=True, gui=True,
                                       probe_args=["--mouse"], blender_args=MOUSE),
     "NEEDS_INPUT in OBJECT", "NEEDS_INPUT in OBJECT"),
    ("v8: modal() raises", dict(addon=SELFTEST, op="canary_selftest.modal_broken", try_modes=True, gui=True,
                                probe_args=["--mouse"], blender_args=MOUSE),
     "CONSOLE_ERROR in OBJECT", "CONSOLE_ERROR in OBJECT"),
    ("v9: operator refuses", dict(addon=SELFTEST, op="canary_selftest.refuses", try_modes=True),
     "NOT_FINISHED in OBJECT", "NOT_FINISHED in OBJECT"),
    ("v9: __init__ TypeError", dict(addon=SELFTEST, op="canary_selftest.bad_init", try_modes=True),
     "ERROR in OBJECT", "ERROR in OBJECT"),
    ("v9: cancels, two objects", dict(addon=SELFTEST, op="canary_selftest.two_objects", try_modes=True),
     "OK in OBJECT_TWO", "OK in OBJECT_TWO"),
    ("v9: two selected bones", dict(addon=SELFTEST, op="canary_selftest.two_bones", try_modes=True),
     "OK in POSE_TWO", "OK in POSE_TWO"),
    ("v9: curve in edit mode", dict(addon=SELFTEST, op="canary_selftest.curve_edit", try_modes=True),
     "OK in EDIT_CURVE", "OK in EDIT_CURVE"),
    ("v9: no retry on another type", dict(addon=SELFTEST, op="canary_selftest.edit_cancels", try_modes=True),
     "NOT_FINISHED in EDIT", "NOT_FINISHED in EDIT"),
    ("v11: one selected face", dict(addon=SELFTEST, op="canary_selftest.one_face", try_modes=True),
     "OK in EDIT_ONE_FACE", "OK in EDIT_ONE_FACE"),
    ("v11: poll() wants a saved file", dict(addon=SELFTEST, op="canary_selftest.needs_saved_file", try_modes=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v11: save your file first", dict(addon=SELFTEST, op="canary_selftest.refuses_unsaved", try_modes=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v13: poll() wants a setting", dict(addon=SELFTEST, op="canary_selftest.needs_master_scene", try_modes=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v13: no setting, does nothing", dict(addon=SELFTEST, op="canary_selftest.needs_target", try_modes=True),
     "OK in OBJECT", "OK in OBJECT"),
    ("v9: the add-on's own object", dict(addon=SELFTEST, op="canary_selftest.needs_made_object", try_modes=True,
                                          probe_args=["--setup", "canary_selftest.make_object"]),
     "OK in ADDON_OBJECT", "OK in ADDON_OBJECT"),
    ("selftest crash", dict(addon=SELFTEST, op="canary_selftest.crash"), "CRASH", "CRASH"),
    ("selftest hang", dict(addon=SELFTEST, op="canary_selftest.hang", timeout=15), "TIMEOUT", "TIMEOUT"),
    ("storypencil setup, background",
     dict(addon=STORYPENCIL, op="storypencil.setup", area="VIEW_3D"), "OK", "ERROR"),
    ("storypencil setup, window",
     dict(addon=STORYPENCIL, op="storypencil.setup", area="VIEW_3D", gui=True,
          template="2D_Animation", settle=4), "OK", "CRASH"),
]


def special(name, version, kw, out_root, label):
    """Run one case; returns (status text, number of operators, seconds)."""
    if "recipe" in kw:
        src = open(kw["recipe"], encoding="utf-8").read()
        expected = eval(src.split("EXPECTED = ", 1)[1])   # plain dict literal at the end of the file
        res = recipe_pass(version, kw["addon"], kw["recipe"], os.path.join(out_root, label), timeout=15)
        got = {sid: r["status"] for sid, r in res["steps"].items()}
        bad = {k: (v, got.get(k)) for k, v in expected.items() if got.get(k) != v}
        st = "steps as expected" if not bad else "mismatch " + ", ".join(f"{k}: want {w} got {g}" for k, (w, g) in bad.items())
        return st, len(got), res["seconds"]
    s = run_once(version, out_root=out_root, label=label, **kw)
    n_ops = len(s["operators"])
    if name == "v1: danger check":
        risky = sorted(o["id"].split(".")[1] for o in s["operators"] if o.get("danger"))
        return ("only " + ",".join(risky)) if risky else "none found", n_ops, s["seconds"]
    if name.startswith("v6: panels"):
        items = (s.get("draw") or {}).get("items") or []
        return ", ".join(f"{i['id']} {i['status']}" for i in items) or "nothing drawn", n_ops, s["seconds"]
    st = s["verdict"]["status"]
    if kw.get("try_modes"):
        st += f" in {(s.get('run_record') or {}).get('object_mode')}"
    return st, n_ops, s["seconds"]


# 💡 hints for real 5.3 error texts: (error text, words the hint must contain); 4.5 -> 5.3 API diff
HINT_CASES = [
    ("AttributeError: 'SequenceEditor' object has no attribute 'sequences'", ["SequenceEditor.sequences", "strips"]),
    ("TypeError: StripsTopLevel.new_effect(): was called with invalid keyword argument(s) (frame_end), "
     "expected (name, type, channel, frame_start, length, input1, input2)", ["frame_end", "length"]),
    ("TypeError: StripsTopLevel.new_effect(): error with keyword argument \"type\" -  enum \"TRANSFORM\" "
     "not found in ('CROSS', 'ADD')", ["'TRANSFORM'", "no direct replacement"]),
    ("AttributeError: 'BMLoopUV' object has no attribute 'select'", ["uv_select_vert", "hasattr"]),
    ("AttributeError: Calling operator \"bpy.ops.mesh.loop_multi_select\" error, could not be found",
     ["select_edge_loop_multi", "select_edge_ring_multi"]),
    ("TypeError: bpy_struct: item.attr = val: enum \"BLENDER_EEVEE_NEXT\" not found in ('BLENDER_EEVEE')",
     ["RenderSettings.engine", "'BLENDER_EEVEE'"]),
    ("TypeError: bpy_struct: item.attr = val: enum \"FFMPEG\" not found in ('AVIF', 'JPEG', 'PNG')",
     ["media_type = 'VIDEO'", "hasattr"]),
]


def hint_cases():
    import apidiff
    d = apidiff.get_diff("4.5", "5.3")
    bad = 0
    for text, words in HINT_CASES:
        h = apidiff.hint(d, text) or ""
        ok = all(w in h for w in words)
        bad += not ok
        print(f"{'hint: ' + text.split(':')[1].strip()[:26]:<32} {'✅' if ok else '❌'} {h[:110] or 'no hint'}")
    return bad


def code_scan_case():
    """The fixture's never_runs operator: poll() never passes, so only reading the code finds its removed
    name; its hasattr() use is handled and must not be listed."""
    import apidiff
    import codescan
    res = codescan.scan(SELFTEST, apidiff.get_diff("4.5", "5.3"))
    got = ", ".join(f"{i['name']} {'sure' if i['sure'] else 'possible'}" for i in res["items"]) + f", {res['guarded']} handled"
    want = "SequenceEditor.sequences sure, context.selected_sequences sure, 1 handled"
    ok = got == want
    print(f"{'code scan: never-run operator':<32} {'✅' if ok else '❌'} {got}" + ("" if ok else f" (expected {want})"))
    return not ok


def variants_case(out_root):
    """Other property values: the listing picks them (each other enum item, each bool flipped), each runs in
    its own Blender; the new version runs the old version's list. source='STRIPS' reads a name removed in 5.0."""
    import addoncanary
    lst = run_once("4.5", SELFTEST, out_root=out_root, label="4.5-variants-list")
    op = next(o for o in lst["operators"] if o["id"] == "canary_selftest.value_breaks")
    ops = [op]
    got, lists = [], None
    for v in ("4.5", "5.3"):
        res, _ = addoncanary.standard_pass(v, SELFTEST, ops, os.path.join(out_root, f"{v}-variants"), timeout=30,
                                           settle=0, variant_lists=lists)
        r = res[op["id"]]
        lists = {op["id"]: r.get("variant_list")}
        got.append(f"{r['status']}; " + ", ".join(f"{addoncanary.props_text(x['props'])} {x['status']}"
                                                  for x in r.get("variants") or []))
    want = ["OK; source='STRIPS' OK, twice=True OK", "OK; source='STRIPS' ERROR, twice=True OK"]
    ok = got == want
    print(f"{'v10: other property values':<32} {'✅' if ok else '❌'} 4.5: {got[0]} · 5.3: {got[1]}"
          + ("" if ok else f" (expected {want})"))
    return not ok


def retry_case(out_root):
    """standard_pass: an operator that cancels on the standard scene works after the add-on's own operator."""
    import addoncanary
    ops = [{"id": "canary_selftest.make_state", "kind": "execute", "methods": ["execute"]},
           {"id": "canary_selftest.cancels_without_state", "kind": "execute", "methods": ["execute"]}]
    bad, got = 0, []
    for v in ("4.5", "5.3"):
        res, _ = addoncanary.standard_pass(v, SELFTEST, ops, os.path.join(out_root, f"{v}-retry"), timeout=30, settle=0)
        r = res["canary_selftest.cancels_without_state"]
        st = r["status"] + (" after the add-on's own operators" if r.get("after_nothing") else "")
        bad += st != "OK after the add-on's own operators"
        got.append(st)
    print(f"{'v10: did nothing, then after own':<32} {'✅' if not bad else '❌'} 4.5: {got[0]} · 5.3: {got[1]}")
    return bad


def hang_case(out_root):
    """standard_pass: an operator that really hangs is run once more and keeps its TIMEOUT."""
    import addoncanary
    ops = [{"id": "canary_selftest.hang", "kind": "execute", "methods": ["execute"]}]
    got = []
    for v in ("4.5", "5.3"):
        res, _ = addoncanary.standard_pass(v, SELFTEST, ops, os.path.join(out_root, f"{v}-hang"), timeout=8, settle=0)
        r = res["canary_selftest.hang"]
        got.append(r["status"] + (", hung twice" if r.get("hung_twice") else ""))
    ok = got == ["TIMEOUT, hung twice"] * 2
    print(f"{'v12: hangs, run once more':<32} {'✅' if ok else '❌'} 4.5: {got[0]} · 5.3: {got[1]}")
    return not ok


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    no_gui = "--no-gui" in sys.argv
    out_root = os.path.join(ROOT, "reports", "tmp", "selftest")
    rows, bad = [], 0
    from addoncanary import jobs_from
    jobs = jobs_from(sys.argv[sys.argv.index("--jobs") + 1] if "--jobs" in sys.argv else "auto")
    cases = [c for c in CASES if not (no_gui and c[1].get("gui"))]
    todo = [(name, kw, version, f"{version}-{name.replace(' ', '_').replace(',', '').replace(':', '')}")
            for name, kw, *expected in cases for version in ("4.5", "5.3")]
    # every case is its own Blender process with its own run folder: several at a time, printed in order
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {t[3]: pool.submit(special, t[0], t[2], t[1], out_root, t[3]) for t in todo}
    for name, kw, *expected in cases:
        got = []
        for version, exp in zip(("4.5", "5.3"), expected):
            label = f"{version}-{name.replace(' ', '_').replace(',', '').replace(':', '')}"
            st, n_ops, secs = futures[label].result()
            ok = st == exp
            bad += not ok
            got.append(f"{ICON.get(st.split()[0], '✅' if ok else '?')} {st}" + ("" if ok else f" (expected {exp})")
                       + f" [{n_ops} ops, {secs}s]")
        rows.append((name, *got))
        print(f"{name:<32} 4.5: {got[0]:<40} 5.3: {got[1]}", flush=True)
    bad += retry_case(out_root)
    bad += hang_case(out_root)
    bad += variants_case(out_root)
    bad += hint_cases()
    bad += code_scan_case()
    print(f"\n{'ALL AS EXPECTED' if not bad else f'{bad} UNEXPECTED RESULT(S)'}  · runs in {out_root}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
