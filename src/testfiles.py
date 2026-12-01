"""Test files for operators that read a file (runs inside Blender).

An operator with a file field (filepath / directory / files / filename) gets files we make ourselves,
in the run folder (canary_files/), never downloaded: small images, sound, text, a .blend, 3D files.
What it wants comes from its filter_glob default ("*.jpg;*.png"), else its filename_ext (".blend").

    plan(op_rna, cls) -> {"exts": [...], "props": [...], "count": n} or None   (no files created)
    make(plan, folder) -> (operator properties, short note for the report)
"""
import os
import re

import bpy

FILE_PROPS = ("filepath", "directory", "files", "filename")
IMAGE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".tif": "TIFF", ".tiff": "TIFF",
                 ".bmp": "BMP", ".exr": "OPEN_EXR", ".tga": "TARGA", ".hdr": "HDR", ".webp": "WEBP"}
TEXT = {".txt": "AddonCanary test file\nsecond line\n",
        ".csv": "name,value\ncanary,1\nsecond,2\n",
        ".json": '{"name": "canary", "values": [1, 2, 3]}\n',
        ".srt": "1\n00:00:00,000 --> 00:00:01,000\nAddonCanary\n\n2\n00:00:01,000 --> 00:00:02,000\nsecond line\n",
        ".svg": '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
                '<rect x="2" y="2" width="12" height="12" fill="#3080d0"/></svg>\n',
        ".obj": "o Canary\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n",
        ".stl": "solid canary\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\n"
                "endloop\nendfacet\nendsolid canary\n",
        ".ply": "ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\n"
                "element face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n"}
SOUND = {".wav", ".flac", ".ogg", ".mp3"}
VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
OTHER = {".blend", ".zip", ".glb", ".gltf", ".fbx"}
MAKEABLE = set(IMAGE_FORMATS) | set(TEXT) | SOUND | VIDEO | OTHER
# a folder-only operator (no filter) gets these
FOLDER_SET = [".png", ".wav"]


def wanted_exts(rna, cls):
    """Extensions the operator asks for, in its order: filter_glob default, else filename_ext."""
    glob_text = ""
    if "filter_glob" in rna.properties:
        glob_text = rna.properties["filter_glob"].default or ""
    if not glob_text:
        glob_text = getattr(cls, "filename_ext", "") or ""
        if "filename_ext" in rna.properties:
            glob_text = rna.properties["filename_ext"].default or glob_text
    exts = []
    for part in re.split(r"[;,\s]+", glob_text):
        m = re.fullmatch(r"\*?(\.[A-Za-z0-9]+)\*?", part.strip())
        if m and m.group(1).lower() not in exts:
            exts.append(m.group(1).lower())
    return exts


def plan(rna, cls):
    """What to give this operator, or None if it has no file field or wants a type we can't make."""
    props = [p for p in FILE_PROPS if p in rna.properties]
    if not props:
        return None
    exts = wanted_exts(rna, cls)
    if exts:
        ok = [e for e in exts if e in MAKEABLE]
        if not ok:
            return {"exts": exts, "props": props, "count": 0, "why": "no test file of this type"}
        # images first (cheapest, most common), else the operator's own order
        ok.sort(key=lambda e: (e not in IMAGE_FORMATS, e != ".png"))
        count = 3 if "files" in props else 1
        return {"exts": [ok[0]], "props": props, "count": count}
    if props == ["directory"] or ("directory" in props and rna.properties["directory"].subtype == 'DIR_PATH'
                                   and "filepath" not in props):
        return {"exts": FOLDER_SET, "props": props, "count": len(FOLDER_SET), "folder_only": True}
    return {"exts": [], "props": props, "count": 0, "why": "file type unknown (no filter_glob / filename_ext)"}


# --- makers --------------------------------------------------------------------
def _image(path, ext, i):
    img = bpy.data.images.new(f"CanaryTest{i}", 16, 16, float_buffer=ext in (".exr", ".hdr"))
    c = [(0.2, 0.5, 0.8), (0.8, 0.3, 0.2), (0.3, 0.7, 0.3)][i % 3]
    img.pixels[:] = [*c, 1.0] * (16 * 16)
    img.filepath_raw = path
    img.file_format = IMAGE_FORMATS[ext]
    img.save()
    bpy.data.images.remove(img)


def _sound(path, ext):
    if ext == ".wav":
        import wave
        with wave.open(path, "wb") as w:   # 1 second, quiet tone, mono 16 bit
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(b"\x00\x01\x00\xff" * 11025)
        return
    import aud
    cont = {".flac": ("CONTAINER_FLAC", "CODEC_FLAC"), ".ogg": ("CONTAINER_OGG", "CODEC_VORBIS"),
            ".mp3": ("CONTAINER_MP3", "CODEC_MP3")}[ext]
    snd = aud.Sound.sine(440, 44100).limit(0, 1.0)
    snd.write(path, 44100, aud.CHANNELS_MONO, aud.FORMAT_S16, getattr(aud, cont[0]), getattr(aud, cont[1]))


def _video(path, ext):
    """A 3-frame 32x32 video rendered from an empty scene's sequencer with a color strip."""
    sc = bpy.data.scenes.new("CanaryVideo")
    try:
        ed = sc.sequence_editor_create()
        try:
            ed.strips.new_effect("C", 'COLOR', 1, 1, length=3)
        except TypeError:
            ed.strips.new_effect("C", 'COLOR', 1, 1, frame_end=4)
        r = sc.render
        r.resolution_x = r.resolution_y = 32
        r.resolution_percentage = 100
        sc.frame_start, sc.frame_end = 1, 3
        r.use_sequencer = True
        ims = r.image_settings
        if hasattr(ims, "media_type"):   # 5.0+: choose video first
            ims.media_type = 'VIDEO'
        ims.file_format = 'FFMPEG'
        fmt = {".mp4": "MPEG4", ".mov": "QUICKTIME", ".avi": "AVI", ".mkv": "MKV", ".webm": "WEBM"}[ext]
        r.ffmpeg.format = fmt
        r.ffmpeg.codec = "WEBM" if ext == ".webm" else "H264"
        r.filepath = path
        r.use_file_extension = False
        bpy.ops.render.render(animation=True, scene=sc.name)
    finally:
        bpy.data.scenes.remove(sc)
    if not os.path.isfile(path):
        raise RuntimeError("render wrote no video")


def _blend(path):
    mesh = bpy.data.meshes.new("CanaryTestMesh")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    obj = bpy.data.objects.new("CanaryTestObject", mesh)
    mat = bpy.data.materials.new("CanaryTestMaterial")
    mesh.materials.append(mat)
    coll = bpy.data.collections.new("CanaryTestCollection")
    coll.objects.link(obj)
    bpy.data.libraries.write(path, {coll, obj, mesh, mat}, fake_user=True)
    bpy.data.collections.remove(coll)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    bpy.data.materials.remove(mat)


def _scene_file(path, ext):
    """glTF / FBX of one quad, written by Blender's own bundled exporters into a temporary scene."""
    import addon_utils
    mod = "io_scene_fbx" if ext == ".fbx" else "io_scene_gltf2"
    addon_utils.enable(mod, default_set=False)
    sc = bpy.data.scenes.new("CanaryExport")
    mesh = bpy.data.meshes.new("CanaryExportMesh")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    obj = bpy.data.objects.new("CanaryExportObject", mesh)
    sc.collection.objects.link(obj)
    win = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
    ov = {"scene": sc} | ({"window": win} if win else {})
    try:
        with bpy.context.temp_override(**ov):
            if ext == ".fbx":
                bpy.ops.export_scene.fbx(filepath=path, use_selection=False)
            else:
                bpy.ops.export_scene.gltf(filepath=path, export_format="GLB" if ext == ".glb" else "GLTF_SEPARATE")
    finally:
        bpy.data.scenes.remove(sc)
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)


def _zip(path, folder):
    import zipfile
    inner = os.path.join(folder, "canary_in_zip.txt")
    with open(inner, "w", encoding="utf-8") as f:
        f.write(TEXT[".txt"])
    with zipfile.ZipFile(path, "w") as z:
        z.write(inner, "canary/canary.txt")
    os.remove(inner)


def make_one(folder, ext, i):
    name = f"canary_{i + 1}{ext}" if ext in IMAGE_FORMATS else f"canary{ext}"
    path = os.path.join(folder, name)
    if os.path.isfile(path):
        return path
    if ext in IMAGE_FORMATS:
        _image(path, ext, i)
    elif ext in TEXT:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(TEXT[ext])
    elif ext in SOUND:
        _sound(path, ext)
    elif ext in VIDEO:
        _video(path, ext)
    elif ext == ".blend":
        _blend(path)
    elif ext == ".zip":
        _zip(path, folder)
    elif ext in (".glb", ".gltf", ".fbx"):
        _scene_file(path, ext)
    else:
        raise ValueError(f"no maker for {ext}")
    return path


def make(p, folder):
    """Create the planned files in folder; returns (props for the operator, note)."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    if p.get("folder_only"):
        for e in p["exts"]:
            paths.append(make_one(folder, e, 0))
    else:
        ext = p["exts"][0]
        if ext in IMAGE_FORMATS:
            paths = [make_one(folder, ext, i) for i in range(p["count"])]
        else:
            paths = [make_one(folder, ext, 0)]
    names = [os.path.basename(x) for x in paths]
    props = {}
    if "filepath" in p["props"]:
        props["filepath"] = paths[0]
    if "directory" in p["props"]:
        props["directory"] = folder + os.sep
    if "files" in p["props"]:
        props["files"] = [{"name": n} for n in names]
    if "filename" in p["props"]:
        props["filename"] = names[0]
    if p.get("folder_only"):
        note = "test folder (" + ", ".join(names) + ")"
    elif len(names) > 1:
        note = f"test files ({len(names)} × {p['exts'][0]})"
    else:
        note = f"test file ({names[0]})"
    return props, note
