"""Python API changes between two Blender versions, and fix hints for error messages.

    python src/apidiff.py 4.5 5.3 --md api-changes.md       # Blender versions or executables
    python src/apidiff.py old.json new.json --out diff.json  # or two dumps made by src/api_dump.py

The diff is a table: for every type/context/operator name that disappeared,
the best candidates that exist in the new version (preferring ones that also
exist in the old version, so the fix keeps working there).

`get_diff(old, new)` dumps both Blenders once (cached in reports/tmp/api-cache/);
`hint(diff, error_text)` turns an error message into a one-line suggestion.
"""
import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(HERE), "reports", "tmp", "api-cache")
DIFF_FORMAT = 6   # bump when diff() output changes, so old cached diffs are rebuilt
DUMP_FORMAT = 3   # bump when api_dump.py output changes, so old cached dumps are remade

# Word-level renames Blender has done; used to guess replacements by name.
WORD_RENAMES = [
    ("sequences", "strips"), ("sequence", "strip"),
    ("grease_pencils", "annotations"), ("grease_pencil", "annotation"),
]

# Changes that a name diff can't explain: (regex on the error text, note).
# Only facts checked against both Blender builds or the official release notes.
NOTES = [
    (r"Context missing sequencer scene|sequencer_scene",
     "Since 5.0 the Video Sequencer edits its own scene, `context.workspace.sequencer_scene` "
     "(new in 5.0), not the window scene. Set it before calling sequencer operators."),
    (r"'BMLoopUV' object has no attribute 'select(_edge)?'",
     "In 5.0 the UV selection moved from the UV layer to the loop: `loop[uv_layer].select` is now "
     "`loop.uv_select_vert`, `.select_edge` is `loop.uv_select_edge` (set them with "
     "`uv_select_vert_set()` / `uv_select_edge_set()`). 4.5 has only the old names: "
     "`hasattr(loop, \"uv_select_vert\")` tells which one to use."),
    (r"bpy\.ops\.mesh\.loop_multi_select",
     "In 5.x it is split in two: `bpy.ops.mesh.select_edge_loop_multi()` (was `ring=False`) and "
     "`bpy.ops.mesh.select_edge_ring_multi()` (was `ring=True`). 4.5 has only the old one: "
     "choose by `bpy.app.version`."),
    (r"'CompositorNode\w+' object has no attribute",
     "In 5.0 many compositor node options became input sockets: "
     "look for it in `node.inputs[...]` (`default_value`)."),
    (r"enum \"FFMPEG\" not found",
     "In 5.3 a video format is chosen in two steps: first `image_settings.media_type = 'VIDEO'`, "
     "then `file_format = 'FFMPEG'`. 4.5 has no `media_type`: guard it with "
     "`hasattr(image_settings, \"media_type\")`."),
]


def _rename_guesses(name):
    out = set()
    for old, new in WORD_RENAMES:
        if old in name:
            out.add(name.replace(old, new))
            out.add(name.replace("_" + old, "").replace(old + "_", ""))
    out.discard(name)
    return out


def _members(t):
    m = {}
    for k, v in t.get("properties", {}).items():
        m[k] = ("prop", v.get("type"), v.get("fixed_type"))
    for k in t.get("functions", {}):
        m[k] = ("func", None, None)
    for k in t.get("python", []):   # defined in Blender's Python code (dumps format 3+)
        m.setdefault(k, ("py", None, None))
    return m


def _candidates(name, kind, old_pool, new_pool, limit=3):
    """Names in new_pool that could replace `name`. old_pool tells which also work in the old version."""
    scored = []
    guesses = _rename_guesses(name)
    for cand, ckind in new_pool.items():
        if cand == name:
            continue
        ratio = difflib.SequenceMatcher(None, name, cand).ratio()
        score = ratio
        same_kind = kind is not None and ckind is not None and kind[:2] == ckind[:2]
        same_target = same_kind and kind[2] and kind[2] == ckind[2]
        if same_kind:
            score += 0.1
        if same_target:
            score += 0.2
            # A pointer to the same type that appeared when this one went away.
            if cand not in old_pool:
                score += 0.4
        sure = cand in guesses
        if sure:
            score += 1.0
        elif cand in old_pool:
            # Both names lived side by side in the old version: two different things, not a rename.
            continue
        if sure or score >= 1.0:
            scored.append((score, cand, sure))
    scored.sort(reverse=True)
    return [{"name": c, "in_old": c in old_pool, "score": round(s, 2), "sure": sure}
            for s, c, sure in scored[:limit]]


def _type_candidates(name, ot, nt, added, limit=3):
    """Removed type -> new types with mostly the same members (e.g. GreasePencilLayers -> AnnotationLayers)."""
    om = set(_members(ot[name]))
    scored = []
    for cand in added:
        nm = set(_members(nt[cand]))
        if not om or not nm:
            continue
        overlap = len(om & nm) / len(om | nm)
        ratio = difflib.SequenceMatcher(None, name, cand).ratio()
        if overlap >= 0.6:
            scored.append((overlap + 0.3 * ratio, cand, overlap >= 0.8))
    scored.sort(reverse=True)
    return [{"name": c, "in_old": False, "score": round(s, 2), "sure": sure}
            for s, c, sure in scored[:limit]]


def _func(info):
    """{"params": [...], "enums": {...}} for a function entry (old dumps had a plain list)."""
    return info if isinstance(info, dict) else {"params": list(info or []), "enums": {}}


def _enum_change(key, old_items, new_items, res):
    gone = sorted(set(old_items) - set(new_items))
    if gone:
        added = sorted(set(new_items) - set(old_items))
        res["enum_items_removed"][key] = {
            g: ([m] if (m := max(added, key=lambda a: difflib.SequenceMatcher(None, g, a).ratio(), default=None))
                and difflib.SequenceMatcher(None, g, m).ratio() >= 0.7 else []) for g in gone}


def _params_and_enums(res, old, new):
    """Removed function arguments, and removed enum values of function arguments, properties and
    operator properties (e.g. new_effect(frame_end=) and new_effect(type='TRANSFORM') in 5.0)."""
    res["params_removed"] = {}       # "Type.func" -> {argument: [replacement candidates]}
    res["enum_items_removed"] = {}   # "Type.func(arg)" / "Type.prop" / "bpy.ops.x.y(prop)" -> {value: [replacement]}
    ot, nt = old["types"], new["types"]
    pairs = [(n, n) for n in sorted(set(ot) & set(nt))]
    pairs += [(n, c[0]["name"]) for n, c in res["types_removed"].items() if c]   # renamed types
    for on, nn in pairs:
        of, nf = ot[on].get("functions", {}), nt[nn].get("functions", {})
        for fn in sorted(set(of) & set(nf)):
            a, b = _func(of[fn]), _func(nf[fn])
            gone = [p for p in a["params"] if p not in b["params"]]
            added = [p for p in b["params"] if p not in a["params"]]
            if gone:
                cands = {}
                for g in gone:
                    c = _candidates(g, None, {k: None for k in a["params"]}, {k: None for k in b["params"]})
                    if not c and len(gone) == 1 and len(added) == 1:   # one went, one came: likely the replacement
                        c = [{"name": added[0], "in_old": False, "score": 0, "sure": False}]
                    cands[g] = c
                res["params_removed"][f"{nn}.{fn}"] = cands
            for p, items in a.get("enums", {}).items():
                if p in b.get("enums", {}):
                    _enum_change(f"{nn}.{fn}({p})", items, b["enums"][p], res)
        op_, np_ = ot[on].get("properties", {}), nt[nn].get("properties", {})
        for p in sorted(set(op_) & set(np_)):
            if "items" in op_[p] and "items" in np_[p]:
                _enum_change(f"{nn}.{p}", op_[p]["items"], np_[p]["items"], res)
    oe, ne = old.get("operator_enums", {}), new.get("operator_enums", {})
    for op in sorted(set(oe) & set(ne)):
        for p in sorted(set(oe[op]) & set(ne[op])):
            _enum_change(f"bpy.ops.{op}({p})", oe[op][p], ne[op][p], res)


def diff(old, new):
    res = {"old": old["blender"], "new": new["blender"],
           "types_removed": {}, "types_added": [], "members_removed": {},
           "members_added": {}, "context_removed": {}, "operators_removed": {},
           "operator_props_removed": {}}
    ot, nt = old["types"], new["types"]

    res["types_added"] = sorted(set(nt) - set(ot))
    for name in sorted(set(ot) - set(nt)):
        res["types_removed"][name] = _type_candidates(name, ot, nt, res["types_added"])

    children = {}   # new version: type -> its direct subclasses
    for n, t in nt.items():
        if t.get("base"):
            children.setdefault(t["base"], []).append(n)

    def in_subclass(name, member):
        """5.x moved some members down to a new subclass, and the collections now hold that subclass
        (FilePaths.asset_libraries: UserAssetLibrary -> PreferencesAssetLibrary with .path): not removed."""
        todo = list(children.get(name, []))
        while todo:
            c = todo.pop()
            if member in _members(nt[c]):
                return True
            todo += children.get(c, [])
        return False

    for name in sorted(set(ot) & set(nt)):
        om, nm = _members(ot[name]), _members(nt[name])
        gone = sorted(g for g in set(om) - set(nm) if not in_subclass(name, g))
        if gone:
            res["members_removed"][name] = {g: _candidates(g, om[g], om, nm) for g in gone}
        added = sorted(set(nm) - set(om))
        if added:
            res["members_added"][name] = added

    oc = {m for v in old["context"].values() for m in v}
    nc = {m for v in new["context"].values() for m in v}
    # Context also exposes the properties of bpy.types.Context itself.
    oc |= set(_members(ot.get("Context", {})))
    nc |= set(_members(nt.get("Context", {})))
    for g in sorted(oc - nc):
        res["context_removed"][g] = _candidates(g, None, {k: None for k in oc}, {k: None for k in nc})

    _params_and_enums(res, old, new)
    # Property names that point to a type which lost something (Scene.sequence_editor -> SequenceEditor),
    # and member names no type of the new version has: src/codescan.py guesses with them what a name
    # in the add-on's code is (`scene.sequence_editor.sequences` is SequenceEditor.sequences).
    lost = set(res["members_removed"]) | {k.split(".")[0] for k in res["params_removed"]}
    lost |= {k.split(".")[0] for k in res["enum_items_removed"] if not k.startswith("bpy.ops.")}
    points = {}   # property name -> every type it points to anywhere (`active` -> Bone, Strip, ...)
    for t in ot.values():
        for p, v in t.get("properties", {}).items():
            if v.get("fixed_type"):
                points.setdefault(p, set()).add(v["fixed_type"])
    holders = {}  # property name -> {"types": lost types it may point to, "unsure": members another type it
    for p, ts in sorted(points.items()):   # may point to still has (`active.select`: Bone lost it, Strip not)
        lt = ts & lost
        if not lt:
            continue
        gone = set().union(*(set(res["members_removed"].get(t, {})) for t in lt))
        unsure = sorted(m for m in gone if any(t in nt and m in _members(nt[t]) for t in ts))
        holders[p] = {"types": sorted(lt), "unsure": unsure}
    res["holders"] = holders
    everywhere = set()
    for t in nt.values():
        everywhere |= set(_members(t))
    res["members_gone"] = sorted({m for ms in res["members_removed"].values() for m in ms} - everywhere)
    oo, no = old["operators"], new["operators"]
    for g in sorted(set(oo) - set(no)):
        res["operators_removed"][g] = _candidates(g, None, {k: None for k in oo}, {k: None for k in no})
    for g in sorted(set(oo) & set(no)):
        if isinstance(oo[g], list) and isinstance(no[g], list):
            gone = sorted(set(oo[g]) - set(no[g]))
            if gone:
                res["operator_props_removed"][g] = gone
    return res


_ATTR = re.compile(r"'(\w+)' object has no attribute '(\w+)'")
_OP = re.compile(r"(?:Calling operator \"bpy\.ops\.|bpy\.ops\.)(\w+\.\w+)")


_ANY_ATTR = re.compile(r"has no attribute '(\w+)'")


def _fmt(cands, old, new):
    if not cands:
        return f"exists in {old} but not in {new}; no direct replacement found."
    c = cands[0]
    s = f"exists in {old} but not in {new}. " + ("Use" if c["sure"] else "Maybe") + f" `{c['name']}`"
    s += f" (also in {old}, so the fix works in both)." if c["in_old"] else f" (new in {new})."
    return s


# Blender's own texts (4.5 and 5.3 alike):
#   StripsTopLevel.new_effect(): was called with invalid keyword argument(s) (frame_end), expected (...)
#   StripsTopLevel.new_effect(): error with keyword argument "type" -  enum "TRANSFORM" not found in (...)
#   bpy_struct: item.attr = val: enum "BLENDER_EEVEE_NEXT" not found in (...)
#   Converting py args to operator properties: enum "X" not found in (...)
#   Converting py args to operator properties:: keyword "x" unrecognized
_FN_KW = re.compile(r"(\w+)\.(\w+)\(\): was called with invalid keyword argument\(s\) \(([^)]*)\)")
_FN_ENUM = re.compile(r"(\w+)\.(\w+)\(\): error with keyword argument \"(\w+)\" -\s*enum \"(\w+)\" not found")
_ENUM = re.compile(r"enum \"(\w+)\" not found")
_OP_KW = re.compile(r"keyword \"(\w+)\" unrecognized")


def _enum_hint(d, key, value, old, new):
    repl = d["enum_items_removed"][key][value]
    s = f"`'{value}'` for `{key}` exists in {old} but not in {new}"
    return s + (f". Maybe `'{repl[0]}'` (new in {new})." if repl else "; no direct replacement found.")


def _arg_hints(d, text, old, new):
    """Hints for removed function arguments and removed enum values."""
    if "params_removed" not in d:
        return []
    m = _FN_KW.search(text)
    if m:
        typ, fn, args = m.groups()
        gone = d["params_removed"].get(f"{typ}.{fn}", {})
        out = []
        for a in [x.strip() for x in args.split(",")]:
            if a in gone:
                c = gone[a]
                s = f"`{typ}.{fn}({a}=...)` exists in {old} but not in {new}"
                s += (f". Maybe `{c[0]['name']}` (new in {new}, so the fix needs a version check)." if c
                      else "; no direct replacement found.")
                out.append(s)
        return out
    m = _FN_ENUM.search(text)
    if m:
        typ, fn, arg, value = m.groups()
        key = f"{typ}.{fn}({arg})"
        if value in d["enum_items_removed"].get(key, {}):
            return [_enum_hint(d, key, value, old, new)]
        return []
    m = _ENUM.search(text)
    if m:   # property or operator: the text names only the value
        value = m.group(1)
        op = _OP.search(text)
        keys = [k for k, v in d["enum_items_removed"].items() if value in v]
        if "operator properties" in text:     # an operator argument
            keys = [k for k in keys if k.startswith("bpy.ops.")]
            if op:
                keys = [k for k in keys if k.startswith(f"bpy.ops.{op.group(1)}(")] or keys
        else:                                  # a property: "Type.prop" keys only
            keys = [k for k in keys if "(" not in k]
        if 1 <= len(keys) <= 3:
            return [_enum_hint(d, k, value, old, new) for k in keys[:1]] + (
                [f"(also a removed value of {', '.join('`' + k + '`' for k in keys[1:])})"] if len(keys) > 1 else [])
        return []
    m = _OP_KW.search(text)
    op = _OP.search(text)
    if m and op and m.group(1) in d.get("operator_props_removed", {}).get(op.group(1), []):
        return [f"argument `{m.group(1)}` of `bpy.ops.{op.group(1)}` exists in {old} but not in {new}."]
    return []


def hint(d, error_text):
    """Suggestion for an error message, or None."""
    old, new = d["old"].split()[0], d["new"].split()[0]
    out = []
    m = _ATTR.search(error_text)
    if m:
        typ, attr = m.groups()
        if typ == "Context" and attr in d["context_removed"]:
            out.append(f"`context.{attr}` " + _fmt(d["context_removed"][attr], old, new))
        elif attr in d["members_removed"].get(typ, {}):
            out.append(f"`{typ}.{attr}` " + _fmt(d["members_removed"][typ][attr], old, new))
    if not out:
        m = _ANY_ATTR.search(error_text)
        if m and m.group(1) in d["types_removed"]:
            out.append(f"type `bpy.types.{m.group(1)}` " + _fmt(d["types_removed"][m.group(1)], old, new))
    if not out:
        m = _OP.search(error_text)
        if m and m.group(1) in d["operators_removed"]:
            out.append(f"operator `bpy.ops.{m.group(1)}` " + _fmt(d["operators_removed"][m.group(1)], old, new))
    if not out:
        out += _arg_hints(d, error_text, old, new)
    for pattern, note in NOTES:
        if re.search(pattern, error_text):
            out.append(note)
            break
    return " ".join(out) or None


def to_markdown(d):
    old, new = d["old"], d["new"]
    lines = [f"# Python API changes: Blender {old} → {new}", "",
             "Generated by AddonCanary `src/apidiff.py` from the RNA of both versions. "
             "“Replacement” is matched by name and type: **use** = renamed the usual way, "
             "*maybe* = a guess, check it before using.", ""]

    def section(title, items, prefix=""):
        if not items:
            return
        lines.extend([f"## {title} ({len(items)})", "", f"| Not in {new} | Replacement | Also in {old} |",
                      "| --- | --- | --- |"])
        for name, cands in items:
            c = cands[0] if cands else None
            rep = "—" if not c else (f"**use** `{c['name']}`" if c["sure"] else f"*maybe* `{c['name']}`")
            lines.append(f"| `{prefix}{name}` | {rep} | " + ("yes" if c and c["in_old"] else ("no" if c else "")) + " |")
        lines.append("")

    section("Context members removed", sorted(d["context_removed"].items()), "context.")
    mem = [(f"{t}.{m}", c) for t, ms in d["members_removed"].items() for m, c in ms.items()]
    section("Properties and functions removed", mem)
    section("Types removed", sorted(d["types_removed"].items()))
    section("Operators removed", sorted(d["operators_removed"].items()), "bpy.ops.")
    if d["operator_props_removed"]:
        lines.extend([f"## Operator arguments removed ({len(d['operator_props_removed'])})", ""])
        for op, props in sorted(d["operator_props_removed"].items()):
            lines.append(f"- `bpy.ops.{op}`: " + ", ".join(f"`{p}`" for p in props))
        lines.append("")
    if d.get("params_removed"):
        lines.extend([f"## Function arguments removed ({len(d['params_removed'])} functions)", "",
                      f"| Function | Argument not in {new} | *Maybe* |", "| --- | --- | --- |"])
        for fn, args in sorted(d["params_removed"].items()):
            for a, c in args.items():
                lines.append(f"| `{fn}()` | `{a}` | {('`' + c[0]['name'] + '`') if c else '—'} |")
        lines.append("")
    if d.get("enum_items_removed"):
        lines.extend([f"## Enum values removed ({len(d['enum_items_removed'])} enums)", "",
                      f"| Enum | Values not in {new} (*maybe* replacement) |", "| --- | --- |"])
        for key, vals in sorted(d["enum_items_removed"].items()):
            lines.append(f"| `{key}` | " + ", ".join(
                f"`{v}`" + (f" (*{r[0]}*)" if r else "") for v, r in vals.items()) + " |")
        lines.append("")
    return "\n".join(lines)


# --- dumps from real Blender builds, cached ------------------------------------------
def _build_key(exe):
    st = os.stat(exe)
    return hashlib.sha1(f"{os.path.abspath(exe)}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]


def get_dump(version, timeout=300):
    """API dump of one Blender ('4.5' or a path to the executable), made once per build and cached."""
    from run import find_blender   # here, so the module also works without run.py (two .json files)
    exe = find_blender(version)
    path = os.path.join(CACHE, f"api-{_build_key(exe)}-f{DUMP_FORMAT}.json")
    if not os.path.isfile(path):
        os.makedirs(CACHE, exist_ok=True)
        with tempfile.TemporaryDirectory() as cfg:
            env = dict(os.environ, BLENDER_USER_RESOURCES=cfg)
            p = subprocess.run([exe, "--background", "--factory-startup", "--python",
                                os.path.join(HERE, "api_dump.py"), "--", path + ".part"],
                               env=env, cwd=cfg, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
        if not os.path.isfile(path + ".part"):
            raise RuntimeError(f"API dump failed in {exe} (exit {p.returncode}): {p.stdout[-300:]}{p.stderr[-300:]}")
        os.replace(path + ".part", path)
    with open(path, encoding="utf-8") as f:
        return path, json.load(f)


def get_diff(old_version, new_version):
    """Diff between two Blender builds; computed once per pair and cached."""
    from run import find_blender
    key = f"{_build_key(find_blender(old_version))}-{_build_key(find_blender(new_version))}"
    path = os.path.join(CACHE, f"diff-{key}.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("format") == DIFF_FORMAT:
            return d
    _, old = get_dump(old_version)
    _, new = get_dump(new_version)
    d = diff(old, new)
    d["format"] = DIFF_FORMAT
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    return d


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 epilog="Example: python src/apidiff.py 4.5 5.3 --md api-changes.md")
    ap.add_argument("old", help="old Blender: version (4.5), path to the executable, or a dump .json")
    ap.add_argument("new", help="new Blender, the same way")
    ap.add_argument("--out", help="write the diff as JSON")
    ap.add_argument("--md", help="write the diff as a markdown table")
    a = ap.parse_args()
    if a.old.endswith(".json") and a.new.endswith(".json"):
        with open(a.old, encoding="utf-8") as f:
            old = json.load(f)
        with open(a.new, encoding="utf-8") as f:
            new = json.load(f)
        d = diff(old, new)
    else:
        sys.path.insert(0, HERE)
        d = get_diff(a.old, a.new)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, ensure_ascii=False)
    if a.md:
        with open(a.md, "w", encoding="utf-8", newline="\n") as f:
            f.write(to_markdown(d))
    n_mem = sum(len(v) for v in d["members_removed"].values())
    print(f"{d['old']} -> {d['new']}: types removed {len(d['types_removed'])}, added {len(d['types_added'])}; "
          f"members removed {n_mem}; context removed {len(d['context_removed'])}; "
          f"operators removed {len(d['operators_removed'])}; operators with removed args {len(d['operator_props_removed'])}; "
          f"functions with removed args {len(d.get('params_removed', {}))}; "
          f"enums with removed values {len(d.get('enum_items_removed', {}))}")


if __name__ == "__main__":
    main()
