"""Download portable Blender builds from download.blender.org into blender/ (sha256 checked).

    python tools/get_blender.py 4.5 5.3          # newest 4.5.x and 5.3.x
    python tools/get_blender.py 4.5.17 5.3.0     # exact versions
    python tools/get_blender.py 4.5 --dry-run    # only show what would be downloaded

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
UA = {"User-Agent": "addoncanary-get-blender/0.1"}
if os.name == "nt":
    PLATFORM, EXT = "windows-x64", ".zip"
elif sys.platform.startswith("linux"):
    PLATFORM, EXT = "linux-x64", ".tar.xz"
else:
    sys.exit("error: only Windows and Linux builds are supported (macOS: not tested yet, see README).")


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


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


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("versions", nargs="+", help="e.g. 4.5 5.3 or 4.5.17")
    ap.add_argument("--dest", default=os.path.join(ROOT, "blender"), help="target folder (default: blender/)")
    ap.add_argument("--dry-run", action="store_true", help="only print what would be downloaded")
    a = ap.parse_args()
    os.makedirs(a.dest, exist_ok=True)
    for v in a.versions:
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
