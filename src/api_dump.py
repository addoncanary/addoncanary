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
        enums = {p.identifier: sorted(i.identifier for i in p.enum_items)
                 for p in f.parameters if p.type == "ENUM" and len(p.enum_items)}
        funcs[f.identifier] = {"params": [p.identifier for p in f.parameters], "enums": enums}
    return {
        "base": rna.base.identifier if rna.base else None,
        "properties": props,
        "functions": funcs,
    }


types = {}
COMMON = set(dir(bpy.types.bpy_struct))
for name in dir(bpy.types):
    cls = getattr(bpy.types, name, None)
    rna = getattr(cls, "bl_rna", None)
    if rna is None or rna.identifier != name:
        continue
    try:
        types[name] = struct_info(rna)
        # Members Blender defines in Python, not in RNA (5.x UserAssetLibrary.path is one): without them
        # a name that moved from RNA to Python would look removed.
        known = set(types[name]["properties"]) | set(types[name]["functions"])
        types[name]["python"] = sorted(a for a in dir(cls) if not a.startswith("_") and a not in COMMON
                                       and a not in known and not a.startswith("bl_"))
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
operator_enums = {}   # "cat.name" -> {property: [enum items]} (static enums only)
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
            enums = {p.identifier: sorted(i.identifier for i in p.enum_items)
                     for p in rna.properties if p.type == "ENUM" and len(p.enum_items)}
            if enums:
                operator_enums[f"{mod_name}.{op_name}"] = enums
        except Exception as e:
            operators[f"{mod_name}.{op_name}"] = {"error": repr(e)}

data = {
    "blender": bpy.app.version_string,
    "types": types,
    "context": context,
    "operators": operators,
    "operator_enums": operator_enums,
    "format": 3,
}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=1, sort_keys=True)
print(f"api_dump: {len(types)} types, {len(operators)} operators -> {out_path}")
