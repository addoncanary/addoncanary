"""Dump Blender's Python API (types, properties, functions, context members, operators) to JSON.

Runs inside Blender (src/apidiff.py does this and caches the result):
    blender --background --factory-startup --python src/api_dump.py -- out.json
"""
import json
import sys

import bpy

out_path = sys.argv[sys.argv.index("--") + 1]


def struct_info(rna):
    props = {}
    for p in rna.properties:
        if p.identifier == "rna_type":
            continue
        info = {"type": p.type}
        fixed = getattr(p, "fixed_type", None)
        if fixed is not None:
            info["fixed_type"] = fixed.identifier
        if p.type == "ENUM":
            info["items"] = sorted(i.identifier for i in p.enum_items)
        props[p.identifier] = info
    funcs = {}
    for f in rna.functions:
        funcs[f.identifier] = [p.identifier for p in f.parameters]
    return {
        "base": rna.base.identifier if rna.base else None,
        "properties": props,
        "functions": funcs,
    }


types = {}
for name in dir(bpy.types):
    cls = getattr(bpy.types, name, None)
    rna = getattr(cls, "bl_rna", None)
    if rna is None or rna.identifier != name:
        continue
    try:
        types[name] = struct_info(rna)
    except Exception as e:  # keep going, record the problem
        types[name] = {"error": repr(e)}

context = {}
try:
    import _bpy
    members = _bpy.context_members()
    context = {k: sorted(v) for k, v in members.items()}
except Exception as e:
    context = {"error": repr(e)}

operators = {}
for mod_name in dir(bpy.ops):
    if mod_name.startswith("_"):
        continue
    mod = getattr(bpy.ops, mod_name)
    for op_name in dir(mod):
        if op_name.startswith("_"):
            continue
        op = getattr(mod, op_name)
        try:
            rna = op.get_rna_type()
            operators[f"{mod_name}.{op_name}"] = sorted(
                p.identifier for p in rna.properties if p.identifier != "rna_type")
        except Exception as e:
            operators[f"{mod_name}.{op_name}"] = {"error": repr(e)}

data = {
    "blender": bpy.app.version_string,
    "types": types,
    "context": context,
    "operators": operators,
}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=1, sort_keys=True)
print(f"api_dump: {len(types)} types, {len(operators)} operators -> {out_path}")
