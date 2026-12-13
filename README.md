<p align="center">
  <img src="./logo.svg" alt="gris.exe" width="460">
</p>

# gris.exe

A standalone Python recreation of `gris.exe` (`scene_test_1.dme`) from *Interloper*, built with only the Python standard library (`tkinter`).

## Run

```bash
python3 gris.py
```

Requires Python 3 with `tkinter` (no extra packages needed). On macOS, it launches directly with the custom retro title bar. You can switch back to the native OS title bar at any time under `view`.

## Build Native Binaries

Install PyInstaller (`pip install pyinstaller`) and run:

```bash
python3 build.py
```

- **macOS**: builds `dist/gris.app` and `dist/gris-macos-<arch>.zip` (add `--dmg` for a `.dmg` disk image).
- **Windows**: builds `dist/gris.exe` and `dist/gris-windows-x64.zip`.
- **Linux**: builds `dist/gris` and `dist/gris-linux-x64.tar.gz` (with `.desktop` entry and icon).

GitHub Actions (`.github/workflows/build.yml`) builds macOS, Windows, and Linux artifacts on every push and automatically publishes a GitHub Release when a `v*` tag is pushed.

## Tools

- **CREATE OBJECT**: Spawn a Cube, Sphere, Cone, Square, Circle, Oval, or Triangle.
- **DELETE**: Delete the selected object.
- **EDIT VERTEX**: Drag any vertex on the selected 3D mesh in real time.
- **OBSERVER (`F11`)**: Switch between the top-down Observer view and Perspective view.
- **LOAD OBJECT**: Load saved `.gobj` / `.obj` objects from `saves/`, save the selected object, or browse for files.
- **PAINT ATLAS**: Recolor the active object (`Fill`, `Draw`, `Outline`, or `Pick Hex`). When `OBSERVER` top-down view is on, left-drag on the checkerboard to paint directly on the floor.
- **INT_MENU**: Submit the scene (`A Yes` / `B No`) to enter the infinite checkerboard world.
- **TOGGLE**: Toggle the floor grid.
- **ADJUST ICONS**: Hide/show icons, hide/show labels, or switch tile borders.

## Playback & AI

- **Add AI (`F5`) / Remove AI (`F6`)**: Enable or disable stationary vertex-deforming AI on the selected object.
- **Playback Bar (`||`, `■`, `▶▶`)**: Play/fast-forward (`1x`, `2x`, `4x`), pause (`||`), or stop and reset (`■`).

## Controls

| Input | Action |
|---|---|
| Left-drag | Orbit camera (or pan in Observer top-down / draw when Paint Atlas is active) |
| Right-drag or Shift + Left-drag | Pan camera |
| Scroll wheel | Zoom in / out |
| Click object | Select object |
| `F11` | Toggle Observer top-down / Perspective view |
| `F5` / `F6` | Add AI / Remove AI on selected object |
| `Space` | Play / Pause (or auto-pan in `INT_MENU`) |
| `Cmd/Ctrl + S` | Save scene (`.dme`) |
| `Cmd/Ctrl + O` | Open scene (`.dme`) |
| `Cmd/Ctrl + Shift + S` | Save selected object (`.gobj` / `.obj`) |
| `Esc` | Cancel active tool or modal |
