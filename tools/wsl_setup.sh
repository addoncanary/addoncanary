#!/usr/bin/env bash
# Unpack the Linux Blender builds from blender/*.tar.xz into ~/addoncanary-blender (Linux file system:
# much faster than /mnt/d) and print their versions. Used to check AddonCanary under WSL.
#   wsl -d Ubuntu-24.04 -- bash tools/wsl_setup.sh
set -e
here="$(cd "$(dirname "$0")/.." && pwd)"
dest="$HOME/addoncanary-blender"
mkdir -p "$dest"
for tarball in "$here"/blender/blender-*-linux-x64.tar.xz; do
    name="$(basename "$tarball" .tar.xz)"
    [ -d "$dest/$name" ] || tar -xJf "$tarball" -C "$dest"
done
# A fresh WSL Ubuntu lacks two X11 libraries Blender links against (libSM, libICE). The normal fix is
#   sudo apt install libsm6 libice6
# Without sudo: download the official Ubuntu packages and unpack them next to Blender.
libs="$dest/libs"
first="$(ls -d "$dest"/blender-*-linux-x64 | head -1)"
if ldd "$first/blender" | grep -q "not found" && [ ! -d "$libs/usr" ]; then
    mkdir -p "$libs/deb"
    (cd "$libs/deb" && apt-get download libsm6 libice6)
    for d in "$libs"/deb/*.deb; do dpkg -x "$d" "$libs"; done
fi
[ -d "$libs/usr" ] && export LD_LIBRARY_PATH="$libs/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for d in "$dest"/blender-*-linux-x64; do
    echo "== $(basename "$d")"
    ldd "$d/blender" | grep "not found" || true
    "$d/blender" --background --factory-startup --version 2>&1 | head -1 || true
done
echo "LD_LIBRARY_PATH=${LD_LIBRARY_PATH:-}"
