"""Download portable Blender builds from download.blender.org into blender/ (sha256 checked).

    python tools/get_blender.py 4.5 5.3          # newest 4.5.x and 5.3.x
    python tools/get_blender.py 4.5.17 5.3.0     # exact versions
    python tools/get_blender.py 4.5 --dry-run    # only show what would be downloaded
    python tools/get_blender.py 5.4              # not released yet: the newest daily alpha build
    python tools/get_blender.py 5.4 --update     # replace it with today's daily build

A series that has no release folder yet (the next Blender) is taken from builder.blender.org/download/daily
and unpacked as blender/blender-5.4.0-alpha-<platform>/ (the build hash is in BUILD.txt there).

Windows: the portable .zip; Linux: the .tar.xz. About 350-450 MB per version.
"""
import argparse
import hashlib
import os
import re
import sys
import tarfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://download.blender.org/release"
DAILY = "https://builder.blender.org/download/daily/?format=json&v=1"
UA = {"User-Agent": "addoncanary-get-blender/0.2"}
if os.name == "nt":
    PLATFORM, EXT = "windows-x64", ".zip"
elif sys.platform.startswith("linux"):
    PLATFORM, EXT = "linux-x64", ".tar.xz"
else:
    sys.exit("error: only Windows and Linux builds are supported (macOS: not tested yet, see README).")


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def resolve_daily(version):
    """The newest daily build of a series with no release yet: (series, 'X.Y.Z-alpha', url, sha256_url, file name)."""
    import json
    series = ".".join(version.split(".")[:2])
    arch, ext = ("amd64", "zip") if os.name == "nt" else ("x86_64", "tar.xz")
    plat = "windows" if os.name == "nt" else "linux"
    try:
        items = json.loads(fetch(DAILY))
    except (OSError, ValueError) as e:
        sys.exit(f"error: cannot read the daily builds list ({e}).")
    cand = [x for x in items if x["version"].startswith(series + ".") and x["platform"] == plat
            and x["architecture"] == arch and x["file_name"].endswith("." + ext)
            and x["risk_id"] in ("alpha", "beta", "rc")]
    if not cand:
        sys.exit(f"error: Blender {series} has no release and no daily build for {plat} {arch} at builder.blender.org.")
    best = max(cand, key=lambda x: x["file_mtime"])
    return series, f"{best['version']}-{best['risk_id']}", best["url"], best["url"] + ".sha256", best["file_name"], best["hash"]


def resolve(version):
    """'4.5' -> '4.5.17' (newest in the release folder); '4.5.17' stays."""
    series = ".".join(version.split(".")[:2])
    try:
        listing = fetch(f"{BASE}/Blender{series}/").decode("utf-8", "replace")
    except OSError as e:   # HTTPError 404 = no such release; URLError = no network
        sys.exit(f"error: cannot read {BASE}/Blender{series}/ ({e}). Is {version} a released Blender version?")
    found = sorted({m for m in re.findall(rf"blender-({re.escape(series)}\.\d+)-{PLATFORM}{re.escape(EXT)}\"", listing)},
                   key=lambda v: [int(x) for x in v.split(".")])
    if version.count(".") >= 2:
        if version not in found:
            sys.exit(f"error: no {PLATFORM} build of Blender {version} at {BASE}/Blender{series}/")
        return series, version
    if not found:
        sys.exit(f"error: no {PLATFORM} builds found at {BASE}/Blender{series}/")
    return series, found[-1]


def download(url, path):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(path + ".part", "wb") as f:
        total, done = int(r.headers.get("Content-Length") or 0), 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r  {done >> 20} / {total >> 20} MB", end="", flush=True)
    print()
    os.replace(path + ".part", path)


def unpack(archive, dest_root):
    if archive.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for n in z.namelist():   # no paths outside the target folder
                if not os.path.abspath(os.path.join(dest_root, n)).startswith(os.path.abspath(dest_root)):
                    sys.exit(f"error: unsafe path in archive: {n}")
            z.extractall(dest_root)
    else:
        with tarfile.open(archive) as t:
            if hasattr(tarfile, "data_filter"):
                t.extractall(dest_root, filter="data")
            else:
                t.extractall(dest_root)


def get_daily(version, a):
    series, full, url, sha_url, fname, build = resolve_daily(version)
    folder = os.path.join(a.dest, f"blender-{full}-{PLATFORM}")
    archive = os.path.join(a.dest, fname)
    marker = os.path.join(folder, "BUILD.txt")
    have = open(marker).read().strip() if os.path.isfile(marker) else None
    print(f"Blender {series} is not released: daily build {build} ({full})")
    if os.path.isdir(folder) and not a.update:
        note = "" if have == build else f" (newer daily build {build} exists, --update replaces it)"
        print(f"  already in {os.path.relpath(folder, ROOT)}, build {have}{note}")
        return
    print(f"  {url}")
    if a.dry_run:
        return
    want = fetch(sha_url).decode().split()[0].lower()
    if not os.path.exists(archive):
        download(url, archive)
    h = hashlib.sha256()
    with open(archive, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    if h.hexdigest() != want:
        os.remove(archive)
        sys.exit(f"error: sha256 mismatch for {fname}, file removed. Try again.")
    print("  sha256 OK, unpacking...")
    import shutil
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    tmp = os.path.join(a.dest, "_unpack_daily")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    unpack(archive, tmp)
    inner = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
    src = os.path.join(tmp, inner[0]) if len(inner) == 1 else tmp
    shutil.move(src, folder)
    shutil.rmtree(tmp, ignore_errors=True)
    with open(os.path.join(folder, "BUILD.txt"), "w") as f:
        f.write(build)
    os.remove(archive)
    print(f"  ready: {os.path.relpath(folder, ROOT)}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("versions", nargs="+", help="e.g. 4.5 5.3 or 4.5.17")
    ap.add_argument("--dest", default=os.path.join(ROOT, "blender"), help="target folder (default: blender/)")
    ap.add_argument("--dry-run", action="store_true", help="only print what would be downloaded")
    ap.add_argument("--update", action="store_true", help="replace an already downloaded daily build by the newest one")
    a = ap.parse_args()
    os.makedirs(a.dest, exist_ok=True)
    for v in a.versions:
        series = ".".join(v.split(".")[:2])
        try:
            fetch(f"{BASE}/Blender{series}/")
            released = True
        except OSError:
            released = False
        if not released:
            get_daily(v, a)
            continue
        series, full = resolve(v)
        name = f"blender-{full}-{PLATFORM}"
        folder, archive = os.path.join(a.dest, name), os.path.join(a.dest, name + EXT)
        url = f"{BASE}/Blender{series}/{name}{EXT}"
        if os.path.isdir(folder):
            print(f"Blender {full}: already in {os.path.relpath(folder, ROOT)}")
            continue
        sums = fetch(f"{BASE}/Blender{series}/blender-{full}.sha256").decode()
        want = next((l.split()[0] for l in sums.splitlines() if l.strip().endswith(name + EXT)), None)
        if not want:
            sys.exit(f"error: no sha256 for {name}{EXT} in the official checksum file")
        print(f"Blender {full}: {url}")
        if a.dry_run:
            continue
        if not os.path.exists(archive):
            download(url, archive)
        h = hashlib.sha256()
        with open(archive, "rb") as f:
            while chunk := f.read(1 << 20):
                h.update(chunk)
        if h.hexdigest() != want:
            os.remove(archive)
            sys.exit(f"error: sha256 mismatch for {name}{EXT}, file removed. Try again.")
        print("  sha256 OK, unpacking...")
        unpack(archive, a.dest)
        print(f"  ready: {os.path.relpath(folder, ROOT)}")


if __name__ == "__main__":
    main()
