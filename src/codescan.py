"""Find names removed between two Blender versions in an add-on's source code, without running it.

    python src/codescan.py addons/x.zip                 # 4.5 -> 5.3 (the API diff of src/apidiff.py)
    python src/codescan.py addons/x.zip --versions 4.5 5.3 --json scan.json

A run only sees the operators it could start. Operators that are not run (dangerous, poll() never
passes, a dialog, the network), menus and handlers can use the same removed names. This reads the
add-on's .py files (never imports them) and looks for every name the API diff lists as gone:
`context.selected_sequences`, `SequenceEditor.sequences`, `bpy.ops.mesh.loop_multi_select`,
`bpy.types.X`, removed function and operator arguments, removed enum values.

Each place is "sure" or "possible":
  sure      the name can only be Blender's: `context.X`, `bpy.ops.x.y`, `bpy.types.X`, a removed
            argument of a Blender function, or `a.b.X` where `b` is a Blender property that points to the
            type that lost X (`scene.sequence_editor.sequences`), or a long name no type has any more;
  possible  a short common name (`.sequences`) on something we can't tell: may be the add-on's own field.
Uses behind `hasattr()`/`getattr()`, a version check or `try/except` are counted, not listed: the
add-on already handles them.
"""
import argparse
import ast
import json
import os
import re
import sys
import zipfile

CONTEXT_NAMES = {"context", "C", "ctx", "_context", "bpy_context"}


# --- add-on sources -------------------------------------------------------------------
def sources(path):
    """[(path inside the add-on, text)] of its .py files (zip or single .py); never imported."""
    if path.lower().endswith(".py"):
        with open(path, encoding="utf-8", errors="replace") as f:
            return [(os.path.basename(path), f.read())]
    out = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".py") and not n.startswith("__MACOSX/")]
        tops = {n.split("/")[0] for n in names}
        strip = len(tops) == 1 and all("/" in n for n in names)   # one top folder: drop it
        for n in sorted(names):
            out.append((n.split("/", 1)[1] if strip else n, z.read(n).decode("utf-8", "replace")))
    return out


# --- the index of removed names ---------------------------------------------------------
class Index:
    def __init__(self, d):
        self.d = d
        self.context = set(d["context_removed"])
        self.members = {}                       # name -> [types that lost it]
        for t, ms in d["members_removed"].items():
            for m in ms:
                self.members.setdefault(m, []).append(t)
        self.gone = set(d.get("members_gone", []))
        self.holders, self.unsure, self.by_type = {}, {}, {}   # see apidiff.diff(): res["holders"]
        for p, h in d.get("holders", {}).items():
            self.holders[p] = set(h["types"])
            self.unsure[p] = set(h["unsure"])
            for t in h["types"]:
                self.by_type.setdefault(t, set()).add(p)
        # removed names and what replaced them: getattr(x, "<one of these>", None) is a compatibility probe
        self.replacements = set()   # what replaced them (`strips`): hasattr(x, "strips") is True in the new version
        for group in (d["context_removed"], *d["members_removed"].values()):
            for cands in group.values():
                self.replacements |= {c["name"] for c in cands}
        self.compat = set(self.context) | set(self.members) | self.replacements
        m = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", d["new"])
        self.new_version = tuple(int(x or 0) for x in m.groups()) if m else (99, 0, 0)
        self.types = set(d["types_removed"])
        self.ops = set(d["operators_removed"])
        self.op_props = d.get("operator_props_removed", {})
        self.params = {}                        # function name -> [(Type, {arg})]
        for k, args in d.get("params_removed", {}).items():
            t, fn = k.split(".", 1)
            self.params.setdefault(fn, []).append((t, set(args)))
        self.fn_enums = {}                      # (function, arg) -> {value: key}
        self.op_enums = {}                      # (op, prop) -> {values}
        self.prop_enums = {}                    # prop -> {value: [keys]}
        for k, vals in d.get("enum_items_removed", {}).items():
            m = re.match(r"bpy\.ops\.(\w+\.\w+)\((\w+)\)$", k)
            if m:
                self.op_enums[(m.group(1), m.group(2))] = set(vals)
                continue
            m = re.match(r"(\w+)\.(\w+)\((\w+)\)$", k)
            if m:
                for v in vals:
                    self.fn_enums.setdefault((m.group(2), m.group(3)), {})[v] = k
                continue
            t, p = k.split(".", 1)
            for v in vals:
                self.prop_enums.setdefault(p, {}).setdefault(v, []).append(k)

    def types_of(self, holder_names, attr=None):
        """Types a value reached by these property names can be; none if another type it may be keeps attr."""
        out = set()
        for h in holder_names:
            if attr is None or attr not in self.unsure.get(h, ()):
                out |= self.holders.get(h, set())
        return out


# --- small AST helpers -------------------------------------------------------------------
def dotted(node):
    """'bpy.ops.mesh.x' for an Attribute/Name chain, else None."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def last_name(node):
    """The name a value was reached by: a.b.c -> c, x -> x, a.items[0] -> items, a.items.get(...) -> items."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Subscript):
        return last_name(node.value)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("get", "new", "active"):
        return last_name(node.func.value)
    return None


def is_context(node):
    if isinstance(node, ast.Name):
        return node.id in CONTEXT_NAMES
    return isinstance(node, ast.Attribute) and node.attr == "context"


def exits(body):
    return bool(body) and isinstance(body[-1], (ast.Return, ast.Raise, ast.Continue, ast.Break))


UNKNOWN = object()   # a value we can't work out without running the code
PRESENT = object()   # getattr(x, "<a name the new version has>", None)
EXPLICIT_EXC = {"AttributeError", "TypeError", "KeyError", "NameError"}


class Guards:
    """Does a use of a removed name run in the new version, or has the add-on handled it?

    A condition about the version (`bpy.app.version >= (5, 0)`, `hasattr(x, "strips")`, a flag or a
    function made from them, `getattr(x, "strips", None) is None`) is worked out as the new version
    would: code in the branch the new version takes is a finding, code in the other branch is the
    add-on's fallback for older versions. A wrong check (`if version >= (4, 4): ... .sequences`) is a
    finding too. A version condition we can't work out counts as handled. try/except counts when it
    names AttributeError/TypeError (a broad `except Exception` only hides the error: still a finding),
    and the except branch of a try that uses the new name is the fallback."""

    def __init__(self, tree, parents, idx, new_version):
        self.parents, self.ver = parents, new_version
        self.at = (None, 10 ** 9)   # where the condition being worked out is: (function, line)
        self.present = idx.replacements
        self.removed = (idx.context | set(idx.members)) - self.present
        self.env, self.funcs = {}, {}   # (function or None, name) -> [(line, value)]
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    key = t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else None
                    if key:
                        self.env.setdefault((self.scope_of(n), key), []).append((n.lineno, n.value))
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                rets = [r.value for r in ast.walk(n) if isinstance(r, ast.Return) and r.value is not None]
                if len(rets) == 1:
                    self.funcs[n.name] = rets[0]

    def scope_of(self, node):
        f = self.parents.get(node)
        while f is not None and not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            f = self.parents.get(f)
        return f

    def assigned(self, name):
        """What `name` holds at the condition: the last assignment before it in the same function,
        else every module-level assignment."""
        scope, line = self.at
        local = [v for ln, v in self.env.get((scope, name), []) if ln < line] if scope is not None else []
        return local[-1:] or [v for _, v in self.env.get((None, name), [])]

    # is it a condition about the version at all?
    def is_guard(self, node, depth=0):
        if depth > 3:
            return False
        for n in ast.walk(node):
            if isinstance(n, ast.Call):
                f = dotted(n.func) or ""
                # hasattr(x, "strips") is about the version; hasattr(strip, "input_1") is the add-on's logic
                probe = n.args[1].value if len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) else None
                if (f == "hasattr" or (f == "getattr" and len(n.args) == 3)) and (
                        probe in self.present or probe in self.removed):
                    return True
                if f in self.funcs and self.is_guard(self.funcs[f], depth + 1):
                    return True
            name = n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else ""
            if "version" in name.lower():
                return True
            vals = self.assigned(name) if name else []
            if vals and all(self.is_guard(v, depth + 1) for v in vals):
                return True
            if isinstance(n, ast.Compare) and any(isinstance(c, ast.Call) and dotted(c.func) == "dir"
                                                  for c in [n.left, *n.comparators]):
                return True
        return False

    # its value in the new version
    def value(self, n, depth=0):
        if depth > 6:
            return UNKNOWN
        v = lambda x: self.value(x, depth + 1)  # noqa: E731
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Tuple):
            items = [v(e) for e in n.elts]
            return UNKNOWN if any(i is UNKNOWN for i in items) else tuple(items)
        if isinstance(n, (ast.Name, ast.Attribute)):
            if dotted(n) == "bpy.app.version":
                return self.ver
            key = n.id if isinstance(n, ast.Name) else n.attr
            vals = [v(e) for e in self.assigned(key)]
            if vals and all(x is not UNKNOWN and x == vals[0] for x in vals):
                return vals[0]
            return UNKNOWN
        if isinstance(n, ast.Subscript):
            base = v(n.value)
            if isinstance(base, tuple):
                sl = n.slice
                try:
                    if isinstance(sl, ast.Slice):
                        lo, hi = (v(x) if x else None for x in (sl.lower, sl.upper))
                        return base[lo:hi] if UNKNOWN not in (lo, hi) else UNKNOWN
                    i = v(sl)
                    return base[i] if isinstance(i, int) else UNKNOWN
                except (IndexError, TypeError):
                    return UNKNOWN
            return UNKNOWN
        if isinstance(n, ast.Compare):
            left = v(n.left)
            for op, c in zip(n.ops, n.comparators):
                right = v(c)
                if UNKNOWN in (left, right):
                    return UNKNOWN
                try:
                    ok = {ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b,
                          ast.GtE: lambda a, b: a >= b, ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
                          ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b}[type(op)](left, right)
                except (KeyError, TypeError):
                    return UNKNOWN
                if not ok:
                    return False
                left = right
            return True
        if isinstance(n, ast.BoolOp):
            is_and = isinstance(n.op, ast.And)
            unknown = False
            for x in n.values:
                t = self.truth(x, depth + 1)
                if t is None:
                    unknown = True
                elif t != is_and:
                    return t
            return UNKNOWN if unknown else is_and
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            t = self.truth(n.operand, depth + 1)
            return UNKNOWN if t is None else not t
        if isinstance(n, ast.Call):
            f = dotted(n.func) or ""
            name = n.args[1].value if len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) else None
            if f in ("hasattr", "getattr") and isinstance(name, str):
                if name in self.removed:
                    return False if f == "hasattr" else (v(n.args[2]) if len(n.args) == 3 else UNKNOWN)
                if name in self.present:
                    return True if f == "hasattr" else PRESENT
                return UNKNOWN
            if f in self.funcs:
                return v(self.funcs[f])
        return UNKNOWN

    def truth(self, n, depth=0):
        x = self.value(n, depth)
        return None if x is UNKNOWN else True if x is PRESENT else bool(x)

    def mentions_present(self, stmts):
        return any((isinstance(n, ast.Attribute) and n.attr in self.present)
                   or (isinstance(n, ast.Constant) and n.value in self.present)
                   for st in stmts for n in ast.walk(st))

    @staticmethod
    def probes(node):
        """hasattr()/getattr(x, "name", default) of any name: maybe the add-on checks a newer API it knows."""
        return any(isinstance(n, ast.Call) and (dotted(n.func) == "hasattr" or (dotted(n.func) == "getattr"
                                                                                  and len(n.args) == 3))
                   for n in ast.walk(node))

    def handled(self, node):
        """True: the add-on handles this use. Also sets self.loose: a hasattr() of a name the API diff
        doesn't know encloses it (`if hasattr(ad, "action_slot"): ...; return`): maybe handled."""
        self.loose = False
        child, p = node, self.parents.get(node)
        while p is not None:
            self.at = (self.scope_of(p), getattr(p, "lineno", 10 ** 9))
            if isinstance(p, (ast.If, ast.While, ast.IfExp)) and child is not p.test and self.probes(p.test):
                self.loose = True
            if isinstance(p, (ast.If, ast.While, ast.IfExp)) and child is not p.test and self.is_guard(p.test):
                t = self.truth(p.test)
                in_body = (child in p.body) if isinstance(p.body, list) else (child is p.body)
                if t is None or in_body != t:   # can't tell, or the branch the new version does not take
                    return True
            elif isinstance(p, ast.BoolOp) and child in p.values:
                for prev in p.values[:p.values.index(child)]:
                    if self.is_guard(prev):
                        t = self.truth(prev)
                        if t is None or t == isinstance(p.op, ast.Or):
                            return True
            elif isinstance(p, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)) \
                    and child not in p.generators:
                for g in p.generators:
                    for c in g.ifs:
                        if self.is_guard(c) and self.truth(c) is not True:
                            return True
            elif isinstance(p, ast.Try) and child in p.body and any(
                    h.type is not None and any((dotted(x) or "").split(".")[-1] in EXPLICIT_EXC
                                               for x in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]))
                    for h in p.handlers):
                return True
            elif isinstance(p, ast.ExceptHandler):
                tr = self.parents.get(p)
                if isinstance(tr, ast.Try) and self.mentions_present(tr.body):
                    return True
            for field in ("body", "orelse", "finalbody"):   # an earlier `if <version check>: return`
                block = getattr(p, field, None)
                if isinstance(block, list) and child in block:
                    for st in block[:block.index(child)]:
                        if isinstance(st, ast.If) and self.probes(st.test) and (exits(st.body) or exits(st.orelse)):
                            self.loose = True
                        if isinstance(st, ast.If) and self.is_guard(st.test):
                            t = self.truth(st.test)
                            if (exits(st.body) and t is not False) or (exits(st.orelse) and t is not True):
                                return True
            child, p = p, self.parents.get(p)
        return False


def own_names(tree):
    """Names the add-on defines itself: properties of its classes, self.x = ..., setattr(x, 'name')."""
    own = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef):
            for st in n.body:
                if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                    own.add(st.target.id)
                elif isinstance(st, ast.Assign):
                    own |= {t.id for t in st.targets if isinstance(t, ast.Name)}
                elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    own.add(st.name)
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in targets:
                if isinstance(t, ast.Attribute):
                    v = n.value
                    if (isinstance(t.value, ast.Name) and t.value.id in ("self", "cls")) or (
                            isinstance(v, ast.Call) and (dotted(v.func) or "").endswith("Property")):
                        own.add(t.attr)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "setattr" \
                and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str):
            own.add(n.args[1].value)
    return own


def bindings(fn, idx):
    """Inside one function: variable -> property names it was reached by (`x = a.b.holder`, `for x in a.holders`)."""
    pairs = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            pairs.append((n.targets[0].id, n.value))
        elif isinstance(n, (ast.For, ast.comprehension)) and isinstance(n.target, ast.Name):
            pairs.append((n.target.id, n.iter))
    out = {}
    for _ in range(3):   # x = a.holders; for y in x: ... -> y too
        for var, val in pairs:
            vals = [val]
            if isinstance(val, ast.IfExp):        # a.action if a else None
                vals = [val.body, val.orelse]
            elif isinstance(val, ast.BoolOp):     # a and a.action
                vals = val.values
            for v in vals:
                while isinstance(v, ast.Subscript):
                    v = v.value
                if isinstance(v, ast.Attribute) and v.attr in idx.holders:
                    out.setdefault(var, set()).add(v.attr)
                elif isinstance(v, ast.Name) and v.id in out and v.id != var:
                    out.setdefault(var, set()).update(out[v.id])
    return out


# --- the scan ---------------------------------------------------------------------------
def distinctive(name):
    return "_" in name.strip("_") and len(name) >= 8


def scan_tree(tree, idx, rel, text=""):
    words = set(re.findall(r"\w+", text))
    parents = {}
    for p in ast.walk(tree):
        for c in ast.iter_child_nodes(p):
            parents[c] = p
    own = own_names(tree)
    guards = Guards(tree, parents, idx, idx.new_version)
    scope = {}   # function node -> bindings
    hits = []

    def receiver_types(node, attr=None):
        while True:   # a.items[0], a.items.get("x") -> a.items
            if isinstance(node, ast.Subscript):
                node = node.value
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in ("get", "new", "active"):
                node = node.func.value
            else:
                break
        if isinstance(node, ast.Attribute):   # a.b.holder: a Blender property that always means one type
            return idx.types_of([node.attr], attr)
        if isinstance(node, ast.Name):   # a variable: only what it was bound to in the enclosing function
            f = parents.get(node)
            while f is not None and not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                f = parents.get(f)
            if f is not None:
                if f not in scope:
                    scope[f] = bindings(f, idx)
                return idx.types_of(scope[f].get(node.id, ()), attr)
        return set()

    def add(node, kind, name, sure, error, **kw):
        handled = guards.handled(node)
        hits.append(dict(kind=kind, name=name, sure=sure and not guards.loose, where=f"{rel}:{node.lineno}",
                         error=error, guarded=handled, **kw))

    def member(node, recv, attr):
        if is_context(recv) and attr in idx.context:
            add(node, "context", f"context.{attr}", True, f"'Context' object has no attribute '{attr}'")
            return
        types = idx.members.get(attr)
        if not types:
            return
        typed = receiver_types(recv, attr) & set(types)
        if typed:
            t = sorted(typed)[0]
            add(node, "member", f"{t}.{attr}", True, f"'{t}' object has no attribute '{attr}'")
        elif attr in idx.gone and attr not in own and not (isinstance(recv, ast.Name) and recv.id in ("self", "cls")):
            # No type has it any more. A long name is Blender's; a short one (`.sequences`, `.edge`) only
            # counts if this file deals with a type that lost it (names it, or a property pointing to it).
            near = [t for t in types if t in words or words & set(idx.by_type.get(t, ()))]
            if distinctive(attr) or near:
                t = (near or types)[0]
                add(node, "member", f"{'/'.join((near or types)[:2])}.{attr}", distinctive(attr),
                    f"'{t}' object has no attribute '{attr}'")

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.ctx, (ast.Load, ast.Store)):
            full = dotted(node)
            if full and full.startswith("bpy.ops.") and full.count(".") == 3 and full[8:] in idx.ops:
                add(node, "operator", f"bpy.ops.{full[8:]}", True,
                    f'Calling operator "bpy.ops.{full[8:]}" error, could not be found')
                continue
            base = dotted(node.value)
            if base in ("bpy.types", "types") and node.attr in idx.types:
                add(node, "type", f"bpy.types.{node.attr}", True, f"module has no attribute '{node.attr}'")
                continue
            if base and base.startswith("bpy.ops"):
                continue
            member(node, node.value, node.attr)
        elif isinstance(node, ast.Call):
            fname = dotted(node.func) or ""
            # getattr(x, "name") without a default fails like x.name
            if fname == "getattr" and len(node.args) == 2 and isinstance(node.args[1], ast.Constant) \
                    and isinstance(node.args[1].value, str):
                member(node, node.args[0], node.args[1].value)
                continue
            kws = {k.arg: k.value for k in node.keywords if k.arg}
            if fname.startswith("bpy.ops.") and fname.count(".") == 3:
                op = fname[8:]
                for k, v in kws.items():
                    if k in idx.op_props.get(op, []):
                        add(node, "argument", f"bpy.ops.{op}({k}=)", True,
                            f'bpy.ops.{op} Converting py args to operator properties:: keyword "{k}" unrecognized')
                    elif isinstance(v, ast.Constant) and v.value in idx.op_enums.get((op, k), ()):
                        add(node, "enum", f"bpy.ops.{op}({k}='{v.value}')", True,
                            f'bpy.ops.{op} Converting py args to operator properties: enum "{v.value}" not found')
                continue
            if not isinstance(node.func, ast.Attribute):
                continue
            fn = node.func.attr
            for k in kws:   # one item per argument, also when several types lost it (StripsTopLevel/StripsMeta)
                ts = [t for t, args in idx.params.get(fn, [])
                      if k in args and (distinctive(fn) or t in receiver_types(node.func.value))]
                if ts:
                    add(node, "argument", f"{'/'.join(ts)}.{fn}({k}=)", True,
                        f"{ts[0]}.{fn}(): was called with invalid keyword argument(s) ({k}), expected")
            for k, v in kws.items():
                if isinstance(v, ast.Constant) and isinstance(v.value, str) and v.value in idx.fn_enums.get((fn, k), {}):
                    key = idx.fn_enums[(fn, k)][v.value]
                    t = key.split(".")[0]
                    add(node, "enum", f"{key}='{v.value}'", True,
                        f'{t}.{fn}(): error with keyword argument "{k}" -  enum "{v.value}" not found')
        elif isinstance(node, ast.Assign):
            v = node.value
            if not (isinstance(v, ast.Constant) and isinstance(v.value, str)):
                continue
            for t in node.targets:
                if isinstance(t, ast.Attribute) and v.value in idx.prop_enums.get(t.attr, {}):
                    keys = idx.prop_enums[t.attr][v.value]
                    typed = receiver_types(t.value) & {k.split(".")[0] for k in keys}
                    sure = bool(typed) or distinctive(v.value) or (distinctive(t.attr) and t.attr not in own)
                    add(node, "enum", f"{keys[0]} = '{v.value}'", sure,
                        f'bpy_struct: item.attr = val: enum "{v.value}" not found')
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in idx.ops:
            add(node, "operator", f"bpy.ops.{node.value}", True,
                f'Calling operator "bpy.ops.{node.value}" error, could not be found')
    return hits


_REGEX_FALLBACK = [   # for files Python can't parse: only the unmistakable forms
    (r"\bcontext\.(\w+)", "context"), (r"\bbpy\.ops\.(\w+\.\w+)", "operator"), (r"\bbpy\.types\.(\w+)", "type")]


def scan_text(text, idx, rel):
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for rx, kind in _REGEX_FALLBACK:
            for m in re.finditer(rx, line):
                x = m.group(1)
                if kind == "context" and x in idx.context:
                    hits.append(dict(kind=kind, name=f"context.{x}", sure=True, where=f"{rel}:{n}",
                                     error=f"'Context' object has no attribute '{x}'", guarded=False))
                elif kind == "operator" and x in idx.ops:
                    hits.append(dict(kind=kind, name=f"bpy.ops.{x}", sure=True, where=f"{rel}:{n}",
                                     error=f'Calling operator "bpy.ops.{x}" error, could not be found', guarded=False))
                elif kind == "type" and x in idx.types:
                    hits.append(dict(kind=kind, name=f"bpy.types.{x}", sure=True, where=f"{rel}:{n}",
                                     error=f"module has no attribute '{x}'", guarded=False))
    return hits


def scan(addon, d):
    """Scan an add-on (.zip or .py) with an API diff (apidiff.diff/get_diff). Returns
    {"items": [{"name", "kind", "sure", "where": [...], "hint"}], "guarded": n, "files": n, "not_parsed": [...]}"""
    import apidiff
    idx = Index(d)
    hits, files, not_parsed = [], 0, []
    for rel, text in sources(addon):
        if "bpy" not in text:   # a bundled library, not Blender code
            continue
        files += 1
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            not_parsed.append(rel)
            hits += scan_text(text, idx, rel)
            continue
        hits += scan_tree(tree, idx, rel, text)
    items = {}
    guarded_n = 0
    for h in hits:
        if h["guarded"]:
            guarded_n += 1
            continue
        it = items.setdefault((h["name"], h["sure"]), {"name": h["name"], "kind": h["kind"], "sure": h["sure"],
                                                      "where": [], "error": h["error"]})
        if h["where"] not in it["where"]:
            it["where"].append(h["where"])
    out = []
    for it in items.values():
        it["where"].sort(key=lambda w: (w.rsplit(":", 1)[0], int(w.rsplit(":", 1)[1])))
        it["hint"] = apidiff.hint(d, it.pop("error"))
        out.append(it)
    out.sort(key=lambda i: (not i["sure"], -len(i["where"]), i["name"]))
    return {"items": out, "guarded": guarded_n, "files": files, "not_parsed": not_parsed,
            "versions": [d["old"], d["new"]]}


def summary_line(res):
    sure = [i for i in res["items"] if i["sure"]]
    maybe = [i for i in res["items"] if not i["sure"]]
    return (f"{len(sure)} sure ({sum(len(i['where']) for i in sure)} places), "
            f"{len(maybe)} possible ({sum(len(i['where']) for i in maybe)} places)"
            + (f"; {res['guarded']} more behind a version check" if res["guarded"] else ""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("addon", help="add-on .zip or single-file .py")
    ap.add_argument("--versions", nargs=2, default=["4.5", "5.3"], metavar=("OLD", "NEW"))
    ap.add_argument("--diff", help="an API diff .json (python src/apidiff.py OLD NEW --out FILE) instead of --versions")
    ap.add_argument("--json", help="write the result as JSON")
    a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import apidiff
    if a.diff:
        with open(a.diff, encoding="utf-8") as f:
            d = json.load(f)
    else:
        try:
            d = apidiff.get_diff(*a.versions)
        except Exception as e:
            sys.exit(f"error: {e}")
    res = scan(os.path.abspath(a.addon), d)
    print(f"{os.path.basename(a.addon)}: {res['files']} files with bpy · {summary_line(res)}")
    for i in res["items"]:
        w = ", ".join(i["where"][:4]) + (f" and {len(i['where']) - 4} more" if len(i["where"]) > 4 else "")
        print(f"  {'sure    ' if i['sure'] else 'possible'} {i['name']:<45} {w}")
        if i["hint"]:
            print(f"           💡 {i['hint'][:160]}")
    if res["not_parsed"]:
        print("  not parsed (checked by text only): " + ", ".join(res["not_parsed"]))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
