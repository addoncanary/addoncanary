"""Panels, menus and headers of an add-on: call their draw() (runs inside Blender).

What an add-on draws: its own Panel / Menu / Header classes, and functions it added to Blender's
own menus and headers with .append() / .prepend() (they live in cls.draw._draw_funcs). Blender
calls those in a try/except and only prints the error, so a broken one simply disappears from the
menu. Here each one is called directly, in an area of its editor, with a stand-in `layout` that
checks every call against the real UILayout API of this Blender (unknown function or keyword,
wrong enum value such as an icon -> the error real Blender raises; property that does not exist ->
what Blender only prints, the item is not drawn; an unknown operator is only noted, since some exist
only at times, e.g. node tools from an asset library). Operators the add-on puts on buttons
are collected on the way: that is where its buttons live (used to pick an operator's own editor).

    snap = snapshot()          # before installing the add-on
    items = find(module, snap) # after
    result = check(item, ...)  # {"status": "OK" | "ERROR" | "POLL_FALSE" | "POLL_ERROR", ...}
"""
import traceback
import types

import bpy

# Menus and headers have no bl_space_type: their editor from the class name prefix.
PREFIX_SPACE = [("SEQUENCER_", "SEQUENCE_EDITOR"), ("VIEW3D_", "VIEW_3D"), ("NODE_", "NODE_EDITOR"),
                ("IMAGE_", "IMAGE_EDITOR"), ("GRAPH_", "GRAPH_EDITOR"), ("DOPESHEET_", "DOPESHEET_EDITOR"),
                ("TIME_", "DOPESHEET_EDITOR"), ("NLA_", "NLA_EDITOR"), ("CLIP_", "CLIP_EDITOR"),
                ("TEXT_", "TEXT_EDITOR"), ("OUTLINER_", "OUTLINER"), ("PROPERTIES_", "PROPERTIES"),
                ("FILEBROWSER_", "FILE_BROWSER"), ("CONSOLE_", "CONSOLE"), ("INFO_", "INFO")]


def space_of(name, cls=None):
    sp = getattr(cls, "bl_space_type", None) if cls is not None else None
    if sp and sp not in ("EMPTY", "TOPBAR", "STATUSBAR"):
        return sp
    for pre, space in PREFIX_SPACE:
        if name.startswith(pre):
            return space
    return None


def _ui_bases():
    return tuple(getattr(bpy.types, n) for n in ("Panel", "Menu", "Header"))


def _all_ui_classes():
    seen, out = set(), []
    stack = list(_ui_bases())
    while stack:
        c = stack.pop()
        for s in c.__subclasses__():
            if s not in seen:
                seen.add(s)
                out.append(s)
                stack.append(s)
    for n in dir(bpy.types):   # built-in classes registered from C or bl_ui
        c = getattr(bpy.types, n, None)
        if isinstance(c, type) and issubclass(c, _ui_bases()) and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def _draw_funcs(cls):
    return list(getattr(getattr(cls, "draw", None), "_draw_funcs", None) or [])


def snapshot():
    """Functions already appended to Blender's menus/headers before the add-on is installed."""
    return {id(f) for c in _all_ui_classes() for f in _draw_funcs(c)}


def _kind(cls):
    for k in ("Panel", "Menu", "Header"):
        if issubclass(cls, getattr(bpy.types, k)):
            return k
    return "?"


def find(module, before):
    """[{id, kind, cls, func, space}] for everything the add-on draws."""
    items = []
    for c in _all_ui_classes():
        name = getattr(c, "bl_idname", None) or c.__name__
        if (c.__module__ or "").startswith(module) and c.__module__ != "bpy.types":
            items.append({"id": name, "kind": _kind(c), "cls": c, "func": None, "space": space_of(name, c)})
            continue
        for f in _draw_funcs(c):
            if id(f) in before or f is getattr(c, "draw", None):
                continue
            mod = getattr(f, "__module__", "") or ""
            if mod.startswith(module):
                items.append({"id": f"{name}:{getattr(f, '__name__', '?')}", "kind": f"{_kind(c)} item",
                              "cls": c, "func": f, "space": space_of(name, c)})
    items.sort(key=lambda i: i["id"])
    return items


# --- stand-in layout -------------------------------------------------------------------
class Problem(Exception):
    pass


_UL = None


def _ul_funcs():
    global _UL
    if _UL is None:
        _UL = {f.identifier: f for f in bpy.types.UILayout.bl_rna.functions}
    return _UL


def _op_exists(idname):
    try:
        cat, name = idname.split(".")
        getattr(getattr(bpy.ops, cat), name).get_rna_type()
        return True
    except Exception:
        return False


class FakeProps:
    """What layout.operator() returns: any property can be set."""
    def __init__(self, idname):
        object.__setattr__(self, "_idname", idname)

    def __setattr__(self, k, v):
        pass

    def __getattr__(self, k):
        return None


class FakeLayout:
    def __init__(self, log):
        object.__setattr__(self, "_log", log)   # shared: {"ops": [...], "problems": [...]}

    def __bool__(self):
        return True

    def __setattr__(self, k, v):
        if k not in bpy.types.UILayout.bl_rna.properties:
            raise AttributeError(f"'UILayout' object has no attribute '{k}'")

    def __getattr__(self, k):
        props = bpy.types.UILayout.bl_rna.properties
        if k in props:
            p = props[k]
            return getattr(p, "default", None) if p.type != 'POINTER' else None
        fn = _ul_funcs().get(k)
        if fn is None:
            raise AttributeError(f"'UILayout' object has no attribute '{k}'")
        return lambda *a, **kw: self._call(k, fn, a, kw)

    def _call(self, name, fn, args, kw):
        params = {p.identifier: p for p in fn.parameters}
        for key, val in kw.items():
            p = params.get(key)
            if p is None:
                raise TypeError(f'UILayout.{name}(): was called with invalid keyword argument "{key}"')
            if p.type == 'ENUM' and isinstance(val, str) and val and not p.is_enum_flag:
                items = {e.identifier for e in p.enum_items}
                if items and val not in items:
                    raise TypeError(f'UILayout.{name}(): error with keyword argument "{key}" - '
                                    f'enum "{val}" not found in ({", ".join(sorted(items)[:6])}, ...)')
        if name.startswith("operator") and name != "operator_context":
            idname = args[0] if args else kw.get("operator")
            if isinstance(idname, str):
                self._log["ops"].append(idname)
                if not _op_exists(idname):
                    # only a note: Blender doesn't raise here, and some operators exist only at times
                    # (node tools from an asset library in 5.1+), so it is not counted as an error
                    self._log["notes"].append(f"layout.{name}(): unknown operator '{idname}'")
        pairs = []
        if name.startswith("prop") or name == "template_ID":
            pairs.append((args[0] if args else kw.get("data"), args[1] if len(args) > 1 else kw.get("property")))
        elif name == "template_list":
            pairs.append((args[2] if len(args) > 2 else kw.get("dataptr"), args[3] if len(args) > 3 else kw.get("propname")))
            pairs.append((args[4] if len(args) > 4 else kw.get("active_dataptr"),
                          args[5] if len(args) > 5 else kw.get("active_propname")))
        for data, attr in pairs:
            if isinstance(attr, str) and attr and hasattr(data, "bl_rna") and not attr.startswith("["):
                if attr not in data.bl_rna.properties and not hasattr(data, attr):
                    self._log["problems"].append(
                        f"layout.{name}(): '{data.bl_rna.identifier}' object has no attribute '{attr}' "
                        "(property not found, not drawn)")
        outs = [p for p in fn.parameters if p.is_output]
        res = []
        for p in outs:
            fixed = getattr(p, "fixed_type", None)
            t = getattr(fixed, "identifier", "")
            res.append(FakeLayout(self._log) if t == "UILayout" else
                       FakeProps(args[0] if args else None) if t == "OperatorProperties" else None)
        if not res:
            return None
        return res[0] if len(res) == 1 else tuple(res)


class FakeSelf:
    """`self` of a Panel/Menu/Header draw(): the class's attributes, methods bound to it, and a layout."""
    def __init__(self, cls, layout):
        object.__setattr__(self, "_cls", cls)
        object.__setattr__(self, "layout", layout)
        object.__setattr__(self, "bl_space_type", getattr(cls, "bl_space_type", None))
        object.__setattr__(self, "is_popover", False)   # RNA properties of a drawn panel
        object.__setattr__(self, "use_pin", False)

    def __getattr__(self, k):
        v = getattr(self._cls, k)
        if isinstance(v, types.FunctionType):
            return types.MethodType(v, self)
        return v

    def __setattr__(self, k, v):
        object.__setattr__(self, k, v)


def check(item, context):
    """Call poll() (own classes) and draw() of one item in the current context."""
    log = {"ops": [], "problems": [], "notes": []}
    cls, func = item["cls"], item["func"]
    out = {"id": item["id"], "kind": item["kind"], "space": item["space"]}
    if func is None and getattr(cls, "bl_space_type", None) == 'FILE_BROWSER' \
            and getattr(cls, "bl_region_type", None) == 'TOOL_PROPS':
        # operator options in a file dialog: poll() reads space_data.active_operator, which exists
        # only while that dialog is open
        out.update(status="FILE_DIALOG", detail="options of a file dialog, drawn only while it is open")
        return out
    try:
        if func is None and "poll" in vars(cls):
            try:
                ok = cls.poll(context)
            except Exception:
                out.update(status="POLL_ERROR", detail=traceback.format_exc().strip()[-2500:])
                return out
            if not ok:
                out.update(status="POLL_FALSE")
                return out
        me = FakeSelf(cls, FakeLayout(log))
        if func is not None:
            func(me, context)
        else:
            if "draw_header" in vars(cls):
                cls.draw_header(me, context)
            if "draw" in vars(cls):
                cls.draw(me, context)
        if log["problems"]:
            out.update(status="ERROR", detail="Problem: " + log["problems"][0], problems=log["problems"][:10])
        else:
            out.update(status="OK")
    except Exception:
        out.update(status="ERROR", detail=traceback.format_exc().strip()[-2500:])
    out["ops"] = sorted(set(log["ops"]))
    if log["notes"]:
        out["notes"] = sorted(set(log["notes"]))[:10]
    return out
