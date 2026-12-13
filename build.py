#!/usr/bin/env python3
"""Build GRIS desktop releases."""

import argparse
import ast
import hashlib
import importlib.util
import io
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from pathlib import Path


ROOT = Path(__file__).resolve().parent

SOURCE = ROOT / "gris.py"

FONT_FILE = None

FONT_CANDIDATES = [
    ROOT / "fonts" / "Century Gothic.ttf",
    ROOT / "fonts" / "CenturyGothic.ttf",
    ROOT / "fonts" / "GOTHIC.TTF",

    Path.home() / "Library/Fonts/Century Gothic.ttf",

    Path("/Library/Fonts/Century Gothic.ttf"),

    Path(
        "/Applications/Microsoft Word.app/Contents/"
        "Resources/DFonts/Century Gothic.ttf"
    ),

    Path(
        "/Applications/Microsoft PowerPoint.app/Contents/"
        "Resources/DFonts/Century Gothic.ttf"
    ),

    Path("C:/Windows/Fonts/GOTHIC.TTF"),
]

BUILD = ROOT / "build" / "desktop"
ICONS = BUILD / "icons"
DIST = ROOT / "dist"

NAME = "gris"
DISPLAY_NAME = "gris.exe"
IDENTIFIER = "com.gris.editor"

SYSTEM = platform.system().lower()

ARCH = {
    "aarch64": "arm64",
    "arm64": "arm64",
    "amd64": "x64",
    "x86_64": "x64",
}.get(
    platform.machine().lower(),
    platform.machine().lower()
)


def run(*args, cwd=None):
    command = [str(arg) for arg in args]

    print()
    print("  >", " ".join(command))

    subprocess.run(
        command,
        cwd=cwd or ROOT,
        check=True
    )


def heading(text):
    print()
    print(f"── {text} " + "─" * max(0, 48 - len(text)))
    print()


def get_version():
    tree = ast.parse(
        SOURCE.read_text(encoding="utf-8")
    )

    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue

        for target in node.targets:
            if (
                isinstance(target, ast.Name)
                and target.id == "APP_VERSION"
            ):
                return ast.literal_eval(node.value)

    return "1.1.0"


def check_dependencies():
    required = {
        "PyInstaller": "pyinstaller",
        "pygame": "pygame-ce",
        "moderngl": "moderngl",
        "glcontext": "glcontext",
        "numpy": "numpy",
        "PIL": "pillow",
        "tkinter": "tkinter",
    }

    missing = []

    for module, package in required.items():
        if importlib.util.find_spec(module) is None:
            missing.append(package)

    if missing:
        raise SystemExit(
            "Missing dependencies: " + ", ".join(missing)
        )

    if not SOURCE.is_file():
        raise SystemExit("gris.py was not found.")

    source = SOURCE.read_text(encoding="utf-8")

    compile(source, str(SOURCE), "exec")

    required = (
        "class Renderer:",
        "class RetinaWindow:",
        "def application_data():",
        "import moderngl",
        "import pygame",
    )

    for component in required:
        if component not in source:
            raise SystemExit(
                f"Missing application component: {component}"
            )


def application_icon(size=2048):
    from PIL import Image, ImageDraw, ImageFilter

    # All coordinates use a 1024-unit design grid.

    scale = size / 1024

    def s(value):
        return round(value * scale)

    def box(x0, y0, x1, y1):
        return tuple(s(v) for v in (x0, y0, x1, y1))

    image = Image.new(
        "RGBA",
        (size, size),
        (0, 0, 0, 0)
    )

    shadow = Image.new(
        "RGBA",
        image.size,
        (0, 0, 0, 0)
    )

    shadow_draw = ImageDraw.Draw(shadow)

    shadow_draw.rounded_rectangle(
        box(104, 120, 920, 936),
        radius=s(182),
        fill=(0, 0, 0, 88)
    )

    shadow = shadow.filter(
        ImageFilter.GaussianBlur(s(17))
    )

    image.alpha_composite(shadow)

    draw = ImageDraw.Draw(image)

    # Graphite edge.

    draw.rounded_rectangle(
        box(100, 100, 924, 924),
        radius=s(184),
        fill="#696969"
    )

    # Light bevel.

    draw.rounded_rectangle(
        box(104, 104, 920, 918),
        radius=s(180),
        fill="#d1d1d1"
    )

    # Lower edge.

    draw.rounded_rectangle(
        box(110, 113, 920, 920),
        radius=s(176),
        fill="#888888"
    )

    # Main application gray.

    draw.rounded_rectangle(
        box(111, 111, 913, 913),
        radius=s(174),
        fill="#aeaeae"
    )

    draw.rounded_rectangle(
        box(116, 116, 908, 908),
        radius=s(170),
        outline="#b9b9b9",
        width=max(1, s(2))
    )

    # Original GRIS title-bar emblem.

    silhouette = (
        (14.5, 1.5),
        (25.2, 7.0),
        (21.8, 9.8),
        (29.2, 21.8),
        (27.0, 26.0),
        (25.2, 25.6),
        (18.0, 12.6),
        (15.6, 11.8),
        (11.5, 14.4),
        (12.6, 6.8),
    )

    upper_facet = (
        (14.5, 1.8),
        (24.6, 6.9),
        (21.4, 9.1),
        (12.9, 7.8),
    )

    highlight = (
        (14.6, 2.0),
        (20.8, 5.2),
        (16.2, 6.4),
        (13.5, 5.4),
    )

    shaft_facet = (
        (21.8, 9.8),
        (29.2, 21.8),
        (27.0, 26.0),
        (26.0, 22.0),
        (19.9, 11.4),
    )

    factor = 25.2

    def transform(points, dx=0, dy=0):
        return [
            (
                s(512 + (x - 20.35) * factor + dx),
                s(510 + (y - 13.75) * factor + dy)
            )
            for x, y in points
        ]

    # Small hard-edged offset, similar to GRIS panels.

    draw.polygon(
        transform(silhouette, 8, 12),
        fill="#919191"
    )

    draw.polygon(
        transform(silhouette),
        fill="#151515"
    )

    draw.polygon(
        transform(shaft_facet),
        fill="#242424"
    )

    draw.polygon(
        transform(upper_facet),
        fill="#484848"
    )

    draw.polygon(
        transform(highlight),
        fill="#686868"
    )

    return image


def generate_icons():
    from PIL import Image

    heading("Application icons")

    ICONS.mkdir(parents=True, exist_ok=True)

    master = application_icon(3072)

    def resized(size):
        return master.resize(
            (size, size),
            Image.Resampling.LANCZOS
        )

    png = ICONS / "gris.png"
    ico = ICONS / "gris.ico"
    icns = ICONS / "gris.icns"

    resized(1024).save(png)

    resized(256).save(
        ico,
        format="ICO",
        sizes=[
            (16, 16),
            (24, 24),
            (32, 32),
            (48, 48),
            (64, 64),
            (128, 128),
            (256, 256),
        ]
    )

    if SYSTEM == "darwin":
        iconset = ICONS / "gris.iconset"

        if iconset.exists():
            shutil.rmtree(iconset)

        iconset.mkdir(parents=True)

        for size in (16, 32, 128, 256, 512):
            resized(size).save(
                iconset / f"icon_{size}x{size}.png"
            )

            resized(size * 2).save(
                iconset / f"icon_{size}x{size}@2x.png"
            )

        run(
            "iconutil",
            "-c", "icns",
            iconset,
            "-o", icns
        )

    else:
        resized(1024).save(
            icns,
            format="ICNS"
        )

    print()
    print("  Generated dedicated GRIS icon.")
    print("  PNG: ", png)
    print("  ICO: ", ico)
    print("  ICNS:", icns)

    return png, ico, icns


def find_build_font():
    for candidate in FONT_CANDIDATES:
        if candidate.is_file():
            return candidate

    return None


def checksum(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            digest.update(block)

    return digest.hexdigest()


def write_checksums(paths):
    output = DIST / "SHA256SUMS.txt"

    lines = [
        f"{checksum(path)}  {path.name}"
        for path in paths
        if path.exists()
    ]

    output.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    print("  Checksums:", output)


def pyinstaller_command(work, destination):
    command = [
        sys.executable,
        "-m",
        "PyInstaller",

        "--noconfirm",
        "--clean",
        "--noupx",
        "--log-level", "WARN",

        "--name", NAME,

        "--distpath", destination,
        "--workpath", work / "work",
        "--specpath", work,

        "--hidden-import", "pygame",
        "--hidden-import", "pygame.base",
        "--hidden-import", "pygame.font",
        "--hidden-import", "pygame._sdl2",
        "--hidden-import", "pygame._sdl2.video",

        "--hidden-import", "moderngl",
        "--hidden-import", "glcontext",

        "--hidden-import", "tkinter",
        "--hidden-import", "tkinter.filedialog",
        "--hidden-import", "tkinter.colorchooser",
        "--hidden-import", "tkinter.messagebox",

        "--collect-submodules", "glcontext",
        "--collect-binaries", "glcontext",
        "--collect-binaries", "moderngl",
    ]

    if FONT_FILE is not None:
        command.extend([
            "--add-data",
            f"{FONT_FILE}{os.pathsep}fonts",
        ])

    return command


def update_plist(app, version):
    plist = app / "Contents" / "Info.plist"

    with plist.open("rb") as file:
        info = plistlib.load(file)

    info.update({
        "CFBundleName": DISPLAY_NAME,
        "CFBundleDisplayName": DISPLAY_NAME,
        "CFBundleIdentifier": IDENTIFIER,

        "CFBundleVersion": version,
        "CFBundleShortVersionString": version,

        "CFBundlePackageType": "APPL",

        "NSHighResolutionCapable": True,
        "NSSupportsAutomaticGraphicsSwitching": True,

        "LSApplicationCategoryType":
            "public.app-category.graphics-design",

        "NSHumanReadableCopyright":
            "GRIS — Unofficial recreation",
    })

    with plist.open("wb") as file:
        plistlib.dump(info, file)

    run("plutil", "-lint", plist)


def sign_app(app):
    heading("Code signing")

    run(
        "codesign",
        "--force",
        "--sign", "-",
        "--timestamp=none",
        app
    )

    run(
        "codesign",
        "--verify",
        "--deep",
        "--strict",
        "--verbose=1",
        app
    )


def copy_macos_app(source, destination):
    if destination.exists():
        previous = destination.with_name(
            destination.stem + ".previous.app"
        )

        if previous.exists():
            shutil.rmtree(previous)

        destination.rename(previous)
    else:
        previous = None

    try:
        run(
            "ditto",
            source,
            destination
        )

        run(
            "codesign",
            "--verify",
            "--deep",
            "--strict",
            destination
        )

    except Exception:
        if destination.exists():
            shutil.rmtree(destination)

        if previous is not None and previous.exists():
            previous.rename(destination)

        raise


def build_dmg(app, version, work):
    heading("Disk image")

    staging = work / "installer"

    staging.mkdir(parents=True, exist_ok=True)

    run(
        "ditto",
        app,
        staging / "gris.app"
    )

    (staging / "Applications").symlink_to(
        "/Applications",
        target_is_directory=True
    )

    output = DIST / (
        f"gris-{version}-macos-{ARCH}.dmg"
    )

    run(
        "hdiutil",
        "create",
        "-volname", DISPLAY_NAME,
        "-srcfolder", staging,
        "-fs", "HFS+",
        "-format", "UDZO",
        "-ov",
        output
    )

    run("hdiutil", "verify", output)

    return output


def build_macos(version, icons, work, make_dmg):
    png, ico, icns = icons

    destination = work / "output"

    command = pyinstaller_command(
        work,
        destination
    )

    command.extend([
        "--onedir",
        "--windowed",

        "--icon", icns,

        "--osx-bundle-identifier",
        IDENTIFIER,

        "--add-data",
        f"{png}{os.pathsep}assets",

        SOURCE,
    ])

    heading("Building macOS application")

    run(*command)

    app = destination / "gris.app"

    if not app.exists():
        raise RuntimeError("PyInstaller did not produce gris.app.")

    update_plist(app, version)
    sign_app(app)

    heading("Release archive")

    archive = DIST / (
        f"gris-{version}-macos-{ARCH}.zip"
    )

    if archive.exists():
        archive.unlink()

    run(
        "ditto",
        "-c",
        "-k",
        "--sequesterRsrc",
        "--keepParent",
        app,
        archive
    )

    releases = [archive]

    if make_dmg:
        releases.append(
            build_dmg(app, version, work)
        )

    heading("Application bundle")

    output_app = DIST / "gris.app"

    try:
        copy_macos_app(app, output_app)

        print("  Application:", output_app)

    except (OSError, subprocess.CalledProcessError) as error:
        print()
        print("  Could not copy the application bundle")
        print("  to the project volume:", error)
        print()
        print("  The ZIP/DMG was built on the local filesystem.")
        print("  Extract or install it on your Mac's internal drive.")

    return releases


def build_windows(version, icons, work):
    png, ico, icns = icons

    destination = work / "output"

    command = pyinstaller_command(
        work,
        destination
    )

    command.extend([
        "--onefile",
        "--windowed",
        "--icon", ico,
        "--add-data", f"{png}{os.pathsep}assets",
        SOURCE,
    ])

    heading("Building Windows application")

    run(*command)

    executable = DIST / "gris.exe"

    shutil.copy2(
        destination / "gris.exe",
        executable
    )

    archive = DIST / (
        f"gris-{version}-windows-{ARCH}.zip"
    )

    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_DEFLATED
    ) as file:
        file.write(executable, "gris.exe")

    return [executable, archive]


def build_linux(version, icons, work):
    png, ico, icns = icons

    destination = work / "output"

    command = pyinstaller_command(
        work,
        destination
    )

    command.extend([
        "--onefile",
        "--add-data", f"{png}{os.pathsep}assets",
        SOURCE,
    ])

    heading("Building Linux application")

    run(*command)

    executable = DIST / "gris"

    shutil.copy2(
        destination / "gris",
        executable
    )

    desktop = DIST / "gris.desktop"

    desktop.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=gris.exe\n"
        "Comment=GRIS Scene Editor\n"
        "Exec=gris\n"
        "Icon=gris\n"
        "Categories=Graphics;3DGraphics;\n"
        "Terminal=false\n",
        encoding="utf-8"
    )

    archive = DIST / (
        f"gris-{version}-linux-{ARCH}.tar.gz"
    )

    with tarfile.open(archive, "w:gz") as file:
        file.add(executable, arcname="gris/gris")
        file.add(png, arcname="gris/gris.png")
        file.add(desktop, arcname="gris/gris.desktop")

    return [executable, archive]


def main():
    global FONT_FILE

    parser = argparse.ArgumentParser(
        description="Build GRIS desktop applications."
    )

    parser.add_argument(
        "--dmg",
        action="store_true",
        help="Create a macOS disk image."
    )

    parser.add_argument(
        "--icons-only",
        action="store_true",
        help="Only generate application icons."
    )

    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the output directory after building."
    )

    parser.add_argument(
        "--clean",
        action="store_true",
        help="Remove generated desktop build intermediates."
    )

    parser.add_argument(
        "--bundle-font",
        action="store_true",
        help="Embed the locally installed Century Gothic font."
    )

    parser.add_argument(
        "--font-file",
        type=Path,
        help="Embed a specified TTF or OTF font."
    )

    args = parser.parse_args()

    if args.font_file:
        FONT_FILE = args.font_file.expanduser().resolve()

        if not FONT_FILE.is_file():
            raise SystemExit(
                f"Font does not exist: {FONT_FILE}"
            )

        if FONT_FILE.suffix.lower() not in (".ttf", ".otf"):
            raise SystemExit("Expected a TTF or OTF font.")

    elif args.bundle_font:
        FONT_FILE = find_build_font()

        if FONT_FILE is None:
            raise SystemExit(
                "Century Gothic was not found. "
                "Use --font-file to specify its location."
            )

    check_dependencies()

    version = get_version()

    if args.clean and BUILD.exists():
        shutil.rmtree(BUILD)

    BUILD.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(parents=True, exist_ok=True)

    print()
    print("  GRIS")
    print("  Desktop release builder")
    print()
    print("  Version:      ", version)
    print("  Platform:     ", SYSTEM)
    print("  Architecture: ", ARCH)
    print("  Python:       ", platform.python_version())
    print("  Entry point:  ", SOURCE.name)
    print("  Icon:          Generated GRIS emblem")

    if FONT_FILE:
        print("  Bundled font: ", FONT_FILE)
        print("  Font size:    ", FONT_FILE.stat().st_size, "bytes")
    else:
        print("  Font:          System discovery")

    icons = generate_icons()

    if args.icons_only:
        return

    # Keep PyInstaller and macOS bundle symlinks on a local
    # filesystem even when the project lives on an external disk.

    if SYSTEM == "darwin":
        cache = (
            Path.home()
            / "Library"
            / "Caches"
            / "gris-builder"
        )

        cache.mkdir(parents=True, exist_ok=True)
        temp_parent = str(cache)

    else:
        temp_parent = None

    with tempfile.TemporaryDirectory(
        prefix="gris-build-",
        dir=temp_parent
    ) as temporary:
        work = Path(temporary)

        if SYSTEM == "darwin":
            releases = build_macos(
                version,
                icons,
                work,
                args.dmg
            )

        elif SYSTEM == "windows":
            releases = build_windows(
                version,
                icons,
                work
            )

        else:
            releases = build_linux(
                version,
                icons,
                work
            )

    heading("Release complete")

    for release in releases:
        megabytes = release.stat().st_size / 1048576

        print(
            f"  {release.name}  "
            f"({megabytes:.1f} MB)"
        )

    write_checksums(releases)

    print()
    print("  Output:", DIST)
    print()

    if args.open:
        if SYSTEM == "darwin":
            run("open", DIST)

        elif SYSTEM == "windows":
            os.startfile(DIST)

        else:
            run("xdg-open", DIST)


if __name__ == "__main__":
    main()
