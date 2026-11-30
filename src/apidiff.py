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
DIFF_FORMAT = 1   # bump when diff() output changes, so old cached diffs are rebuilt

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
    (r"'CompositorNode\w+' object has no attribute",
     "In 5.0 many compositor node options became input sockets: "
     "look for it in `node.inputs[...]` (`default_value`)."),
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


def diff(old, new):
    res = {"old": old["blender"], "new": new["blender"],
           "types_removed": {}, "types_added": [], "members_removed": {},
           "members_added": {}, "context_removed": {}, "operators_removed": {},
           "operator_props_removed": {}}
    ot, nt = old["types"], new["types"]

    res["types_added"] = sorted(set(nt) - set(ot))
    for name in sorted(set(ot) - set(nt)):
        res["types_removed"][name] = _type_candidates(name, ot, nt, res["types_added"])

    for name in sorted(set(ot) & set(nt)):
        om, nm = _members(ot[name]), _members(nt[name])
        gone = sorted(set(om) - set(nm))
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
    return "\n".join(lines)


# --- dumps from real Blender builds, cached ------------------------------------------
def _build_key(exe):
    st = os.stat(exe)
    return hashlib.sha1(f"{os.path.abspath(exe)}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]


def get_dump(version, timeout=300):
    """API dump of one Blender ('4.5' or a path to the executable), made once per build and cached."""
    from run import find_blender   # here, so the module also works without run.py (two .json files)
    exe = find_blender(version)
    path = os.path.join(CACHE, f"api-{_build_key(exe)}.json")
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
          f"operators removed {len(d['operators_removed'])}; operators with removed args {len(d['operator_props_removed'])}")


if __name__ == "__main__":
    main()
