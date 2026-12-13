#!/usr/bin/env python3
"""
Cross-platform native build script for gris.exe.

Generates crisp native app icons (.icns, .ico, .png) directly from gris.py's
vector geometry (zero external image dependencies) and packages:
  - macOS:   dist/gris.app (+ dist/gris-macos-<arch>.zip / optional .dmg)
  - Windows: dist/gris.exe
  - Linux:   dist/gris (+ dist/gris-linux-<arch>.tar.gz with .desktop + icon)

Usage:
    python3 build.py                # Build native app for current OS
    python3 build.py --icons-only   # Generate .icns, .ico, .png only
    python3 build.py --dmg          # Also create a .dmg on macOS
"""

import argparse
import os
import platform
import plistlib
import shutil
import struct
import subprocess
import sys
import tarfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gris  # noqa: E402


def write_ico(path, png_by_size):
    """Write a multi-resolution Windows .ico file containing PNG frames."""
    sizes = sorted(png_by_size.keys())
    header = struct.pack("<HHH", 0, 1, len(sizes))
    entries = bytearray()
    payload = bytearray()
    offset = 6 + 16 * len(sizes)
    for sz in sizes:
        data = png_by_size[sz]
        dim = 0 if sz >= 256 else sz
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        payload.extend(data)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(header + entries + payload)


def write_icns(path, png_by_size):
    """Write a native macOS .icns file containing PNG icon representations."""
    type_map = (
        (16, b"icp4"),
        (32, b"icp5"),
        (64, b"icp6"),
        (128, b"ic07"),
        (256, b"ic08"),
        (512, b"ic09"),
    )
    chunks = bytearray()
    for sz, ostype in type_map:
        if sz in png_by_size:
            data = png_by_size[sz]
            chunks.extend(ostype + struct.pack(">I", 8 + len(data)) + data)
    total_len = 8 + len(chunks)
    with open(path, "wb") as f:
        f.write(b"icns" + struct.pack(">I", total_len) + chunks)


def generate_icons(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sizes = (16, 32, 48, 64, 128, 256, 512)
    png_by_size = {sz: gris.build_app_icon_png(sz) for sz in sizes}

    png_path = os.path.join(out_dir, "gris.png")
    ico_path = os.path.join(out_dir, "gris.ico")
    icns_path = os.path.join(out_dir, "gris.icns")

    with open(png_path, "wb") as f:
        f.write(png_by_size[256])
    write_ico(ico_path, {sz: png_by_size[sz] for sz in (16, 32, 48, 64, 128, 256)})
    write_icns(icns_path, png_by_size)
    return png_path, ico_path, icns_path


def norm_arch():
    m = platform.machine().lower()
    if m in ("x86_64", "amd64"):
        return "x64"
    if m in ("arm64", "aarch64"):
        return "arm64"
    return m


def patch_macos_plist(app_path):
    plist_path = os.path.join(app_path, "Contents", "Info.plist")
    if not os.path.exists(plist_path):
        return
    with open(plist_path, "rb") as f:
        info = plistlib.load(f)
    info["CFBundleName"] = "gris.exe"
    info["CFBundleDisplayName"] = "gris.exe"
    info["CFBundleIdentifier"] = "com.gris.editor"
    info["CFBundleVersion"] = "0.94b"
    info["CFBundleShortVersionString"] = "0.94b"
    info["NSHighResolutionCapable"] = True
    with open(plist_path, "wb") as f:
        plistlib.dump(info, f)


def zip_dir(src_dir, zip_path):
    base = os.path.dirname(os.path.abspath(src_dir))
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(src_dir):
            for fn in files:
                full = os.path.join(root, fn)
                arc = os.path.relpath(full, base)
                zf.write(full, arc)


def build(make_dmg=False, icons_only=False):
    icons_dir = os.path.join(HERE, "build", "icons")
    png_path, ico_path, icns_path = generate_icons(icons_dir)
    print(f"Generated icons in {icons_dir}")
    if icons_only:
        return

    dist_dir = os.path.join(HERE, "dist")
    work_dir = os.path.join(HERE, "build", "pyinstaller")
    spec_dir = os.path.join(HERE, "build")
    arch = norm_arch()

    common = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name", "gris",
        "--distpath", dist_dir,
        "--workpath", work_dir,
        "--specpath", spec_dir,
    ]

    if sys.platform == "darwin":
        cmd = common + [
            "--windowed",
            "--onedir",
            "--icon", icns_path,
            "--osx-bundle-identifier", "com.gris.editor",
            os.path.join(HERE, "gris.py"),
        ]
        subprocess.run(cmd, check=True)
        app_path = os.path.join(dist_dir, "gris.app")
        patch_macos_plist(app_path)
        zip_out = os.path.join(dist_dir, f"gris-macos-{arch}.zip")
        # Use ditto on macOS to preserve symlinks and executable permissions inside .app
        if shutil.which("ditto"):
            subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", app_path, zip_out], check=True)
        else:
            zip_dir(app_path, zip_out)
        print(f"Built macOS app: {app_path}")
        print(f"Packaged archive: {zip_out}")
        if make_dmg and shutil.which("hdiutil"):
            dmg_out = os.path.join(dist_dir, f"gris-macos-{arch}.dmg")
            if os.path.exists(dmg_out):
                os.unlink(dmg_out)
            subprocess.run([
                "hdiutil", "create", "-volname", "gris.exe",
                "-srcfolder", app_path, "-ov", "-format", "UDZO", dmg_out,
            ], check=True)
            print(f"Packaged DMG: {dmg_out}")

    elif sys.platform == "win32":
        cmd = common + [
            "--windowed",
            "--onefile",
            "--icon", ico_path,
            os.path.join(HERE, "gris.py"),
        ]
        subprocess.run(cmd, check=True)
        exe_path = os.path.join(dist_dir, "gris.exe")
        zip_out = os.path.join(dist_dir, f"gris-windows-{arch}.zip")
        with zipfile.ZipFile(zip_out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(exe_path, "gris.exe")
        print(f"Built Windows executable: {exe_path}")
        print(f"Packaged archive: {zip_out}")

    else:
        cmd = common + [
            "--onefile",
            os.path.join(HERE, "gris.py"),
        ]
        subprocess.run(cmd, check=True)
        bin_path = os.path.join(dist_dir, "gris")
        desktop_path = os.path.join(dist_dir, "gris.desktop")
        with open(desktop_path, "w", encoding="utf-8") as f:
            f.write(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=gris.exe\n"
                "Comment=GRIS Scene & Mesh Authoring Tool\n"
                "Exec=gris\n"
                "Icon=gris\n"
                "Categories=Graphics;3DGraphics;\n"
                "Terminal=false\n"
            )
        tar_out = os.path.join(dist_dir, f"gris-linux-{arch}.tar.gz")
        with tarfile.open(tar_out, "w:gz") as tf:
            tf.add(bin_path, arcname="gris/gris")
            tf.add(png_path, arcname="gris/gris.png")
            tf.add(desktop_path, arcname="gris/gris.desktop")
        print(f"Built Linux binary: {bin_path}")
        print(f"Packaged archive: {tar_out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build native gris.exe bundles.")
    ap.add_argument("--icons-only", action="store_true", help="Only generate .icns, .ico, and .png icons.")
    ap.add_argument("--dmg", action="store_true", help="Also build a .dmg disk image on macOS.")
    args = ap.parse_args()
    build(make_dmg=args.dmg, icons_only=args.icons_only)
