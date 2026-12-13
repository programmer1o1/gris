<p align="center">
  <img src="./logo.svg" alt="gris.exe" width="460">
</p>

# gris.exe

A working recreation of the scene editor featured in *Interloper — Gris (Remastered)*.

GRIS is a small 3D modeling environment with primitive geometry, vertex editing, procedural object behavior, painting tools, and INT_MENU. The interface and default scene are based on the software shown in the original footage.

[Download](https://github.com/programmer1o1/gris/releases/latest) · [Releases](https://github.com/programmer1o1/gris/releases) · [Changelog](./CHANGELOG.md)

## Installation

Download a build for your operating system from [Releases](https://github.com/programmer1o1/gris/releases).

### macOS

Open the disk image and drag `gris.app` into Applications.

The macOS build is ad-hoc signed and is not notarized by Apple.

### Windows

Extract the release archive and run `gris.exe`.

### Linux

Extract the archive and run the `gris` executable.

## Running from source

GRIS requires Python 3.11 or newer, Tkinter, and an OpenGL 3.3 compatible graphics driver.

```sh
git clone https://github.com/programmer1o1/gris.git
cd gris

python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
python gris.py
```

On Windows, activate the virtual environment with `.venv\Scripts\activate`.

Homebrew users may need to install the matching `python-tk` package separately.

## Toolbox

| Tool | Description |
|---|---|
| CREATE OBJECT | Create cubes, spheres, cones, squares, circles, ovals, and triangles. |
| DELETE | Remove the selected object. |
| EDIT VERTEX | Manipulate individual mesh vertices. |
| OBSERVER | Switch between perspective and overhead views. |
| LOAD OBJECT | Import a saved object or Wavefront OBJ mesh. |
| PAINT ATLAS | Change object colors or draw on the checkerboard in Observer view. |
| INT_MENU | Enter the extended checkerboard environment. |
| TOGGLE | Show or hide the floor. |
| ADJUST ICONS | Toggle toolbox icons and labels. |

## Controls

| Input | Action |
|---|---|
| Left click | Select an object |
| Left drag | Orbit the camera |
| Right drag | Pan the camera |
| Shift + left drag | Pan the camera |
| Scroll wheel | Zoom |
| Double-click viewport | Expand or restore the viewport |
| Arrow keys | Rotate selected geometry |
| F5 | Add AI |
| F6 | Remove AI |
| F7 | Stand the reference cone upright |
| F8 | Restore the reference cone's resting shape |
| F9 | Resume autonomous deformation |
| F10 | Expand or restore the viewport |
| F11 | Toggle Observer view |
| Space | Pause or resume playback |
| A / B | Confirm or cancel INT_MENU |
| Ctrl / Cmd + S | Save scene |
| Ctrl / Cmd + O | Open scene |
| Ctrl / Cmd + Shift + S | Save selected object |
| Escape | Cancel the current operation |

## Object behavior

AI-enabled objects deform their own geometry over time.

The red cone in `scene_test_1.dme` uses a separate procedural deformation system that controls its shape, proportions, curvature, and orientation. Its behavior is generated locally without external services or machine learning models.

## File formats

| Extension | Description |
|---|---|
| `.dme` | GRIS scene |
| `.gobj` | GRIS object |
| `.obj` | Wavefront OBJ geometry |

GRIS uses its own JSON-based scene and object formats. Its `.dme` files are not Valve DMX files.

## Building

Install the build dependencies:

```sh
python -m pip install -r requirements-build.txt
```

Build for the current operating system:

```sh
python build.py
```

To generate a macOS disk image:

```sh
python build.py --dmg
```

Build output is written to `dist/`.

## Implementation

GRIS uses Python, pygame-ce, SDL2, ModernGL, and NumPy. The viewport uses hardware depth testing and OpenGL rendering. Native high-resolution rendering is supported on compatible macOS displays.

Tkinter is used for native file and color dialogs.

## Credits

Based on *Interloper* by Anomidae.

This is an unofficial fan recreation. It is not affiliated with or endorsed by the original creator. The implementation and simulated behavior are interpretations of the software depicted in the series.
