#!/usr/bin/env python3
"""
gris.exe - scene_test_1.dme  (100% From-Scratch Crisp Python Recreation)

- Zero blurry JPEG bitmaps: every icon, bevel, shadow, dashed border, dither
  tile, and label is drawn from scratch in crisp Retina vector geometry at the
  exact 1:1 coordinates measured from the reference (770x576, plus 1.25x / 1.5x
  HD scale options in `view`).
- True borderless macOS window on launch via Tk 9 `-stylemask ()` (no Mac
  native title bar; optional toggle in `view`).
- Fitted live 3D viewport (527x369, 14x14 checker pad, red cone + apex pennant)
  with full Interloper - Gris (Remastered) workflows: CREATE OBJECT, PAINT ATLAS,
  edit -> Add AI (F5), EDIT VERTEX 3D dragging, and INT_MENU -> A Yes infinite
  checkerboard world.

Run:
    python3 gris/gris.py
"""

import atexit
import base64
import json
import math
import os
import random
import struct
import sys
import tempfile
import tkinter as tk
import tkinter.font as tkfont
import zlib
from tkinter import colorchooser, filedialog, messagebox

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if getattr(sys, "frozen", False):
    if sys.platform == "darwin":
        SAVES_DIR = os.path.expanduser("~/Library/Application Support/gris/saves")
    elif sys.platform == "win32":
        SAVES_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "gris", "saves")
    else:
        SAVES_DIR = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "gris", "saves")
else:
    SAVES_DIR = os.path.join(HERE, "saves")
try:
    os.getcwd()
except OSError:
    try:
        os.chdir(HERE)
    except OSError:
        pass

BASE_W, BASE_H = 770, 576
DEFAULT_SCALE = 1.0  # Exact 1:1 (renders at native 2x Retina sharpness on macOS)

TITLE_H = 28
VP_X, VP_Y, VP_W, VP_H = 215, 71, 527, 369
VP_FRAME = (208, 66, 747, 446)
PB_BAR = (372, 450, 588, 495)
TB_BOX = (21, 66, 198, 554)

TITLE_BTNS = {
    "shade": (675, 2, 700, 26),
    "min":   (703, 2, 727, 26),
    "close": (731, 2, 755, 26),
}
MENUS = {
    "file":    (14, 30, 44, 54),
    "edit":    (48, 30, 85, 54),
    "view":    (89, 30, 133, 54),
    "help":    (137, 30, 177, 54),
    "version": (181, 30, 246, 54),
}
TILES = {
    "create":   (28, 93, 104, 170),
    "delete":   (113, 93, 190, 170),
    "vertex":   (28, 179, 104, 255),
    "observer": (113, 179, 190, 255),
    "load":     (28, 264, 104, 341),
    "paint":    (113, 264, 190, 341),
    "int":      (28, 349, 104, 426),
}
BOTTOM_BTNS = {
    "toggle": (28, 526, 105, 545),
    "adjust": (113, 526, 190, 545),
}
PB_BTNS = {
    "pause": (405, 451, 447, 494),
    "stop":  (459, 451, 501, 494),
    "ff":    (512, 451, 554, 494),
}
STATUS_POS = (218, 452)

# Exact sampled palette
COL_BAR = "#a6a6a6"
COL_BAR_BTN = "#b4b4b4"
COL_DASH = "#d6d6d6"
COL_DITHER_A = "#747474"
COL_DITHER_B = "#868686"
COL_PANEL = "#afb1b0"
COL_TILE = "#bcbebd"
COL_TILE_ACTIVE = "#99ff99"
COL_MENU_BG = "#c4c4c4"
COL_MENU_HOVER = "#99ff99"
COL_TEXT = "#111111"

# Fitted 3D camera & scene constants (same 1.25 checker tile size for floor & INT_MENU)
FOCAL = 435.0
PP_X, PP_Y = 263.0, 161.5
CAM_HOME = (0.0, 1.0, 0.0)
PAD_TILE = 1.25
PAD_N = 6
PAD_X0, PAD_Z0 = -3.75, 3.75  # exact integer multiples of PAD_TILE (aligns 1:1 with INT_MENU)
COL_PAD_LIGHT = "#5a5a5a"
COL_PAD_DARK = "#191919"
COL_CONE = "#a91403"

PAINT_COLORS = [
    ("Red", COL_CONE), ("Yellow", "#e0c818"), ("Blue", "#1c48d8"),
    ("Purple", "#8420b8"), ("Orange", "#e06414"), ("Green", "#1c8c2c"),
    ("Black", "#1c1c1c"), ("White", "#eaeaea"), ("Gray", "#888888"),
    ("Brown", "#6b3e1e"), ("None", None),
]


# ---------------------------------------------------------------------------
# 3D Math & Meshes
# ---------------------------------------------------------------------------
def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_norm(v):
    l = math.sqrt(v_dot(v, v))
    return (0.0, 1.0, 0.0) if l < 1e-9 else (v[0] / l, v[1] / l, v[2] / l)


def shade_hex(h, k):
    r, g, b = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * k))) for c in (r, g, b))


class Mesh:
    def __init__(self, name, verts, faces, pos, color=None, lit=True):
        self.name = name
        self.verts = [list(v) for v in verts]
        self.rest_verts = [list(v) for v in verts]
        self.faces = faces
        self.pos = list(pos)
        self.rot_y = 0.0
        self.color = color
        self.lit = lit
        self.paint_mode = "Fill"
        self.outline = None
        # Stationary vertex-deforming autonomous AI state
        self.ai_enabled = False
        self.ai_state = "bend_cam"  # 'bend_cam' | 'contract' | 'twist_pulse' | 'reach'
        self.ai_timer = 2.0
        self.ai_phase = random.uniform(0.0, 6.28)
        self.ai_dir = [0.0, 0.0]
        self.ai_reach = [0.0, 0.0]
        self.ai_bend_x = 0.0
        self.ai_bend_z = 0.0
        self.ai_contract = 0.0
        self.ai_twist = 0.0
        self.ai_ripple = 0.0

    def world(self):
        c, s = math.cos(self.rot_y), math.sin(self.rot_y)
        px, py, pz = self.pos
        return [(x * c - z * s + px, y + py, x * s + z * c + pz) for x, y, z in self.verts]

    def reset_vertices(self):
        self.verts = [list(v) for v in self.rest_verts]
        self.ai_bend_x = self.ai_bend_z = self.ai_contract = self.ai_twist = self.ai_ripple = 0.0

    def to_dict(self):
        return {
            "format": "gris_object_v1",
            "name": self.name,
            "verts": [list(v) for v in self.verts],
            "rest_verts": [list(v) for v in self.rest_verts],
            "faces": [[list(idx), parity, part] for idx, parity, part in self.faces],
            "pos": list(self.pos),
            "rot_y": float(self.rot_y),
            "color": self.color,
            "lit": bool(self.lit),
            "paint_mode": self.paint_mode,
            "outline": self.outline,
            "ai_enabled": bool(self.ai_enabled),
        }

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict) or "verts" not in d or "faces" not in d:
            raise ValueError("Invalid object data: missing 'verts' or 'faces'.")
        raw_verts = d["verts"]
        if not isinstance(raw_verts, list) or not raw_verts:
            raise ValueError("Object has no vertices.")
        verts = [(float(v[0]), float(v[1]), float(v[2])) for v in raw_verts]
        nv = len(verts)
        faces = []
        for f in d["faces"]:
            idxs = tuple(int(i) for i in f[0])
            if len(idxs) >= 3 and all(0 <= i < nv for i in idxs):
                faces.append((idxs, int(f[1]), f[2] if len(f) > 2 else "body"))
        if not faces:
            raise ValueError("Object has no valid faces.")
        pos_raw = d.get("pos", (0.0, 0.0, 7.0))
        pos = (float(pos_raw[0]), float(pos_raw[1]), float(pos_raw[2]))
        m = cls(
            str(d.get("name", "Object")),
            verts,
            faces,
            pos=pos,
            color=d.get("color", None),
            lit=bool(d.get("lit", True)),
        )
        if "rest_verts" in d and isinstance(d["rest_verts"], list) and len(d["rest_verts"]) == nv:
            m.rest_verts = [[float(v[0]), float(v[1]), float(v[2])] for v in d["rest_verts"]]
        m.rot_y = float(d.get("rot_y", 0.0))
        m.paint_mode = d.get("paint_mode", "Fill")
        if m.paint_mode not in ("Fill", "Draw", "Outline"):
            m.paint_mode = "Fill"
        m.outline = d.get("outline", None)
        m.ai_enabled = bool(d.get("ai_enabled", False))
        return m

    def step_ai(self, dt, cam_pos):
        """Stationary AI that organically moves and deforms the mesh's own vertices."""
        if not self.ai_enabled or not self.rest_verts:
            return False
        self.ai_phase += dt
        self.ai_timer -= dt

        if self.ai_timer <= 0.0:
            roll = random.random()
            if roll < 0.34:
                self.ai_state = "bend_cam"
                self.ai_timer = random.uniform(2.0, 4.0)
            elif roll < 0.62:
                self.ai_state = "contract"
                self.ai_timer = random.uniform(2.0, 3.6)
            elif roll < 0.84:
                self.ai_state = "twist_pulse"
                self.ai_timer = random.uniform(2.2, 4.0)
            else:
                self.ai_state = "reach"
                self.ai_timer = random.uniform(1.4, 2.8)
                ang = random.uniform(0.0, 2.0 * math.pi)
                amp = random.uniform(0.22, 0.42)
                self.ai_reach = [math.cos(ang) * amp, math.sin(ang) * amp]

        # Direction from object toward camera in local XZ space
        dx = cam_pos[0] - self.pos[0]
        dz = cam_pos[2] - self.pos[2]
        d = math.hypot(dx, dz) or 1.0
        c, s = math.cos(-self.rot_y), math.sin(-self.rot_y)
        cam_lx = (dx * c - dz * s) / d
        cam_lz = (dx * s + dz * c) / d

        t_bx, t_bz, t_con, t_tw, t_rip = 0.0, 0.0, 0.0, 0.0, 0.025
        if self.ai_state == "bend_cam":
            sway = 0.24 + 0.10 * math.sin(self.ai_phase * 2.1)
            t_bx = cam_lx * sway + math.sin(self.ai_phase * 1.4) * 0.06
            t_bz = cam_lz * sway + math.cos(self.ai_phase * 1.1) * 0.06
            t_con = 0.06 * math.sin(self.ai_phase * 2.6)
            t_rip = 0.03
        elif self.ai_state == "contract":
            # Eerie slow contraction and expansion of vertices (like original gris.exe)
            t_con = 0.28 + 0.16 * math.sin(self.ai_phase * 1.9)
            t_bx = math.sin(self.ai_phase * 1.2) * 0.09
            t_bz = math.cos(self.ai_phase * 1.5) * 0.09
            t_rip = 0.055
        elif self.ai_state == "twist_pulse":
            t_tw = 0.75 * math.sin(self.ai_phase * 1.8)
            t_con = -0.10 * math.sin(self.ai_phase * 2.4)
            t_rip = 0.07
        else:  # reach
            t_bx, t_bz = self.ai_reach[0], self.ai_reach[1]
            t_con = -0.12
            t_rip = 0.035

        rate = min(1.0, 4.2 * dt)
        self.ai_bend_x += (t_bx - self.ai_bend_x) * rate
        self.ai_bend_z += (t_bz - self.ai_bend_z) * rate
        self.ai_contract += (t_con - self.ai_contract) * rate
        self.ai_twist += (t_tw - self.ai_twist) * rate
        self.ai_ripple += (t_rip - self.ai_ripple) * rate

        ys = [v[1] for v in self.rest_verts]
        min_y, max_y = min(ys), max(ys)
        span_y = max(0.05, max_y - min_y)

        # Deform each vertex directly in self.verts (object stays planted!)
        for i, (rx, ry, rz) in enumerate(self.rest_verts):
            hf = max(0.0, (ry - min_y) / span_y)  # 0 at base, 1 at top
            bend = hf * hf
            # Twist angle proportional to height
            tw_ang = self.ai_twist * hf
            ct, st = math.cos(tw_ang), math.sin(tw_ang)
            tx = rx * ct - rz * st
            tz = rx * st + rz * ct

            # Per-vertex organic breathing & ripple wave
            wave = math.sin(self.ai_phase * 3.4 + i * 0.65 + hf * 3.0)
            rad_scale = (1.0 - self.ai_contract * (0.25 + 0.55 * hf)) + wave * self.ai_ripple * (0.4 + 0.6 * hf)
            y_scale = 1.0 - self.ai_contract * 0.45 + math.sin(self.ai_phase * 2.5 + hf * 2.0) * 0.035

            nx = tx * rad_scale + self.ai_bend_x * bend
            ny = min_y + (ry - min_y) * max(0.35, y_scale)
            nz = tz * rad_scale + self.ai_bend_z * bend
            # Keep base anchored on floor
            if ry <= 0.005:
                ny = ry
            self.verts[i][0] = nx
            self.verts[i][1] = ny
            self.verts[i][2] = nz
        return True


def make_cone(pos, radius, height, color=None, segs=36, name="Cone", lit=True):
    verts = [(math.cos(2 * math.pi * i / segs) * radius, 0.0,
              math.sin(2 * math.pi * i / segs) * radius) for i in range(segs)]
    apex = len(verts)
    verts.append((0.0, height, 0.0))
    base_c = len(verts)
    verts.append((0.0, 0.0, 0.0))
    faces = [((i, (i + 1) % segs, apex), i % 2, "body") for i in range(segs)]
    # Closed base cap so cone is solid from every angle
    faces += [((base_c, (i + 1) % segs, i), i % 2, "body") for i in range(segs)]
    return Mesh(name, verts, faces, pos, color, lit)


def make_scene_cone():
    return make_cone((0.47, 0.0, 7.30), 0.415, 0.725, "#c61a06", lit=True)


def make_cube(pos, size=0.64, color=None, name="Cube"):
    verts, faces = [], []

    def grid(o, u, v, n=2):
        base = len(verts)
        for j in range(n + 1):
            for i in range(n + 1):
                verts.append(tuple(o[k] + u[k] * i / n + v[k] * j / n for k in range(3)))
        for j in range(n):
            for i in range(n):
                a = base + j * (n + 1) + i
                faces.append(((a, a + 1, a + n + 2, a + n + 1), (i + j) % 2, "body"))

    h = size / 2
    grid((-h, 0, -h), (size, 0, 0), (0, size, 0))
    grid((h, 0, h), (-size, 0, 0), (0, size, 0))
    grid((-h, 0, h), (0, 0, -size), (0, size, 0))
    grid((h, 0, -h), (0, 0, size), (0, size, 0))
    grid((-h, size, -h), (size, 0, 0), (0, 0, size))
    grid((-h, 0, h), (size, 0, 0), (0, 0, -size))  # closed bottom cap
    return Mesh(name, verts, faces, pos, color)


def make_sphere(pos, rx=0.4, ry=0.4, rz=0.4, color=None, name="Sphere", rings=9, segs=16):
    verts, faces = [], []
    for r in range(rings + 1):
        phi = math.pi * r / rings
        for s in range(segs):
            t = 2 * math.pi * s / segs
            verts.append((rx * math.sin(phi) * math.cos(t), ry * (1 - math.cos(phi)),
                          rz * math.sin(phi) * math.sin(t)))
    for r in range(rings):
        for s in range(segs):
            a, b = r * segs + s, r * segs + (s + 1) % segs
            faces.append(((a, b, b + segs, a + segs), (r + s) % 2, "body"))
    return Mesh(name, verts, faces, pos, color)


def make_flat(kind, pos, color=None):
    if kind == "Square":
        h = 0.42
        return Mesh(kind, [(-h, 0, -h), (h, 0, -h), (h, 0, h), (-h, 0, h)],
                    [((0, 1, 2, 3), 0, "body")], pos, color)
    if kind == "Triangle":
        return Mesh(kind, [(-0.46, 0, -0.35), (0.46, 0, -0.35), (0, 0, 0.45)],
                    [((0, 1, 2), 0, "body")], pos, color)
    if kind == "Circle":
        n = 20
        v = [(0, 0, 0)] + [(math.cos(2 * math.pi * i / n) * 0.44, 0, math.sin(2 * math.pi * i / n) * 0.44)
                           for i in range(n)]
        return Mesh(kind, v, [((0, i + 1, (i + 1) % n + 1), i % 2, "body") for i in range(n)], pos, color)
    return make_sphere(pos, 0.28, 0.58, 0.28, color, "Oval")


def parse_obj(path):
    verts, faces = [], []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == "v" and len(p) >= 4:
                try:
                    verts.append((float(p[1]), float(p[2]), float(p[3])))
                except ValueError:
                    continue
            elif p[0] == "f" and len(p) >= 4:
                resolved = []
                for tok in p[1:]:
                    head = tok.split("/")[0]
                    if not head:
                        continue
                    try:
                        vi = int(head)
                    except ValueError:
                        continue
                    idx = vi - 1 if vi > 0 else len(verts) + vi
                    resolved.append(idx)
                if len(resolved) >= 3 and all(0 <= i < len(verts) for i in resolved):
                    faces.append((tuple(resolved), len(faces) % 2, "body"))
    if not verts or not faces:
        raise ValueError("No valid vertices or faces found in OBJ file.")
    mn = min(v[1] for v in verts)
    cx = sum(v[0] for v in verts) / len(verts)
    cz = sum(v[2] for v in verts) / len(verts)
    span = max(max(v[i] for v in verts) - min(v[i] for v in verts) for i in range(3)) or 1.0
    verts = [((v[0] - cx) / span, (v[1] - mn) / span, (v[2] - cz) / span) for v in verts]
    return Mesh(os.path.basename(path), verts, faces, (0.0, 0.0, 7.0))


def export_obj_file(mesh, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# gris.exe exported object: {mesh.name}\n")
        for x, y, z in mesh.verts:
            f.write(f"v {x:.6f} {y:.6f} {z:.6f}\n")
        for idxs, _par, _part in mesh.faces:
            f.write("f " + " ".join(str(i + 1) for i in idxs) + "\n")


def int_world_objects():
    return [
        make_cube((0.0, 0.0, 19.5), 1.15, None, "MissingCube"),
        make_sphere((-8.4, 0.0, 9.2), 0.52, 0.52, 0.52, "#58341c", "BrownSphere"),
        make_cone((-7.2, 0.0, 8.8), 0.32, 0.68, "#1c4ee0", name="BlueCone"),
        make_sphere((-6.2, 0.0, 9.5), 0.34, 0.72, 0.34, "#185c24", "GreenOval"),
    ]


# ---------------------------------------------------------------------------
# Camera & 3D Renderer
# ---------------------------------------------------------------------------
class Camera:
    def __init__(self):
        self.topdown = False
        self._saved_persp = None
        self.home()

    def home(self, int_mode=False):
        self.topdown = False
        if int_mode:
            self.pos, self.yaw, self.pitch = (0.0, 1.6, 1.0), 0.0, -0.03
        else:
            self.pos, self.yaw, self.pitch = CAM_HOME, 0.0, 0.0

    def enter_topdown(self, cx=0.0, cz=7.5, height=16.5):
        if not self.topdown:
            self._saved_persp = (tuple(self.pos), self.yaw, self.pitch)
        self.topdown = True
        self.pos = (cx, height, cz)

    def exit_topdown(self, int_mode=False):
        self.topdown = False
        if self._saved_persp is not None:
            self.pos, self.yaw, self.pitch = self._saved_persp
        else:
            self.home(int_mode)

    def pp(self):
        return (VP_W * 0.5, VP_H * 0.5) if self.topdown else (PP_X, PP_Y)

    def basis(self):
        if self.topdown:
            return (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        fwd = (math.sin(self.yaw) * cp, sp, math.cos(self.yaw) * cp)
        right = v_norm(v_cross((0.0, 1.0, 0.0), fwd))
        up = v_cross(fwd, right)
        return fwd, right, up

    def project(self, p, basis, scale=1.0):
        fwd, right, up = basis
        d = v_sub(p, self.pos)
        z = v_dot(d, fwd)
        if z <= 0.05:
            return None
        ppx, ppy = self.pp()
        return (
            (ppx + FOCAL * v_dot(d, right) / z) * scale,
            (ppy - FOCAL * v_dot(d, up) / z) * scale,
            z,
        )

    def orbit(self, dyaw, dpitch, dist=7.3):
        if self.topdown:
            self.pan(-dyaw * 2.2, dpitch * 2.2)
            return
        fwd, _, _ = self.basis()
        target = v_add(self.pos, v_mul(fwd, dist))
        self.yaw += dyaw
        self.pitch = max(-1.4, min(1.0, self.pitch + dpitch))
        fwd, _, _ = self.basis()
        self.pos = v_sub(target, v_mul(fwd, dist))

    def pan(self, dx, dy):
        _, right, up = self.basis()
        self.pos = v_add(self.pos, v_add(v_mul(right, dx), v_mul(up, dy)))

    def dolly(self, d):
        if self.topdown:
            self.pos = (self.pos[0], max(2.2, min(42.0, self.pos[1] - d * 2.0)), self.pos[2])
            return
        fwd, _, _ = self.basis()
        self.pos = v_add(self.pos, v_mul(fwd, d))

    def unproject_floor(self, sx, sy, scale=1.0, y_plane=0.008, max_dist=55.0):
        """Intersect viewport pixel (sx, sy) ray with horizontal plane y = y_plane."""
        ppx, ppy = self.pp()
        rx = (sx / scale - ppx) / FOCAL
        ry = (ppy - sy / scale) / FOCAL
        fwd, right, up = self.basis()
        d = v_add(fwd, v_add(v_mul(right, rx), v_mul(up, ry)))
        if abs(d[1]) < 1e-6:
            return None
        t = (y_plane - self.pos[1]) / d[1]
        if t <= 0.05 or t > max_dist:
            return None
        return (self.pos[0] + t * d[0], y_plane, self.pos[2] + t * d[2])


def clip_poly_near(cam_pts, z_near=0.08):
    """Sutherland-Hodgman clip a 3D camera-space polygon against z >= z_near."""
    if not cam_pts:
        return []
    out = []
    n = len(cam_pts)
    for i in range(n):
        a = cam_pts[i]
        b = cam_pts[(i + 1) % n]
        a_in = a[2] >= z_near
        b_in = b[2] >= z_near
        if a_in:
            out.append(a)
        if a_in != b_in:
            t = (z_near - a[2]) / (b[2] - a[2])
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), z_near))
    return out


def project_clipped_poly(cam, world_pts, basis, scale=1.0, z_near=0.08):
    """Transform world polygon to camera space, clip against near plane, and project."""
    fwd, right, up = basis
    cam_pts = []
    for p in world_pts:
        d = v_sub(p, cam.pos)
        cam_pts.append((v_dot(d, right), v_dot(d, up), v_dot(d, fwd)))
    clipped = clip_poly_near(cam_pts, z_near)
    if len(clipped) < 3:
        return None, 0.0
    coords = []
    z_sum = 0.0
    ppx, ppy = cam.pp()
    for cx, cy, cz in clipped:
        coords.append((ppx + FOCAL * cx / cz) * scale)
        coords.append((ppy - FOCAL * cy / cz) * scale)
        z_sum += cz
    return coords, z_sum / len(clipped)


def scene_polygons(cam, objects, scale=1.0, show_pad=True, wire=False,
                   int_mode=False, extra=(), floor_strokes=()):
    basis = cam.basis()
    polys = []  # (layer, avg_z, coords, fill, outline); higher layer/avg_z drawn first (farther)
    proj_verts = []
    vp_w, vp_h = VP_W * scale, VP_H * scale
    cam_above = cam.pos[1] >= 0.0

    if int_mode:
        if not cam.topdown:
            fwd = basis[0]
            hp = cam.project(v_add(cam.pos, (fwd[0] * 1e4, 0.0, fwd[2] * 1e4)), basis, scale)
            hy = max(0, min(vp_h, hp[1])) if hp else vp_h / 2
            if cam_above:
                polys.append((30, 1e9, [0, hy, vp_w, hy, vp_w, vp_h, 0, vp_h], "#9a9a9a", "#9a9a9a"))
            else:
                polys.append((30, 1e9, [0, 0, vp_w, 0, vp_w, hy, 0, hy], "#9a9a9a", "#9a9a9a"))
        t = PAD_TILE
        gx, gz = int(round(cam.pos[0] / t)), int(round(cam.pos[2] / t))
        z_lo, z_hi = (-16, 17) if cam.topdown else (-14, 26)
        for dz in range(z_lo, z_hi):
            for dx in range(-18, 18):
                x0, z0 = (gx + dx) * t, (gz + dz) * t
                wpts = [(x0 + a, -0.01, z0 + b) for a, b in ((0, 0), (t, 0), (t, t), (0, t))]
                coords, avg_z = project_clipped_poly(cam, wpts, basis, scale)
                if not coords:
                    continue
                xs = coords[0::2]
                if max(xs) < -20 or min(xs) > vp_w + 20:
                    continue
                fog = min(1.0, max(0.0, (avg_z - 8.0) / 24.0))
                v = int((232 if (gx + dx + gz + dz) % 2 == 0 else 16) * (1 - fog) + 154 * fog)
                col = "#%02x%02x%02x" % (v, v, v)
                polys.append((20 if cam_above else 15, avg_z, coords, col, col))
        for cx, cz, w, d in ((0.0, 19.5, 2.6, 2.2), (-7.3, 9.2, 3.2, 2.4)):
            wpts = [(cx + a, 0.0, cz + b) for a, b in ((-w, -d), (w, -d), (w, d), (-w, d))]
            coords, avg_z = project_clipped_poly(cam, wpts, basis, scale)
            if coords:
                polys.append((15 if cam_above else 12, avg_z, coords, "#6e6e6e", "#8c8c8c"))

    if show_pad:
        pad_layer = 10
        for r in range(PAD_N):
            z0 = PAD_Z0 + r * PAD_TILE
            z1 = z0 + PAD_TILE
            for c in range(PAD_N):
                x0 = PAD_X0 + c * PAD_TILE
                x1 = x0 + PAD_TILE
                wpts = [(x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1)]
                coords, avg_z = project_clipped_poly(cam, wpts, basis, scale)
                if not coords:
                    continue
                dark = (c + r) % 2 == 0
                if wire:
                    polys.append((pad_layer, avg_z, coords, "", "#555555"))
                else:
                    col = COL_PAD_DARK if dark else COL_PAD_LIGHT
                    polys.append((pad_layer, avg_z, coords, col, col))

    # Painted 3D brush strokes on the checkerboard plane (y = 0.008)
    if floor_strokes:
        st_layer = 5 if cam_above else 24
        for st in floor_strokes:
            pts = st["pts"]
            col = st["color"]
            hw = st["width"] * 0.5
            # End/joint round-ish octagon caps + ribbon segments
            for i in range(len(pts)):
                px, py, pz = pts[i]
                cap = [(px + math.cos(k * math.pi / 4) * hw, py,
                        pz + math.sin(k * math.pi / 4) * hw) for k in range(8)]
                coords, avg_z = project_clipped_poly(cam, cap, basis, scale)
                if coords:
                    polys.append((st_layer, avg_z, coords, col, col))
                if i + 1 < len(pts):
                    nx, ny, nz = pts[i + 1]
                    dx, dz = nx - px, nz - pz
                    ln = math.hypot(dx, dz)
                    if ln > 1e-4:
                        ox, oz = -dz / ln * hw, dx / ln * hw
                        quad = [
                            (px + ox, py, pz + oz), (px - ox, py, pz - oz),
                            (nx - ox, ny, nz - oz), (nx + ox, ny, nz + oz),
                        ]
                        qcoords, qz = project_clipped_poly(cam, quad, basis, scale)
                        if qcoords:
                            polys.append((st_layer, qz, qcoords, col, col))

    light = v_norm((-0.55, 0.65, -0.52))
    for oi, obj in enumerate(list(objects) + list(extra)):
        wv = obj.world()
        pv = [cam.project(v, basis, scale) for v in wv]
        if oi < len(objects):
            proj_verts += [(oi, vi, p[0], p[1]) for vi, p in enumerate(pv) if p]
        for idx, parity, _part in obj.faces:
            w_face = [wv[i] for i in idx]
            coords, avg_z = project_clipped_poly(cam, w_face, basis, scale)
            if not coords:
                continue
            avg_y = sum(p[1] for p in w_face) / len(w_face)
            if cam_above:
                layer = 0 if avg_y >= -0.001 else 12  # above/on floor -> in front; below -> behind floor
            else:
                layer = 0 if avg_y < -0.001 else 25   # strictly below floor -> in front; on/above -> occluded by floor!
            if obj.color is None:
                base = "#e600e6" if parity == 0 else "#181818"
            elif obj.paint_mode == "Draw" and parity:
                base = "#181818"
            else:
                base = obj.color
            k = 1.0
            if obj.lit:
                n = v_norm(v_cross(v_sub(w_face[1], w_face[0]), v_sub(w_face[2], w_face[0])))
                k = 0.62 + 0.38 * max(0.0, v_dot(n, light))
            fill = shade_hex(base, k)
            if wire:
                fill, outline = "", "#e0e0e0"
            else:
                outline = obj.outline or fill
            polys.append((layer, avg_z, coords, fill, outline))

    polys.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [(c, f, o) for _l, _z, c, f, o in polys], proj_verts


# ---------------------------------------------------------------------------
# True Borderless macOS Helper (Tk 9 `-stylemask ()`)
# ---------------------------------------------------------------------------
def apply_borderless(root, borderless=True):
    if sys.platform == "darwin":
        try:
            mask = () if borderless else ("titled", "closable", "miniaturizable")
            root.tk.call("wm", "attributes", root._w, "-stylemask", mask)
            return True
        except tk.TclError:
            pass
    root.overrideredirect(borderless)
    return False


def inside(rect, x, y):
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


# Exact 1:1 top-left title bar icon geometry (shared by title bar + custom cursor)
TITLE_ICON_POLYS = (
    # Main black silhouette (left barb + thick diagonal shaft + arrowhead base)
    ("#121212", (
        (14.5, 1.5),   # top tip
        (25.2, 7.0),   # right arrowhead corner
        (21.8, 9.8),   # right shaft neck
        (29.2, 21.8),  # shaft bottom-right
        (27.0, 26.0),  # shaft butt-right
        (25.2, 25.6),  # shaft butt-left
        (18.0, 12.6),  # left shaft neck
        (15.6, 11.8),  # inner barb notch
        (11.5, 14.4),  # left barb tip
        (12.6, 6.8),   # upper-left leading edge
    )),
    # Upper-front shaded dark-gray arrowhead facet
    ("#484848", (
        (14.5, 1.8),
        (24.6, 6.9),
        (21.4, 9.1),
        (12.9, 7.8),
    )),
    # Subtle brighter gray top bevel along the leading edge of the tip
    ("#666666", (
        (14.6, 2.0),
        (20.8, 5.2),
        (16.2, 6.4),
        (13.5, 5.4),
    )),
)


def _pt_in_poly(x, y, poly):
    inside_flag = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside_flag = not inside_flag
        j = i
    return inside_flag


def build_icon_cursor():
    """Rasterize the 1:1 title bar icon into a crisp 2x Retina (64x64 @ 144 DPI) PNG-in-CUR file."""
    scale = 2  # 2x Retina backing pixels for 32x32 logical pt cursor
    w = h = 32 * scale
    # Shift icon so tip (14.5, 1.5) lands cleanly at logical hotspot (4, 1) -> pixel (8, 2)
    ox, oy = 10.5, 0.5
    hx, hy = 4, 1
    layers = [
        (tuple(int(col[k:k + 2], 16) for k in (1, 3, 5)),
         tuple(((px - ox) * scale, (py - oy) * scale) for px, py in pts))
        for col, pts in TITLE_ICON_POLYS
    ]

    # 4x4 supersampled rasterization at 64x64 (effective 256x256) for razor-crisp Retina edges
    ss = 4
    inv_n = 1.0 / (ss * ss)
    grid = [[(0, 0, 0, 0) for _ in range(w)] for _ in range(h)]
    for y in range(h):
        for x in range(w):
            sr = sg = sb = sa = 0
            for sy in range(ss):
                py = y + (sy + 0.5) / ss
                for sx in range(ss):
                    px = x + (sx + 0.5) / ss
                    hit = None
                    for rgb, poly in layers:
                        if _pt_in_poly(px, py, poly):
                            hit = rgb
                    if hit is not None:
                        sr += hit[0]
                        sg += hit[1]
                        sb += hit[2]
                        sa += 255
            if sa:
                cnt = sa / 255.0
                grid[y][x] = (
                    int(round(sr / cnt)),
                    int(round(sg / cnt)),
                    int(round(sb / cnt)),
                    int(round(sa * inv_n)),
                )

    # Hairline 1-device-pixel (0.5pt) #9c9c9c rim behind silhouette:
    # invisible on #a6a6a6 chrome, razor-sharp outline over #000000 3D viewport
    rim_rgb = (156, 156, 156)
    rim_a = 190
    out = [row[:] for row in grid]
    for y in range(h):
        for x in range(w):
            r, g, b, a = grid[y][x]
            if a >= 250:
                continue
            has_nb = False
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and grid[ny][nx][3] >= 140:
                    has_nb = True
                    break
            if has_nb:
                fa = a / 255.0
                ba = (rim_a / 255.0) * (1.0 - fa)
                oa = fa + ba
                if oa > 0:
                    out[y][x] = (
                        int(round((r * fa + rim_rgb[0] * ba) / oa)),
                        int(round((g * fa + rim_rgb[1] * ba) / oa)),
                        int(round((b * fa + rim_rgb[2] * ba) / oa)),
                        int(round(oa * 255.0)),
                    )

    # Encode 64x64 RGBA PNG with pHYs = 144 DPI (5669 px/m) so macOS renders at 32x32pt @ 2x Retina
    def _png_chunk(tag, body):
        return (struct.pack(">I", len(body)) + tag + body
                + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF))

    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(out[y][x])
    png_data = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + _png_chunk(b"pHYs", struct.pack(">IIB", 5669, 5669, 1))
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _png_chunk(b"IEND", b"")
    )

    icondir = struct.pack("<HHH", 0, 2, 1)
    entry = struct.pack("<BBBBHHII", w, h, 0, 0, hx, hy, len(png_data), 22)
    cur_data = icondir + entry + png_data

    fd, path = tempfile.mkstemp(prefix="gris_cursor_", suffix=".cur")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(cur_data)
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise

    def _cleanup(p=path):
        try:
            os.unlink(p)
        except OSError:
            pass

    atexit.register(_cleanup)
    return path


def build_app_icon_png(size=128):
    """Build a crisp retro gris.exe Dock / Taskbar icon PNG from TITLE_ICON_POLYS."""
    w = h = size
    # Map icon bbox (x: 11.5..29.2, y: 1.5..26.0) centered cleanly inside a 128x128 retro tile
    pad = size * 0.16
    scale = (size - 2 * pad) / 24.5
    cx_src, cy_src = 20.35, 13.75
    cx_dst, cy_dst = size * 0.50, size * 0.51
    layers = [
        (tuple(int(col[k:k + 2], 16) for k in (1, 3, 5)),
         tuple(((px - cx_src) * scale + cx_dst, (py - cy_src) * scale + cy_dst) for px, py in pts))
        for col, pts in TITLE_ICON_POLYS
    ]

    # Rounded retro icon tile (matches gris.exe chrome palette)
    margin = int(round(size * 0.05))
    rad = size * 0.14
    x0, y0, x1, y1 = margin, margin, size - margin - 1, size - margin - 1
    bevel = max(2, int(round(size * 0.025)))

    def _in_rrect(x, y, rx0, ry0, rx1, ry1, r):
        if x < rx0 or x > rx1 or y < ry0 or y > ry1:
            return False
        dx = max(rx0 + r - x, 0.0, x - (rx1 - r))
        dy = max(ry0 + r - y, 0.0, y - (ry1 - r))
        return dx * dx + dy * dy <= r * r

    ss = 2
    inv_n = 1.0 / (ss * ss)
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            sr = sg = sb = sa = 0
            for sy in range(ss):
                py = y + (sy + 0.5) / ss
                for sx in range(ss):
                    px = x + (sx + 0.5) / ss
                    if not _in_rrect(px, py, x0, y0, x1, y1, rad):
                        continue
                    # Outer dark border
                    if not _in_rrect(px, py, x0 + 2, y0 + 2, x1 - 2, y1 - 2, max(1.0, rad - 2)):
                        col = (74, 74, 74)
                    # Subtle top/left highlight bevel & bottom/right shadow bevel
                    elif px < x0 + 2 + bevel or py < y0 + 2 + bevel:
                        col = (214, 215, 214)
                    elif px > x1 - 2 - bevel or py > y1 - 2 - bevel:
                        col = (128, 128, 128)
                    else:
                        col = (182, 183, 182)
                    # Foreground gris.exe arrow/hammer icon
                    for rgb, poly in layers:
                        if _pt_in_poly(px, py, poly):
                            col = rgb
                    sr += col[0]
                    sg += col[1]
                    sb += col[2]
                    sa += 255
            if sa:
                cnt = sa / 255.0
                raw.extend((
                    int(round(sr / cnt)),
                    int(round(sg / cnt)),
                    int(round(sb / cnt)),
                    int(round(sa * inv_n)),
                ))
            else:
                raw.extend((0, 0, 0, 0))

    def _chunk(tag, body):
        return (struct.pack(">I", len(body)) + tag + body
                + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF))

    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------------------
# Application — 100% From-Scratch Crisp Retina Vector UI
# ---------------------------------------------------------------------------
class GrisApp:
    def __init__(self, root, scale=DEFAULT_SCALE):
        self.root = root
        self.scale = scale
        self.scene_name = "scene_test_1.dme"
        self.use_native_bar = False
        self.is_shaded = False
        self._minimizing = False

        root.title(f"gris.exe - {self.scene_name}")
        root.configure(bg=COL_BAR)
        root.resizable(False, False)

        self._cursor = ""
        try:
            cur_path = build_icon_cursor()
            cur_spec = f"@{cur_path}"
            root.configure(cursor=cur_spec)
            self._cursor = cur_spec
        except (tk.TclError, OSError):
            self._cursor = ""

        # Dock / Taskbar / Alt-Tab app icon (applied after geometry so macOS does not lock 200x200)
        self._app_icon = None
        try:
            png_bytes = build_app_icon_png(128)
            self._app_icon = tk.PhotoImage(data=base64.b64encode(png_bytes).decode("ascii"))
        except tk.TclError:
            self._app_icon = None

        fam = set(tkfont.families(root))
        self.ui_font = next((f for f in ("Century Gothic", "Avenir Next", "Avenir", "Futura", "Helvetica")
                             if f in fam), "Helvetica")

        self.cam = Camera()
        self.objects = [make_scene_cone()]
        self.extra = int_world_objects()
        self.selected = 0
        self.show_pad = True
        self.wire = False
        self.show_icons = True
        self.show_labels = True
        self.compact_tiles = False
        self.tool = None
        self.int_mode = False
        self.int_modal = None
        self.info_modal = None
        self._cursor_dirty = False
        self._int_after_id = None
        self._int_transitioning = False
        self.autopan = False
        self.playing = False
        self.play_speed = 1
        self.paused = False
        self.timeline_t = 0.0
        self._pb_snapshot = {}
        self.floor_strokes = []
        self.brush_color = "#288c1e"  # default green brush (matches top-down reference)
        self.brush_width = 0.24
        self._active_stroke = None
        self.popups = []
        self._open_popup_tag = None
        self._drag = None
        self._vp_mode = None
        self._vp_last = None
        self._vp_down_pt = None
        self._vp_moved = False
        self._vert_drag = None
        self._proj_verts = []

        self._apply_geometry(center=True)
        apply_borderless(root, True)

        self._build()
        if self._app_icon is not None:
            try:
                root.iconphoto(True, self._app_icon)
            except tk.TclError:
                pass
        self._apply_geometry(center=True)
        self.render()
        root.after(10, self._ensure_borderless)
        self._tick()

    def _s(self, v):
        return v * self.scale

    def _si(self, v):
        return int(round(v * self.scale))

    def _font(self, pt, *styles):
        sz = max(7, int(round(pt * self.scale)))
        st = " ".join(x for x in styles if x and x != "normal")
        return (self.ui_font, sz, st) if st else (self.ui_font, sz)

    def _apply_geometry(self, center=False):
        w = self._si(BASE_W)
        h = self._si(TITLE_H if self.is_shaded else BASE_H)
        if center:
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            x, y = max(20, (sw - w) // 2), max(30, (sh - h) // 2)
        else:
            x, y = self.root.winfo_x(), self.root.winfo_y()
        self.root.minsize(w, h)
        self.root.maxsize(w, h)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _ensure_borderless(self):
        if not self.use_native_bar and not self._minimizing:
            apply_borderless(self.root, True)

    def _apply_cursor_tree(self, widget):
        """Recursively apply the custom Retina cursor to widget and all descendants."""
        if not self._cursor:
            return
        try:
            widget.configure(cursor=self._cursor)
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._apply_cursor_tree(child)

    def _force_cursor(self, _e=None, force=False):
        """Re-push our custom cursor only after focus loss or native dialogs (zero flicker)."""
        if not self._cursor:
            return
        if not force and not self._cursor_dirty:
            return
        self._cursor_dirty = False
        try:
            self.root.configure(cursor="")
            self.root.configure(cursor=self._cursor)
        except tk.TclError:
            pass

    def _make_dither_tile(self):
        cell = max(4, self._si(4))
        size = cell * 16
        img = tk.PhotoImage(width=size, height=size)
        ra = " ".join(COL_DITHER_A if (x // cell) % 2 == 0 else COL_DITHER_B for x in range(size))
        rb = " ".join(COL_DITHER_B if (x // cell) % 2 == 0 else COL_DITHER_A for x in range(size))
        img.put(" ".join("{" + (ra if (y // cell) % 2 == 0 else rb) + "}" for y in range(size)))
        return img, size

    def _draw_shadow_box(self, c, x0, y0, x1, y1, fill, tags=()):
        s = self._s
        # 3-step feathered drop shadow matching the reference
        for off, col in ((4, "#6a6a6a"), (3, "#606060"), (2, "#545454")):
            c.create_rectangle(s(x0 + off), s(y0 + off), s(x1 + off), s(y1 + off),
                               fill=col, outline="", tags=tags)
        c.create_rectangle(s(x0), s(y0), s(x1), s(y1), fill=fill, outline="", tags=tags)

    def _build(self):
        for w in list(self.root.winfo_children()):
            w.destroy()
        self.popups = []
        self.int_modal = None
        self.info_modal = None

        win_w, win_h = self._si(BASE_W), self._si(BASE_H)
        c = self.cv = tk.Canvas(self.root, width=win_w, height=win_h, highlightthickness=0, bd=0,
                                bg=COL_BAR, cursor=self._cursor)
        c.place(x=0, y=0)

        # 1. Crisp 4x4 checkerboard dither workspace (inset 12px on sides/bottom)
        ws_x0, ws_y0, ws_x1, ws_y1 = self._si(12), self._si(56), self._si(758), self._si(564)
        self._dither_img, tsz = self._make_dither_tile()
        for ty in range(ws_y0, ws_y1, tsz):
            for tx in range(ws_x0, ws_x1, tsz):
                c.create_image(tx, ty, anchor="nw", image=self._dither_img)

        # Exact outer #a6a6a6 chrome frame
        c.create_rectangle(0, 0, win_w, ws_y0, fill=COL_BAR, outline="")
        c.create_rectangle(0, ws_y1, win_w, win_h, fill=COL_BAR, outline="")
        c.create_rectangle(0, 0, ws_x0, win_h, fill=COL_BAR, outline="")
        c.create_rectangle(ws_x1, 0, win_w, win_h, fill=COL_BAR, outline="")

        # 2. Title bar & Menu bar
        self._draw_title_and_menu(c)

        # 3. Left TOOLBOX panel & exact icons
        self._draw_toolbox(c)

        # 4. 3D Viewport bezel + Live Canvas
        self._draw_shadow_box(c, *VP_FRAME, fill=COL_PANEL, tags=("vp_frame",))
        self.vp = tk.Canvas(c, width=self._si(VP_W), height=self._si(VP_H),
                            bg="#000000", highlightthickness=0, bd=0, cursor=self._cursor)
        self.vp_item = c.create_window(self._si(VP_X), self._si(VP_Y), anchor="nw", window=self.vp)

        # 5. Playback bar
        self._draw_playback_bar(c)

        # 6. Dynamic status text
        c.create_text(
            self._s(STATUS_POS[0]), self._s(STATUS_POS[1]),
            anchor="nw", text="", fill=COL_TEXT, width=self._s(150),
            font=self._font(12), tags=("status",)
        )

        c.bind("<Button-1>", self._click)
        c.bind("<B1-Motion>", self._drag_move)
        c.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))
        c.bind("<Double-Button-1>", lambda e: self._shade() if (e.y / self.scale) < TITLE_H and (e.x / self.scale) < 670 else None)
        c.bind("<Motion>", self._hover)

        v = self.vp
        v.bind("<Button-1>", self._vp_down)
        v.bind("<B1-Motion>", self._vp_move)
        v.bind("<ButtonRelease-1>", self._vp_up)
        for b in ("2", "3"):
            v.bind(f"<Button-{b}>", self._vp_down_pan)
            v.bind(f"<B{b}-Motion>", self._vp_move)
            v.bind(f"<ButtonRelease-{b}>", self._vp_up)
        v.bind("<MouseWheel>", lambda e: self._zoom(0.35 if e.delta > 0 else -0.35))
        v.bind("<Button-4>", lambda e: self._zoom(0.35))
        v.bind("<Button-5>", lambda e: self._zoom(-0.35))

        r = self.root
        r.bind("<Map>", self._on_map)
        r.bind("<FocusOut>", lambda _e: setattr(self, "_cursor_dirty", True))
        r.bind("<FocusIn>", self._force_cursor)
        r.bind("<Escape>", lambda e: self._cancel())
        r.bind("<F5>", lambda e: self.add_ai())
        r.bind("<F6>", lambda e: self.remove_ai())
        r.bind("<F11>", lambda e: self.toggle_observer_view())
        r.bind("<Command-s>", lambda e: self.save_scene())
        r.bind("<Control-s>", lambda e: self.save_scene())
        r.bind("<Command-o>", lambda e: self.open_scene())
        r.bind("<Control-o>", lambda e: self.open_scene())
        r.bind("<Command-S>", lambda e: self.save_object())
        r.bind("<Control-S>", lambda e: self.save_object())
        for k in "aAbB":
            r.bind(f"<KeyPress-{k}>", lambda e, k=k.lower(): self._int_key(k))
        r.bind("<space>", lambda e: self._on_space())
        r.bind("<Return>", lambda e: self._close_info_dialog() if self.info_modal is not None else None)

    def _draw_title_and_menu(self, c):
        s = self._s
        # Exact 1:1 top-left angled 3D arrow/hammer icon traced from reference (x=11..29, y=1.5..26)
        for fill, pts in TITLE_ICON_POLYS:
            flat = []
            for px, py in pts:
                flat.extend((s(px), s(py)))
            c.create_polygon(*flat, fill=fill, outline="")

        title = "gris.exe" if self.int_mode else f"gris.exe - {self.scene_name}"
        c.create_text(s(31), s(14), anchor="w", text=title, fill=COL_TEXT,
                      font=self._font(14, "italic"), tags=("title_text",))

        # Flat light-gray < _ x buttons (matching reference)
        lbls = {"shade": "<", "min": "_", "close": "x"}
        for key, (x0, y0, x1, y1) in TITLE_BTNS.items():
            c.create_rectangle(s(x0), s(y0), s(x1), s(y1), fill=COL_BAR_BTN, outline="", tags=(f"tbtn_{key}",))
            wt = "bold" if key == "close" else "normal"
            ty = 13 if key == "close" else (10 if key == "min" else 14)
            c.create_text(s((x0 + x1) / 2), s(ty), text=lbls[key], fill=COL_TEXT, font=self._font(13, wt))

        # Dashed light-gray menu bar box
        dash = (max(4, self._si(6)), max(2, self._si(3)))
        c.create_rectangle(s(12), s(28), s(758), s(55), outline=COL_DASH, dash=dash)

        for name, (x0, y0, x1, y1) in MENUS.items():
            c.create_rectangle(s(x0), s(y0), s(x1), s(y1), fill="", outline="", tags=(f"mbg_{name}",))
            c.create_text(s((x0 + x1) / 2), s(42), text=name, fill=COL_TEXT, font=self._font(14))

    def _draw_toolbox(self, c):
        s = self._s
        self._draw_shadow_box(c, *TB_BOX, fill=COL_PANEL)
        # TOOLBOX header is left-shifted at x=94.5 (measured x=54..135)
        c.create_text(s(94.5), s(81), text="TOOLBOX", fill=COL_TEXT, font=self._font(14))

        labels = {
            "create": "CREATE\nOBJECT", "delete": "DELETE", "vertex": "EDIT VERTEX",
            "observer": "OBSERVER", "load": "LOAD OBJECT", "paint": "PAINT ATLAS", "int": "INT_MENU",
        }
        for key, (x0, y0, x1, y1) in TILES.items():
            bg = COL_TILE_ACTIVE if (self.tool == key or (key == "observer" and self.cam.topdown)) else COL_TILE
            c.create_rectangle(s(x0), s(y0), s(x1), s(y1), fill=bg, outline="", tags=(f"tbg_{key}",))
            # Subtle 1px raised bevel matching reference tiles
            if not self.compact_tiles:
                c.create_line(s(x0), s(y0), s(x1), s(y0), fill="#d4d6d5")
                c.create_line(s(x0), s(y0), s(x0), s(y1), fill="#d4d6d5")
                c.create_line(s(x0), s(y1), s(x1), s(y1), fill="#909292")
                c.create_line(s(x1), s(y0), s(x1), s(y1), fill="#909292")
            else:
                c.create_rectangle(s(x0), s(y0), s(x1), s(y1), outline="#787a7a")
            if self.show_icons:
                self._draw_icon(c, key)
            if self.show_labels:
                cx = (x0 + x1) / 2
                lbl = labels[key]
                if self.show_icons:
                    ly = y0 + (62 if "\n" in lbl else 68)
                    fsz = 8.6 if key in ("vertex", "load", "paint") else 9.5
                else:
                    # Centered cleanly inside tile when icons are removed
                    ly = (y0 + y1) / 2
                    fsz = 9.5 if key in ("vertex", "load", "paint") else 10.5
                c.create_text(s(cx), s(ly), text=lbl, fill=COL_TEXT, justify="center", font=self._font(fsz))

        for key, txt, fsz in (("toggle", "TOGGLE", 9.6), ("adjust", "ADJUST ICONS", 7.6)):
            x0, y0, x1, y1 = BOTTOM_BTNS[key]
            c.create_rectangle(s(x0), s(y0), s(x1), s(y1), fill=COL_TILE, outline="", tags=(f"bbg_{key}",))
            c.create_line(s(x0), s(y0), s(x1), s(y0), fill="#d4d6d5")
            c.create_line(s(x0), s(y0), s(x0), s(y1), fill="#d4d6d5")
            c.create_line(s(x0), s(y1), s(x1), s(y1), fill="#909292")
            c.create_line(s(x1), s(y0), s(x1), s(y1), fill="#909292")
            # Guarantee text fits cleanly inside button box with margin
            max_w = self._si(x1 - x0) - 6
            px_sz = max(6, int(round(fsz * self.scale)))
            while px_sz > 6 and tkfont.Font(family=self.ui_font, size=-px_sz).measure(txt) > max_w:
                px_sz -= 1
            c.create_text(s((x0 + x1) / 2), s((y0 + y1) / 2 + 0.5), text=txt,
                          fill=COL_TEXT, font=(self.ui_font, -px_sz))

    def _draw_icon(self, c, key):
        s = self._s
        if key == "create":
            # Exact isometric cube at (46..84, 95..137)
            c.create_polygon(s(65), s(95), s(84), s(103), s(65), s(112), s(46), s(103), fill="#f0f0f0", outline="")
            c.create_polygon(s(46), s(103), s(65), s(112), s(65), s(136), s(46), s(127), fill="#e0e0e0", outline="")
            c.create_polygon(s(65), s(112), s(84), s(103), s(84), s(127), s(65), s(136), fill="#4a4a4a", outline="")
        elif key == "delete":
            # Exact tapered crimson X at (134..170, 102..148)
            c.create_polygon(
                s(138), s(101), s(146), s(104), s(155), s(119), s(165), s(104), s(171), s(107),
                s(159), s(125), s(171), s(145), s(163), s(147), s(153), s(132), s(142), s(148),
                s(134), s(145), s(147), s(125),
                fill="#721422", outline=""
            )
        elif key == "vertex":
            # Exact 8 measured vertices of the tilted wireframe cube
            pts = [
                (66, 194),  # 0: top-most (pink diamond lens flare)
                (80, 202),  # 1: top-right
                (44, 205),  # 2: far-left
                (74, 210),  # 3: mid-right
                (58, 218),  # 4: center-left
                (87, 222),  # 5: far-right
                (53, 224),  # 6: bot-left
                (66, 235),  # 7: bot-most
            ]
            edges = [
                (0, 1), (0, 2), (0, 3),
                (1, 5), (2, 4), (2, 6),
                (3, 4), (3, 5), (4, 7),
                (5, 7), (6, 7), (1, 6),
            ]
            lw = max(1, self._si(1.2))
            for a, b in edges:
                c.create_line(s(pts[a][0]), s(pts[a][1]), s(pts[b][0]), s(pts[b][1]), fill="#181818", width=lw)
            for i, (px, py) in enumerate(pts):
                if i == 0:
                    # Pink 4-pointed diamond lens flare at top corner
                    fx, fy = s(px), s(py)
                    # Soft outer pink glow
                    c.create_oval(fx - s(7.5), fy - s(7.5), fx + s(7.5), fy + s(7.5), fill="#d8aeb8", outline="")
                    c.create_oval(fx - s(5.0), fy - s(5.0), fx + s(5.0), fy + s(5.0), fill="#ebb8c6", outline="")
                    # 4-pointed diamond star flare
                    c.create_polygon(
                        fx, fy - s(11.5),
                        fx + s(2.4), fy - s(2.4),
                        fx + s(10.5), fy,
                        fx + s(2.4), fy + s(2.4),
                        fx, fy + s(11.5),
                        fx - s(2.4), fy + s(2.4),
                        fx - s(10.5), fy,
                        fx - s(2.4), fy - s(2.4),
                        fill="#ff9eb8", outline=""
                    )
                    # Bright inner diamond core
                    c.create_polygon(
                        fx, fy - s(6.0),
                        fx + s(1.6), fy - s(1.6),
                        fx + s(5.5), fy,
                        fx + s(1.6), fy + s(1.6),
                        fx, fy + s(6.0),
                        fx - s(1.6), fy + s(1.6),
                        fx - s(5.5), fy,
                        fx - s(1.6), fy - s(1.6),
                        fill="#fff0f4", outline=""
                    )
                else:
                    r = s(2.7)
                    c.create_oval(s(px) - r, s(py) - r, s(px) + r, s(py) + r, fill="#111111", outline="")
        elif key == "observer":
            # 100% razor-sharp native Retina vector OBSERVER eye (zero raster blur, zero bumpy edge!)
            # Uses mathematically tangential inner ovals: center=(cx+d, cy), rx'=rx-d, ry'=ry*sqrt(1-d/rx)
            # Proven algebraically strictly inside the outer ellipse everywhere and tangent on the right!
            cx, cy = 152.5, 214.0
            rx, ry = 26.5, 15.0

            # Outer eyeball base in crisp dark-gray left shadow (#585858)
            c.create_oval(s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry), fill="#585858", outline="")

            # 14 smooth tangential Retina vector ovals shading from left shadow (#646464) to pure white (#ffffff)
            steps = 14
            for k in range(1, steps + 1):
                t = k / steps
                u = t * 0.175  # keeps top/bottom crisp white while leaving dark crescent strictly on left
                d = rx * u
                rx_k = rx - d
                ry_k = ry * math.sqrt(1.0 - u)
                v = int(92 + (255 - 92) * (t ** 0.72))
                col = f"#{v:02x}{v:02x}{v:02x}"
                c.create_oval(s(cx + d - rx_k), s(cy - ry_k),
                              s(cx + d + rx_k), s(cy + ry_k), fill=col, outline="")

            # Crisp Retina vector wide royal-blue iris (with subtle darker navy left rim)
            icx, icy = 152.0, 214.0
            irx, iry = 19.5, 12.1
            c.create_oval(s(icx - irx), s(icy - iry), s(icx + irx), s(icy + iry), fill="#19287e", outline="")
            for k in range(1, 5):
                t = k / 4.0
                u = t * 0.11
                d = irx * u
                rx_k = irx - d - 0.5
                ry_k = (iry - 0.4) * math.sqrt(1.0 - u)
                r_c = int(26 + t * 18)
                g_c = int(42 + t * 20)
                b_c = int(140 + t * 68)
                c.create_oval(s(icx + d - rx_k), s(icy - ry_k),
                              s(icx + d + rx_k), s(icy + ry_k),
                              fill=f"#{r_c:02x}{g_c:02x}{b_c:02x}", outline="")

            # Crisp Retina vector wide pure-black pupil
            c.create_oval(s(icx - 10.2), s(icy - 8.3), s(icx + 10.2), s(icy + 8.3), fill="#030303", outline="")
        elif key == "load":
            # Vertical white page (48..84, 274..324) with smooth cylindrical dark-gray left gradient
            x0, y0, x1, y1 = 48.0, 274.0, 84.0, 324.0
            c.create_rectangle(s(x0 + 3), s(y0 + 3), s(x1 + 2), s(y1 + 2), fill="#9a9a9a", outline="")
            c.create_rectangle(s(x0 + 10), s(y0), s(x1), s(y1), fill="#ffffff", outline="")
            steps = 12
            for i in range(steps):
                t = i / (steps - 1)
                v = int(76 + (255 - 76) * (t ** 0.75))
                col = f"#{v:02x}{v:02x}{v:02x}"
                sx = x0 + (11.0 * i) / steps
                sx2 = x0 + (11.0 * (i + 1)) / steps + 0.5
                top_drop = (1.0 - t) * 4.5
                c.create_rectangle(s(sx), s(y0 + top_drop), s(sx2), s(y1), fill=col, outline="")
        elif key == "paint":
            # Polished angled paintbrush / stamp at (130..173, 274..324)
            # Subtle drop shadow underneath
            c.create_polygon(
                s(139), s(294), s(169), s(308), s(167), s(320), s(162), s(325),
                s(136), s(311), s(134), s(301),
                fill="#969898", outline=""
            )
            # Handle (shaded gray shaft pointing up-right)
            c.create_polygon(
                s(155), s(274), s(169), s(280), s(164), s(293), s(150), s(287),
                fill="#767878", outline="#585a5a"
            )
            # Lighter left highlight strip along handle
            c.create_polygon(
                s(155), s(274), s(160), s(276), s(155), s(289), s(150), s(287),
                fill="#8e9090", outline=""
            )
            # Metallic ferrule collar
            c.create_polygon(
                s(141), s(285), s(171), s(299), s(167), s(305), s(137), s(291),
                fill="#a0a2a2", outline="#5c5e5e"
            )
            c.create_line(s(141), s(287), s(170), s(300), fill="#c4c6c6", width=max(1, self._si(1.3)))
            # Rich dark-plum/magenta bristle head with rounded curve & shading
            c.create_polygon(
                s(137), s(291), s(167), s(305), s(166), s(315), s(163), s(322),
                s(159), s(323), s(136), s(310), s(132), s(303), s(133), s(296),
                fill="#6d184c", outline="#4a0e32"
            )
            # Upper-left magenta specular contour on bristles
            c.create_polygon(
                s(137), s(292), s(166), s(306), s(164), s(310), s(135), s(296),
                fill="#882860", outline=""
            )
            # Darker underside shadow lip on bottom of bristles
            c.create_line(s(135), s(309), s(160), s(322), fill="#4a0d32", width=max(1, self._si(2.0)))
        elif key == "int":
            # Exact alternating concentric 4-quadrant target orb:
            #   Outer ring:   TL magenta, TR charcoal, BL charcoal, BR magenta
            #   Inner circle: TL charcoal, TR magenta, BL magenta, BR charcoal
            cx, cy = 66.0, 382.0
            ro, ri = s(21.5), s(15.2)
            cxs, cys = s(cx), s(cy)
            mag = "#e604ec"
            blk = "#222222"
            # Subtle drop shadow
            c.create_oval(cxs - ro + s(1.5), cys - ro + s(2.5),
                          cxs + ro + s(1.5), cys + ro + s(2.5), fill="#949696", outline="")
            # Outer ring quadrants (alternating!)
            c.create_arc(cxs - ro, cys - ro, cxs + ro, cys + ro, start=90,  extent=90, fill=mag, outline="")
            c.create_arc(cxs - ro, cys - ro, cxs + ro, cys + ro, start=0,   extent=90, fill=blk, outline="")
            c.create_arc(cxs - ro, cys - ro, cxs + ro, cys + ro, start=180, extent=90, fill=blk, outline="")
            c.create_arc(cxs - ro, cys - ro, cxs + ro, cys + ro, start=270, extent=90, fill=mag, outline="")
            # Inner circle quadrants (inverted!)
            c.create_arc(cxs - ri, cys - ri, cxs + ri, cys + ri, start=90,  extent=90, fill=blk, outline="")
            c.create_arc(cxs - ri, cys - ri, cxs + ri, cys + ri, start=0,   extent=90, fill=mag, outline="")
            c.create_arc(cxs - ri, cys - ri, cxs + ri, cys + ri, start=180, extent=90, fill=mag, outline="")
            c.create_arc(cxs - ri, cys - ri, cxs + ri, cys + ri, start=270, extent=90, fill=blk, outline="")
            # Crisp thin outer & inner circular seams
            lw = max(1, self._si(1))
            c.create_oval(cxs - ro, cys - ro, cxs + ro, cys + ro, outline="#4a104e", width=lw)
            c.create_oval(cxs - ri, cys - ri, cxs + ri, cys + ri, outline="#181818", width=lw)

    def _draw_playback_bar(self, c):
        s = self._s
        self._draw_shadow_box(c, *PB_BAR, fill=COL_PANEL, tags=("pb_group",))
        for key, (bx0, by0, bx1, by1) in PB_BTNS.items():
            c.create_rectangle(s(bx0), s(by0), s(bx1), s(by1), fill="", outline="",
                               tags=("pb_group", f"pbbg_{key}"))
        cy = (PB_BAR[1] + PB_BAR[3]) / 2
        c.create_rectangle(s(415), s(cy - 11), s(422), s(cy + 11), fill="#111111", outline="", tags=("pb_group", "pb_p"))
        c.create_rectangle(s(431), s(cy - 11), s(438), s(cy + 11), fill="#111111", outline="", tags=("pb_group", "pb_p"))
        c.create_rectangle(s(468), s(cy - 11), s(491), s(cy + 11), fill="#111111", outline="", tags=("pb_group",))
        c.create_polygon(s(522), s(cy - 11), s(534), s(cy), s(522), s(cy + 11), fill="#111111", outline="", tags=("pb_group", "pb_f"))
        c.create_polygon(s(534), s(cy - 11), s(546), s(cy), s(534), s(cy + 11), fill="#111111", outline="", tags=("pb_group", "pb_f"))

    # ---- window controls & scale -------------------------------------------
    def _on_map(self, _e=None):
        if self._minimizing and not self.use_native_bar:
            self._minimizing = False
            self.root.after(20, self._ensure_borderless)
            self.root.after(40, lambda: self._force_cursor(force=True))

    def _shade(self):
        self._close_popups()
        self.is_shaded = not self.is_shaded
        self._apply_geometry(center=False)

    def _minimize(self):
        self._close_popups()
        if not self.use_native_bar:
            self._minimizing = True
            apply_borderless(self.root, False)
            self.root.update_idletasks()
        self.root.iconify()

    def toggle_native_bar(self):
        self.use_native_bar = not self.use_native_bar
        apply_borderless(self.root, not self.use_native_bar)
        self._apply_geometry(center=False)

    def set_scale(self, new_scale):
        if abs(new_scale - self.scale) < 1e-4:
            return
        self.scale = new_scale
        self._apply_geometry(center=True)
        self._rebuild_keep_state()
        self._ensure_borderless()

    # ---- mouse hit-testing -------------------------------------------------
    def _hover(self, e):
        x, y = e.x / self.scale, e.y / self.scale
        pb_vis = self.cv.itemcget("pb_group", "state") != "hidden"
        if not self._cursor:
            hot = any(inside(rc, x, y) for d in (TILES, BOTTOM_BTNS, MENUS, TITLE_BTNS)
                      for rc in d.values()) or (pb_vis and any(inside(rc, x, y) for rc in PB_BTNS.values()))
            self.cv.configure(cursor="hand2" if hot else "")
        for name, rc in MENUS.items():
            self.cv.itemconfigure(f"mbg_{name}", fill="#bdbdbd" if inside(rc, x, y) else "")
        for key, rc in TITLE_BTNS.items():
            self.cv.itemconfigure(f"tbtn_{key}", fill="#c6c6c6" if inside(rc, x, y) else COL_BAR_BTN)
        for key, rc in BOTTOM_BTNS.items():
            self.cv.itemconfigure(f"bbg_{key}", fill="#c8cac9" if inside(rc, x, y) else COL_TILE)
        if pb_vis:
            for key, rc in PB_BTNS.items():
                self.cv.itemconfigure(f"pbbg_{key}", fill="#bcbebd" if inside(rc, x, y) else "")

    def _click(self, e):
        x, y = e.x / self.scale, e.y / self.scale
        for key, rc in TITLE_BTNS.items():
            if inside(rc, x, y):
                return {"shade": self._shade, "min": self._minimize, "close": self.root.destroy}[key]()
        if y < TITLE_H:
            self._close_popups()
            self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())
            return
        if self._int_transitioning:
            return
        for key, rc in MENUS.items():
            if inside(rc, x, y):
                return self._top_menu(key, self._si(rc[0]))
        actions = {
            "create": self.create_menu, "delete": self.delete, "vertex": self.toggle_vertex,
            "observer": self.observer, "load": self.load_obj, "paint": self.paint_mode,
            "int": self.open_int_modal, "toggle": self.toggle_pad, "adjust": self.adjust_icons,
            "pause": self.pb_pause, "stop": self.pb_stop, "ff": self.pb_ff,
        }
        for d in (TILES, BOTTOM_BTNS):
            for key, rc in d.items():
                if inside(rc, x, y):
                    return actions[key]()
        self._close_popups()
        if self.cv.itemcget("pb_group", "state") != "hidden":
            for key, rc in PB_BTNS.items():
                if inside(rc, x, y):
                    return actions[key]()

    def _drag_move(self, e):
        if self._drag:
            self.root.geometry(f"+{e.x_root - self._drag[0]}+{e.y_root - self._drag[1]}")

    # ---- state helpers -----------------------------------------------------
    def set_status(self, text):
        self.cv.itemconfigure("status", text=text)

    def status(self):
        return self.cv.itemcget("status", "text")

    def set_tool(self, key):
        self.tool = key
        for k in TILES:
            active = (k == key) or (k == "observer" and self.cam.topdown)
            self.cv.itemconfigure(f"tbg_{k}", fill=COL_TILE_ACTIVE if active else COL_TILE)

    def _cancel(self):
        self._close_popups()
        self._close_int_modal()
        self._close_info_dialog()
        self.set_tool(None)
        self.set_status("")
        self.render()

    def _set_title(self):
        t = "gris.exe" if self.int_mode else f"gris.exe - {self.scene_name}"
        self.root.title(t)
        self.cv.itemconfigure("title_text", text=t)

    def _show(self, vp=True, pb=True):
        self.cv.itemconfigure("vp_frame", state="normal" if vp else "hidden")
        self.cv.itemconfigure(self.vp_item, state="normal" if vp else "hidden")
        self.cv.itemconfigure("pb_group", state="normal" if pb else "hidden")

    def _cur_obj(self):
        if not self.objects:
            self.selected = 0
            return None
        self.selected = max(0, min(self.selected, len(self.objects) - 1))
        return self.objects[self.selected]

    # ---- popups & menus ----------------------------------------------------
    def _close_popups(self):
        for p in self.popups:
            try:
                p.destroy()
            except tk.TclError:
                pass
        self.popups.clear()
        self._open_popup_tag = None

    def _popup(self, x, y, items, header=None, keep=False, tag=None):
        if not keep:
            self._close_popups()
            self._open_popup_tag = tag
        f = tk.Frame(self.root, bg=COL_MENU_BG, highlightthickness=1, highlightbackground="#6e6e6e")
        font = self._font(12)
        if header:
            tk.Label(f, text=header, anchor="w", bg=COL_MENU_BG, fg=COL_TEXT, font=font, padx=8).pack(fill="x")
        for it in items:
            if it is None:
                tk.Frame(f, height=self._si(7), bg=COL_MENU_BG).pack(fill="x")
                continue
            label, cmd = it[0], it[1]
            hover = it[2] if len(it) > 2 else None
            lb = tk.Label(f, text=label, anchor="w", bg=COL_MENU_BG, fg=COL_TEXT, font=font, padx=10, pady=1)
            lb.pack(fill="x")
            lb.bind("<Enter>", lambda e, w=lb, h=hover: (w.configure(bg=COL_MENU_HOVER), h and h()))
            lb.bind("<Leave>", lambda e, w=lb: w.configure(bg=COL_MENU_BG))
            if cmd:
                lb.bind("<Button-1>", lambda e, fn=cmd: fn())
        # Clamp popup inside the window so tall menus never clip off bottom/right
        f.update_idletasks()
        pw, ph = f.winfo_reqwidth(), f.winfo_reqheight()
        win_w, win_h = self._si(BASE_W), self._si(BASE_H)
        cx = max(self._si(4), min(x, win_w - pw - self._si(4)))
        cy = max(self._si(30), min(y, win_h - ph - self._si(4)))
        f.place(x=cx, y=cy)
        f.lift()
        self._apply_cursor_tree(f)
        self.popups.append(f)
        return f

    def _top_menu(self, name, x):
        if self._open_popup_tag == f"top_{name}":
            return self._close_popups()
        def do(fn):
            return lambda: (self._close_popups(), fn())

        items = {
            "file": [
                ("New Empty Scene", do(self.new_scene)),
                ("Open Scene (.dme)...", do(self.open_scene)),
                ("Save Scene (.dme)...", do(self.save_scene)),
                None,
                ("Save Object (.gobj)...", do(self.save_object)),
                ("Load Object...", do(self.load_obj_file)),
                None,
                ("Reset scene_test_1.dme", do(self.reset_scene)),
                ("Exit", self.root.destroy),
            ],
            "edit": [
                ("Add AI (F5)", do(self.add_ai)),
                ("Remove AI (F6)", do(self.remove_ai)),
                ("Edit keybinds", do(self.show_keybinds)),
            ],
            "view": [
                ("Perspective View (F11)" if self.cam.topdown else "Observer Top-Down View (F11)",
                 do(self.toggle_observer_view)),
                ("Reset Camera", do(self.reset_camera)),
                ("Toggle Floor", do(self.toggle_pad)),
                ("Toggle Wireframe", do(self.toggle_wire)),
                ("Auto-Pan INT_MENU (Space)", do(self._toggle_autopan)),
                None,
                ("Scale: 1.0x (770x576)", do(lambda: self.set_scale(1.0))),
                ("Scale: 1.25x HD (962x720)", do(lambda: self.set_scale(1.25))),
                ("Scale: 1.5x HD (1155x864)", do(lambda: self.set_scale(1.5))),
                None,
                ("Use Custom Retro Title Bar" if self.use_native_bar else "Use Native OS Title Bar",
                 do(self.toggle_native_bar)),
            ],
            "help": [("Controls", do(self.show_help))],
            "version": [("About gris.exe", do(self.show_version))],
        }[name]
        self._popup(x, self._si(56), items, tag=f"top_{name}")

    # ---- toolbox workflows -------------------------------------------------
    def create_menu(self):
        self._close_int_modal()
        if self._open_popup_tag == "create":
            self._close_popups()
            self.set_tool(None)
            return
        self.set_tool("create")
        kinds = ["Cube", "Sphere", "Cone", "Square", "Circle", "Oval", "Triangle"]
        x1, y0 = TILES["create"][2], TILES["create"][1]
        self._popup(self._si(x1 + 4), self._si(y0),
                    [(k, lambda k=k: self.create(k)) for k in kinds],
                    header="Create Object:", tag="create")

    def create(self, kind):
        self._close_popups()
        self.set_tool(None)
        n = len(self.objects)
        px, pz = (0.47, 7.30) if n == 0 else (-1.2 + ((n - 1) % 4) * 0.6, 6.6 + ((n - 1) // 4) * 0.7)
        if kind == "Cone":
            obj = make_cone((px, 0.0, pz), 0.415, 0.725, None)
        elif kind == "Cube":
            obj = make_cube((px, 0.0, pz))
        elif kind == "Sphere":
            obj = make_sphere((px, 0.0, pz))
        else:
            obj = make_flat(kind, (px, 0.01, pz))
        self.objects.append(obj)
        self.selected = len(self.objects) - 1
        if self.playing:
            self._snapshot_obj(obj)
        self.set_status(f"Selected: {obj.name}")
        self.render()

    def delete(self):
        self._close_popups()
        self.set_tool(None)
        o = self._cur_obj()
        if o is not None:
            self._pb_snapshot.pop(id(o), None)
            self.objects.pop(self.selected)
            self.selected = max(0, len(self.objects) - 1)
        cur = self._cur_obj()
        self.set_status(f"Selected: {cur.name}" if cur else "")
        self.render()

    def toggle_vertex(self):
        self._close_popups()
        if self.tool == "vertex":
            self.set_tool(None)
            self.set_status("")
        else:
            o = self._cur_obj()
            if o is not None:
                self.set_tool("vertex")
                self.set_status(f"Drag a vertex of {o.name}")
            else:
                self.set_status("No object to edit")
        self.render()

    def toggle_observer_view(self):
        if self.is_shaded or self._int_transitioning:
            return
        self._close_popups()
        self._active_stroke = None
        if self._vp_mode in ("draw_floor", "paint_click_or_draw"):
            self._vp_mode = None
        if self.cam.topdown:
            self.cam.exit_topdown(self.int_mode)
            if self.tool == "paint":
                self.set_tool(None)
            self.set_status("View: Perspective (F11)")
        else:
            pad_cx = PAD_X0 + PAD_N * PAD_TILE * 0.5
            pad_cz = PAD_Z0 + PAD_N * PAD_TILE * 0.5
            o = self._cur_obj()
            if o is not None:
                cx = (pad_cx + o.pos[0]) * 0.5
                cz = (pad_cz + o.pos[2]) * 0.5
            else:
                cx, cz = pad_cx, pad_cz
            self.cam.enter_topdown(cx=cx, cz=cz, height=16.5)
            self.set_status("View: Observer Top-Down (F11)")
        self.set_tool(self.tool)
        self.render()

    def observer(self):
        self.toggle_observer_view()

    def reset_camera(self):
        self.cam.home(self.int_mode)
        self.set_tool(None)
        self.set_status("")
        self.render()

    def paint_mode(self):
        self._close_int_modal()
        if self.tool == "paint":
            self._close_popups()
            self.set_tool(None)
            self.set_status("")
            return
        self.set_tool("paint")
        if self.cam.topdown:
            self.set_status("Paint: drag floor or click object")
            self._paint_menus()
        else:
            if not self.objects:
                return self.set_status("No object to paint")
            self.set_status("Select object to paint")

    def _paint_menus(self):
        x, y = self._si(TILES["paint"][2] + 4), self._si(TILES["paint"][1])

        def fill_palette():
            while len(self.popups) > 1:
                self.popups.pop().destroy()
            items = [(n, lambda h=h: self.apply_paint("Fill", h)) for n, h in PAINT_COLORS]
            items += [None, ("Pick Hex", lambda: self._pick_hex(for_brush=False))]
            self._popup(x + self._si(78), max(self._si(56), y - self._si(60)), items, keep=True)

        def draw_palette():
            while len(self.popups) > 1:
                self.popups.pop().destroy()
            brush_cols = [(n, h) for n, h in PAINT_COLORS if h is not None]
            # Put Green first for quick floor painting
            brush_cols.sort(key=lambda pair: 0 if pair[0] == "Green" else 1)
            items = [(n, lambda h=h: self._select_brush(h)) for n, h in brush_cols]
            items += [
                None,
                ("Pick Hex", lambda: self._pick_hex(for_brush=True)),
                ("Clear Floor", self.clear_floor_strokes),
            ]
            self._popup(x + self._si(78), max(self._si(56), y - self._si(60)), items, keep=True)

        if self.cam.topdown:
            self._popup(x, y, [
                ("Fill", fill_palette, fill_palette),
                ("Draw", draw_palette, draw_palette),
                ("Outline", lambda: self.apply_paint("Outline", "#ffffff")),
            ])
        else:
            self._popup(x, y, [
                ("Fill", fill_palette, fill_palette),
                ("Draw", lambda: self.apply_paint("Draw", COL_CONE)),
                ("Outline", lambda: self.apply_paint("Outline", "#ffffff")),
            ])

    def _select_brush(self, color_hex):
        self._close_popups()
        self.brush_color = color_hex
        self.set_tool("paint")
        self.set_status(f"Draw on floor ({color_hex})")

    def clear_floor_strokes(self):
        self._close_popups()
        self.floor_strokes.clear()
        self.set_status("Cleared floor drawing")
        self.render()

    def _pick_hex(self, for_brush=False):
        self._close_popups()
        c = colorchooser.askcolor(title="Pick Hex", parent=self.root)
        self._force_cursor(force=True)
        if c and c[1]:
            if for_brush:
                self._select_brush(c[1])
            else:
                self.apply_paint("Fill", c[1])
        else:
            self._cancel()

    def apply_paint(self, mode, color):
        self._close_popups()
        if not self.cam.topdown:
            self.set_tool(None)
            self.set_status("")
        else:
            self.set_status("Paint: drag floor or click object")
        o = self._cur_obj()
        if o is None:
            return
        o.paint_mode = mode
        if mode == "Outline":
            o.outline = color
        else:
            o.color, o.outline = color, None
        self.render()

    def add_ai(self):
        o = self._cur_obj()
        if o is None:
            return self.set_status("No object selected")
        self._close_popups()
        self.set_tool(None)
        o.ai_enabled = True
        o.ai_state = "bend_cam"
        o.ai_timer = 1.8
        self.set_status(f"AI enabled: {o.name}")
        self.render()

    def remove_ai(self):
        o = self._cur_obj()
        if o is None:
            return
        self._close_popups()
        o.ai_enabled = False
        o.reset_vertices()
        self.set_tool(None)
        self.set_status(f"AI removed: {o.name}")
        self.render()

    def _ensure_saves_dir(self):
        os.makedirs(SAVES_DIR, exist_ok=True)
        return SAVES_DIR

    def save_object(self, path=None):
        self._close_popups()
        o = self._cur_obj()
        if o is None:
            self.set_status("No object to save")
            return None
        if path is None:
            init_dir = self._ensure_saves_dir()
            safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in o.name)
            path = filedialog.asksaveasfilename(
                parent=self.root,
                title="Save Selected Object",
                initialdir=init_dir,
                initialfile=f"{safe}.gobj",
                defaultextension=".gobj",
                filetypes=[("Gris Object", "*.gobj"), ("Wavefront OBJ", "*.obj"), ("All files", "*.*")]
            )
            self._force_cursor(force=True)
            if not path:
                return None
        try:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            if path.lower().endswith(".obj"):
                export_obj_file(o, path)
            else:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(o.to_dict(), f, indent=2)
        except Exception as exc:
            messagebox.showerror("Save Object", str(exc), parent=self.root)
            return None
        fname = os.path.basename(path)
        self.set_status(f"Saved: {fname}")
        return path

    def load_object_from_path(self, path):
        self._close_popups()
        self.set_tool(None)
        try:
            if path.lower().endswith(".dme"):
                return self.open_scene(path)
            if path.lower().endswith(".obj"):
                o = parse_obj(path)
            else:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("format") == "gris_scene_v1":
                    return self.open_scene(path)
                o = Mesh.from_dict(data)
        except Exception as exc:
            messagebox.showerror("Load Object", str(exc), parent=self.root)
            return None
        self.objects.append(o)
        self.selected = len(self.objects) - 1
        if self.playing:
            self._snapshot_obj(o)
        self.set_status(f"Loaded: {o.name}")
        self.render()
        return o

    def load_obj_file(self):
        init_dir = self._ensure_saves_dir()
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Load Object (.gobj / .obj)",
            initialdir=init_dir,
            filetypes=[
                ("Gris Objects & Scenes", "*.gobj *.obj *.dme"),
                ("Gris Object", "*.gobj"),
                ("Wavefront OBJ", "*.obj"),
                ("Gris Scene", "*.dme"),
                ("All files", "*.*"),
            ]
        )
        self._force_cursor(force=True)
        if path:
            self.load_object_from_path(path)

    def load_obj(self):
        """LOAD OBJECT toolbox tile: lists saved objects in gris/saves/ + Save & Browse."""
        self._close_int_modal()
        if self.tool == "load":
            self._close_popups()
            self.set_tool(None)
            return
        self.set_tool("load")
        saved_dir = self._ensure_saves_dir()
        saved_files = sorted(
            f for f in os.listdir(saved_dir)
            if f.lower().endswith((".gobj", ".obj"))
        )
        items = []
        for fn in saved_files[:12]:
            full = os.path.join(saved_dir, fn)
            label = os.path.splitext(fn)[0] if fn.lower().endswith(".gobj") else fn
            items.append((label, lambda p=full: self.load_object_from_path(p)))
        if items:
            items.append(None)
        items.append(("Save Selected Object...", self.save_object))
        items.append(("Browse File...", lambda: (self._close_popups(), self.load_obj_file())))
        x1, y0 = TILES["load"][2], TILES["load"][1]
        self._popup(self._si(x1 + 4), self._si(y0), items, header="Load Object:")

    def save_scene(self, path=None):
        self._close_popups()
        if path is None:
            init_dir = self._ensure_saves_dir()
            default_name = self.scene_name if self.scene_name.lower().endswith(".dme") else f"{self.scene_name}.dme"
            path = filedialog.asksaveasfilename(
                parent=self.root,
                title="Save Scene (.dme)",
                initialdir=init_dir,
                initialfile=default_name,
                defaultextension=".dme",
                filetypes=[("Gris Scene", "*.dme"), ("All files", "*.*")]
            )
            self._force_cursor(force=True)
            if not path:
                return None
        payload = {
            "format": "gris_scene_v1",
            "scene_name": os.path.basename(path),
            "objects": [o.to_dict() for o in self.objects],
            "selected": self.selected,
            "floor_strokes": [
                {"color": st["color"], "width": st["width"], "pts": [list(p) for p in st["pts"]]}
                for st in self.floor_strokes
            ],
            "camera": {
                "pos": list(self.cam.pos),
                "yaw": float(self.cam.yaw),
                "pitch": float(self.cam.pitch),
                "topdown": bool(self.cam.topdown),
            },
            "int_mode": bool(self.int_mode),
            "show_pad": bool(self.show_pad),
            "wire": bool(self.wire),
            "brush_color": self.brush_color,
        }
        try:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as exc:
            messagebox.showerror("Save Scene", str(exc), parent=self.root)
            return None
        self.scene_name = os.path.basename(path)
        self._set_title()
        self.set_status(f"Saved: {self.scene_name}")
        return path

    def open_scene(self, path=None):
        self._close_popups()
        self._close_int_modal()
        if path is None:
            init_dir = self._ensure_saves_dir()
            path = filedialog.askopenfilename(
                parent=self.root,
                title="Open Scene (.dme)",
                initialdir=init_dir,
                filetypes=[("Gris Scene", "*.dme"), ("All files", "*.*")]
            )
            self._force_cursor(force=True)
            if not path:
                return False
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            objs = [Mesh.from_dict(od) for od in data.get("objects", [])]
        except Exception as exc:
            messagebox.showerror("Open Scene", str(exc), parent=self.root)
            return False

        self._cancel_int_timer()
        self.objects = objs
        self.selected = max(0, min(int(data.get("selected", 0)), max(0, len(objs) - 1)))
        self.floor_strokes = [
            {"color": st["color"], "width": float(st["width"]), "pts": [tuple(p) for p in st["pts"]]}
            for st in data.get("floor_strokes", [])
        ]
        self.int_mode = bool(data.get("int_mode", False))
        self.autopan = False
        self.show_pad = bool(data.get("show_pad", True))
        self.wire = bool(data.get("wire", False))
        self.brush_color = data.get("brush_color", "#288c1e")
        self.cam._saved_persp = None
        cam_d = data.get("camera", {})
        self.cam.topdown = bool(cam_d.get("topdown", False))
        if "pos" in cam_d:
            self.cam.pos = tuple(cam_d["pos"])
            self.cam.yaw = float(cam_d.get("yaw", 0.0))
            self.cam.pitch = float(cam_d.get("pitch", 0.0))
        else:
            self.cam.home(self.int_mode)
        self.playing = False
        self.paused = False
        self.timeline_t = 0.0
        self._pb_snapshot = {}
        self._update_pb_ui()
        self.scene_name = os.path.basename(path)
        self._show(True, not self.int_mode)
        self.set_tool(None)
        self._set_title()
        self.set_status(f"Opened: {self.scene_name}")
        self.render()
        return True

    def toggle_pad(self):
        self.show_pad = not self.show_pad
        self.render()

    def toggle_wire(self):
        self.wire = not self.wire
        self.render()

    def _rebuild_keep_state(self):
        st = self.status()
        self._build()
        if self._int_transitioning:
            self._show(vp=False, pb=False)
        elif self.int_mode:
            self._show(vp=True, pb=False)
        self._set_title()
        self._update_pb_ui()
        self.set_tool(self.tool)
        self.set_status(st)
        self.render()

    def _set_icon_options(self, show_icons=None, show_labels=None, compact=None):
        self._close_popups()
        if show_icons is not None:
            self.show_icons = show_icons
        if show_labels is not None:
            self.show_labels = show_labels
        if compact is not None:
            self.compact_tiles = compact
        self._rebuild_keep_state()

    def adjust_icons(self):
        if self._open_popup_tag == "adjust":
            return self._close_popups()
        x0, y0, x1, _ = BOTTOM_BTNS["adjust"]
        items = [
            ("Remove Icons" if self.show_icons else "Show Icons",
             lambda: self._set_icon_options(show_icons=not self.show_icons)),
            ("Hide Labels" if self.show_labels else "Show Labels",
             lambda: self._set_icon_options(show_labels=not self.show_labels)),
            ("Classic Bevel" if self.compact_tiles else "Flat Borders",
             lambda: self._set_icon_options(compact=not self.compact_tiles)),
            None,
            ("Reset Icons",
             lambda: self._set_icon_options(show_icons=True, show_labels=True, compact=False)),
        ]
        self._popup(self._si(x1 + 4), self._si(y0 - 92), items, header="Adjust Icons:", tag="adjust")

    # ---- INT_MENU ----------------------------------------------------------
    def _cancel_int_timer(self):
        if self._int_after_id is not None:
            try:
                self.root.after_cancel(self._int_after_id)
            except tk.TclError:
                pass
            self._int_after_id = None
        self._int_transitioning = False
    def _close_int_modal(self):
        if self.int_modal is not None:
            self.int_modal.destroy()
            self.int_modal = None

    def open_int_modal(self):
        self._close_popups()
        if self.int_modal is not None:
            return self._cancel()
        self.set_tool("int")
        bg = COL_MENU_BG
        m = tk.Frame(self.vp, bg=bg, highlightthickness=1, highlightbackground="#6e6e6e")
        tk.Label(
            m, text="Would you like to submit\nthis to INT_MENU?",
            bg=bg, fg=COL_TEXT, font=self._font(14)
        ).pack(pady=(self._si(18), self._si(16)), padx=self._si(16))
        row = tk.Frame(m, bg=bg)
        row.pack(pady=(0, self._si(16)))
        for letter, col, word, fn in (("A", "#d01010", "Yes", self.submit_int),
                                      ("B", "#10b020", "No", self._cancel)):
            cell = tk.Frame(row, bg=bg, cursor=self._cursor or "hand2")
            cell.pack(side="left", padx=self._si(16))
            a = tk.Label(cell, text=letter, bg=bg, fg=col, font=self._font(16, "bold"))
            b = tk.Label(cell, text=word, bg=bg, fg=COL_TEXT, font=self._font(14))
            a.pack(side="left", padx=(0, 5))
            b.pack(side="left")
            for w in (cell, a, b):
                w.bind("<Button-1>", lambda e, fn=fn: fn())
        m.place(x=self._si(22), y=self._si(96))
        self._apply_cursor_tree(m)
        self.int_modal = m

    def _int_key(self, k):
        if self.int_modal is not None:
            self.submit_int() if k == "a" else self._cancel()

    def submit_int(self):
        self._close_int_modal()
        self._close_popups()
        self._cancel_int_timer()
        self.set_tool(None)
        self.set_status("")
        self.int_mode = True
        self._int_transitioning = True
        self._set_title()
        self._show(vp=False, pb=False)

        def back():
            self._int_after_id = None
            self._int_transitioning = False
            self._show(vp=True, pb=False)
            self.cam.home(int_mode=True)
            self.set_tool(None)
            self.render()
        self._int_after_id = self.root.after(1200, back)

    def _toggle_autopan(self):
        if self.int_mode:
            self.autopan = not self.autopan

    def _on_space(self):
        if self.is_shaded or self._int_transitioning:
            return
        if self.int_mode:
            self.autopan = not self.autopan
        elif self.playing or any(o.ai_enabled for o in self.objects):
            self.pb_pause()
        else:
            self.pb_ff()

    # ---- scene & dialogs ---------------------------------------------------
    def reset_scene(self):
        self._cancel_int_timer()
        self._close_popups()
        self._close_int_modal()
        self.int_mode = self.autopan = False
        self.scene_name = "scene_test_1.dme"
        self.objects = [make_scene_cone()]
        self.selected = 0
        self.playing = False
        self.play_speed = 1
        self.paused = False
        self.timeline_t = 0.0
        self._pb_snapshot = {}
        self.floor_strokes = []
        self._active_stroke = None
        self.cam._saved_persp = None
        self._update_pb_ui()
        self._show(True, True)
        self.cam.home()
        self.set_tool(None)
        self.set_status("")
        self._set_title()
        self.render()

    def new_scene(self):
        self.reset_scene()
        self.objects = []
        self.render()

    def _close_info_dialog(self):
        if self.info_modal is not None:
            try:
                self.info_modal.destroy()
            except tk.TclError:
                pass
            self.info_modal = None

    def _open_software_dialog(self, title, build_body, width=400):
        """Open a retro gris.exe-styled in-window software dialog."""
        self._close_popups()
        self._close_info_dialog()

        s = self._s
        si = self._si
        dw = si(width)

        # Outer wrapper with 3px retro drop shadow
        wrap = tk.Frame(self.root, bg="#545454", bd=0, highlightthickness=0)
        card = tk.Frame(wrap, bg=COL_BAR, highlightthickness=1, highlightbackground="#585858", width=dw)
        card.pack(padx=(0, si(3)), pady=(0, si(3)))

        # Custom italic title bar with 1:1 mini icon + flat 'x' close button (auto-stretches flush right)
        bar_h = si(26)
        bar = tk.Frame(card, bg=COL_BAR, height=bar_h)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        icon_c = tk.Canvas(bar, width=si(22), height=bar_h, bg=COL_BAR, highlightthickness=0, bd=0)
        icon_c.pack(side="left", padx=(si(4), 0))
        for fill, pts in TITLE_ICON_POLYS:
            flat = []
            for px, py in pts:
                flat.extend((s((px - 10.0) * 0.82 + 2.0), s((py - 1.0) * 0.82 + 2.5)))
            icon_c.create_polygon(*flat, fill=fill, outline="")

        title_lbl = tk.Label(bar, text=title, anchor="w", bg=COL_BAR, fg=COL_TEXT,
                             font=self._font(12, "italic"))
        title_lbl.pack(side="left", fill="both", expand=True, padx=(si(2), si(8)))

        x_btn = tk.Label(bar, text="x", bg=COL_BAR_BTN, fg=COL_TEXT,
                         font=self._font(11, "bold"), width=3)
        x_btn.pack(side="right", fill="y", padx=(0, si(3)), pady=si(2))
        x_btn.bind("<Enter>", lambda _e: x_btn.configure(bg="#c6c6c6"))
        x_btn.bind("<Leave>", lambda _e: x_btn.configure(bg=COL_BAR_BTN))
        x_btn.bind("<Button-1>", lambda _e: self._close_info_dialog())

        drag_state = {"off": None}

        def _bar_down(e):
            drag_state["off"] = (e.x_root - wrap.winfo_x(), e.y_root - wrap.winfo_y())

        def _bar_move(e):
            if drag_state["off"] is not None:
                nx = max(si(8), min(self._si(BASE_W) - wrap.winfo_width() - si(8),
                                    e.x_root - drag_state["off"][0]))
                ny = max(si(30), min(self._si(BASE_H) - wrap.winfo_height() - si(8),
                                     e.y_root - drag_state["off"][1]))
                wrap.place(x=nx, y=ny)

        for w in (bar, icon_c, title_lbl):
            w.bind("<Button-1>", _bar_down)
            w.bind("<B1-Motion>", _bar_move)
            w.bind("<ButtonRelease-1>", lambda _e: drag_state.__setitem__("off", None))

        # Dashed subtle divider under dialog title bar
        tk.Frame(card, height=1, bg=COL_DASH).pack(fill="x", padx=si(6))

        # Dialog body panel
        body = tk.Frame(card, bg=COL_PANEL, highlightthickness=1, highlightbackground="#8c8c8c")
        body.pack(fill="both", expand=True, padx=si(7), pady=si(7))
        build_body(body)

        # Bottom OK button bar
        btn_row = tk.Frame(card, bg=COL_BAR)
        btn_row.pack(fill="x", padx=si(7), pady=(0, si(7)))
        ok_btn = tk.Label(
            btn_row, text="OK", bg=COL_TILE, fg=COL_TEXT, font=self._font(11),
            width=8, pady=si(3), highlightthickness=1, highlightbackground="#767676"
        )
        ok_btn.pack(side="right")
        ok_btn.bind("<Enter>", lambda _e: ok_btn.configure(bg="#c8cac9"))
        ok_btn.bind("<Leave>", lambda _e: ok_btn.configure(bg=COL_TILE))
        ok_btn.bind("<Button-1>", lambda _e: self._close_info_dialog())

        # Center over the window
        wrap.update_idletasks()
        pw, ph = wrap.winfo_reqwidth(), wrap.winfo_reqheight()
        cx = max(si(12), (self._si(BASE_W) - pw) // 2)
        cy = max(si(36), (self._si(BASE_H) - ph) // 2)
        wrap.place(x=cx, y=cy)
        wrap.lift()
        self._apply_cursor_tree(wrap)
        self.info_modal = wrap

    def _add_kv_table(self, parent, rows, key_w=17):
        si = self._si
        for i, item in enumerate(rows):
            if item is None:
                tk.Frame(parent, height=1, bg="#9a9a9a").pack(fill="x", padx=si(8), pady=si(3))
                continue
            if len(item) == 1:
                tk.Label(parent, text=item[0], anchor="w", bg=COL_PANEL, fg="#262626",
                         font=self._font(10, "bold")).pack(fill="x", padx=si(10), pady=(si(3 if i else 5), si(1)))
                continue
            k, v = item
            r = tk.Frame(parent, bg=COL_PANEL)
            r.pack(fill="x", padx=si(10), pady=0)
            tk.Label(r, text=k, width=key_w, anchor="w", bg=COL_PANEL, fg="#141414",
                     font=self._font(10, "bold")).pack(side="left")
            tk.Label(r, text=v, anchor="w", bg=COL_PANEL, fg="#202020",
                     font=self._font(10)).pack(side="left", fill="x", expand=True)

    def show_keybinds(self):
        def _body(body):
            si = self._si
            self._add_kv_table(body, [
                ("Scene & Files",),
                ("Cmd / Ctrl + S", "Save Scene (.dme)"),
                ("Cmd / Ctrl + O", "Open Scene (.dme)"),
                ("Cmd / Ctrl + Shift + S", "Save Selected Object (.gobj)"),
                None,
                ("Viewport & Tools",),
                ("F5 / F6", "Add AI / Remove AI"),
                ("F11", "Toggle Perspective / Observer Top-Down"),
                ("Space", "Play / Pause (or INT_MENU Auto-Pan)"),
                ("A / B", "Confirm Yes / No in INT_MENU"),
                ("Esc", "Cancel Active Tool / Close Dialog"),
            ], key_w=20)
            tk.Frame(body, height=si(6), bg=COL_PANEL).pack()

        self._open_software_dialog("gris.exe - Keybinds", _body, width=410)

    def show_help(self):
        def _body(body):
            si = self._si
            self._add_kv_table(body, [
                ("Viewport Navigation",),
                ("Left Drag", "Orbit camera (or pan in Observer view)"),
                ("Right / Shift Drag", "Pan camera"),
                ("Scroll Wheel", "Zoom in / out"),
                ("Click Object", "Select active object"),
                None,
                ("Toolbox",),
                ("CREATE / DELETE", "Spawn primitives or remove selection"),
                ("EDIT VERTEX", "Drag mesh vertices in 3D space"),
                ("OBSERVER (F11)", "Switch between top-down and perspective"),
                ("LOAD OBJECT", "Import .gobj or .obj mesh into scene"),
                ("PAINT ATLAS", "Recolor object or paint floor in Observer"),
                ("INT_MENU", "Submit active scene to INT_MENU"),
                None,
                ("Window & Playback",),
                ("Title Bar", "Drag to move  |  < shade  |  _ min  |  x exit"),
                ("Playback Bar", "|| pause/play   [] stop & reset   >> 2x/4x"),
            ], key_w=18)
            tk.Frame(body, height=si(6), bg=COL_PANEL).pack()

        self._open_software_dialog("gris.exe - Controls", _body, width=440)

    def show_version(self):
        def _body(body):
            si = self._si
            s = self._s
            top = tk.Frame(body, bg=COL_PANEL)
            top.pack(fill="x", padx=si(12), pady=(si(10), si(6)))

            # Crisp vector gris.exe emblem
            icon_sz = si(42)
            ic = tk.Canvas(top, width=icon_sz, height=icon_sz, bg=COL_TILE,
                           highlightthickness=1, highlightbackground="#8c8c8c")
            ic.pack(side="left", padx=(0, si(12)))
            for fill, pts in TITLE_ICON_POLYS:
                flat = []
                for px, py in pts:
                    flat.extend((s((px - 10.0) * 1.45 + 6.5), s((py - 1.0) * 1.45 + 3.0)))
                ic.create_polygon(*flat, fill=fill, outline="")

            hdr = tk.Frame(top, bg=COL_PANEL)
            hdr.pack(side="left", fill="x", expand=True)
            tk.Label(hdr, text="gris.exe", anchor="w", bg=COL_PANEL, fg=COL_TEXT,
                     font=self._font(16, "italic", "bold")).pack(fill="x")
            tk.Label(hdr, text="GRIS Scene & Mesh Authoring Tool", anchor="w",
                     bg=COL_PANEL, fg="#2a2a2a", font=self._font(10)).pack(fill="x")

            tk.Frame(body, height=1, bg="#9a9a9a").pack(fill="x", padx=si(10), pady=si(4))

            info = tk.Frame(body, bg=COL_TILE, highlightthickness=1, highlightbackground="#929292")
            info.pack(fill="x", padx=si(10), pady=si(4))
            specs = [
                ("Version", "0.94b (Internal Build)"),
                ("Active Scene", self.scene_name),
                ("File Formats", "DME Scene (.dme), GRIS Mesh (.gobj), OBJ (.obj)"),
                ("Renderer", "Software 3D Viewport (527x369)"),
                ("Subsystems", "Toolbox, Vertex Edit, Paint Atlas, Observer, INT_MENU"),
            ]
            for k, v in specs:
                row = tk.Frame(info, bg=COL_TILE)
                row.pack(fill="x", padx=si(8), pady=si(2))
                tk.Label(row, text=f"{k}:", width=12, anchor="w", bg=COL_TILE, fg="#1c1c1c",
                         font=self._font(10, "bold")).pack(side="left")
                tk.Label(row, text=v, anchor="w", bg=COL_TILE, fg="#222222",
                         font=self._font(10)).pack(side="left", fill="x", expand=True)

            tk.Label(
                body, text="DME Scene Authoring Environment  |  Internal Distribution",
                anchor="w", bg=COL_PANEL, fg="#444444", font=self._font(9, "italic")
            ).pack(fill="x", padx=si(12), pady=(si(4), si(8)))

        self._open_software_dialog("About gris.exe", _body, width=420)

    # ---- playback ----------------------------------------------------------
    def _snapshot_obj(self, o):
        self._pb_snapshot[id(o)] = (
            list(o.pos),
            o.rot_y,
            [list(v) for v in o.verts],
            [list(v) for v in o.rest_verts],
        )

    def _save_pb_snapshot(self):
        self._pb_snapshot = {}
        for o in self.objects:
            self._snapshot_obj(o)

    def _update_pb_ui(self):
        self.cv.itemconfigure("pb_p", fill="#b01410" if self.paused else "#111111")
        self.cv.itemconfigure("pb_f", fill="#1c7a30" if (self.playing and not self.paused) else "#111111")

    def pb_pause(self):
        has_ai = any(o.ai_enabled for o in self.objects)
        if not self.playing and not has_ai and not self.paused:
            self.set_status("Nothing playing")
            return
        self.paused = not self.paused
        self._update_pb_ui()
        if self.paused:
            if self.playing:
                self.set_status(f"Paused ({self.timeline_t:.1f}s)")
            else:
                self.set_status("Paused AI")
        elif self.playing:
            self.set_status(f"Playing {self.play_speed}x ({self.timeline_t:.1f}s)")
        else:
            self.set_status("Resumed AI")

    def pb_stop(self):
        self.playing = False
        self.paused = False
        self.play_speed = 1
        self.timeline_t = 0.0
        for o in self.objects:
            snap = self._pb_snapshot.get(id(o))
            if snap is not None:
                pos, rot_y, verts, rverts = snap
                o.pos = list(pos)
                o.rot_y = rot_y
                o.verts = [list(v) for v in verts]
                o.rest_verts = [list(v) for v in rverts]
                o.ai_bend_x = o.ai_bend_z = o.ai_contract = o.ai_twist = o.ai_ripple = 0.0
            else:
                o.rot_y = 0.0
                o.reset_vertices()
        self._pb_snapshot = {}
        self._update_pb_ui()
        self.set_status("Stopped")
        self.render()

    def pb_ff(self):
        if not self.objects:
            self.set_status("No objects to play")
            return
        if not self.playing:
            self._save_pb_snapshot()
            self.playing = True
            self.paused = False
            self.play_speed = 1
        elif self.paused:
            self.paused = False
        else:
            # Cycle 1x -> 2x -> 4x -> 1x
            self.play_speed = {1: 2, 2: 4, 4: 1}.get(self.play_speed, 1)
        self._update_pb_ui()
        self.set_status(f"Playing {self.play_speed}x ({self.timeline_t:.1f}s)")

    # ---- viewport input ----------------------------------------------------
    def _nearest(self, x, y, r):
        best, bd = None, (r * self.scale) ** 2
        for oi, vi, sx, sy in self._proj_verts:
            d = (sx - x) ** 2 + (sy - y) ** 2
            if d < bd:
                best, bd = (oi, vi), d
        return best

    def _nearest_object(self, x, y, max_r=42.0):
        best, bd = None, (max_r * self.scale) ** 2
        for oi, _vi, sx, sy in self._proj_verts:
            d = (sx - x) ** 2 + (sy - y) ** 2
            if d < bd:
                best, bd = oi, d
        return best

    def _vp_down(self, e):
        self._close_popups()
        self._vp_last = (e.x, e.y)
        self._vp_down_pt = (e.x, e.y)
        self._vp_moved = False
        if self.tool == "paint":
            if self.cam.topdown and not (e.state & 1):
                # Click on object opens paint menu; drag on checkerboard draws 3D brush stroke!
                hit = self._nearest_object(e.x, e.y, max_r=24.0)
                if hit is not None:
                    self.selected = hit
                    self._vp_mode = "paint_click_or_draw"
                    self._active_stroke = None
                    return
                pt = self.cam.unproject_floor(e.x, e.y, self.scale)
                if pt is not None:
                    self._active_stroke = {"color": self.brush_color, "width": self.brush_width, "pts": [pt]}
                    self.floor_strokes.append(self._active_stroke)
                    self._vp_mode = "draw_floor"
                    self.render()
                    return
            else:
                hit = self._nearest_object(e.x, e.y)
                if hit is not None:
                    self.selected = hit
                return self._paint_menus()
        if self.tool == "vertex":
            hit = self._nearest(e.x, e.y, 18)
            if hit:
                self._vert_drag = hit
                self.selected = hit[0]
                self._vp_mode = "vertex"
                return
        self._vp_mode = "pan" if e.state & 1 else "orbit"

    def _vp_down_pan(self, e):
        self._close_popups()
        self._vp_last = (e.x, e.y)
        self._vp_down_pt = (e.x, e.y)
        self._vp_moved = False
        self._vp_mode = "pan"

    def _vp_move(self, e):
        if not self._vp_last:
            return
        if self._vp_down_pt and (abs(e.x - self._vp_down_pt[0]) > 3 or abs(e.y - self._vp_down_pt[1]) > 3):
            self._vp_moved = True
        dx = (e.x - self._vp_last[0]) / self.scale
        dy = (e.y - self._vp_last[1]) / self.scale
        self._vp_last = (e.x, e.y)
        if self._vp_mode == "paint_click_or_draw" and self._vp_moved:
            # User started dragging instead of clicking -> switch into floor drawing!
            p0 = self.cam.unproject_floor(self._vp_down_pt[0], self._vp_down_pt[1], self.scale)
            p1 = self.cam.unproject_floor(e.x, e.y, self.scale)
            pts = [p for p in (p0, p1) if p is not None]
            if pts:
                self._active_stroke = {"color": self.brush_color, "width": self.brush_width, "pts": pts}
                self.floor_strokes.append(self._active_stroke)
                self._vp_mode = "draw_floor"
                self.render()
            return
        if self._vp_mode == "draw_floor" and self._active_stroke is not None:
            pt = self.cam.unproject_floor(e.x, e.y, self.scale)
            if pt is not None:
                last = self._active_stroke["pts"][-1]
                if math.hypot(pt[0] - last[0], pt[2] - last[2]) >= 0.08:
                    self._active_stroke["pts"].append(pt)
                    self.render()
            return
        if self._vp_mode == "vertex" and self._vert_drag:
            oi, vi = self._vert_drag
            if 0 <= oi < len(self.objects) and 0 <= vi < len(self.objects[oi].verts):
                o = self.objects[oi]
                fwd, right, up = self.cam.basis()
                # Scale by true camera-to-object depth so vertex tracks cursor 1:1 at any zoom/view
                depth = max(1.2, v_dot(v_sub(o.pos, self.cam.pos), fwd))
                s = depth / FOCAL
                move = v_add(v_mul(right, dx * s), v_mul(up, -dy * s))
                c, sn = math.cos(-o.rot_y), math.sin(-o.rot_y)
                dlx = move[0] * c - move[2] * sn
                dly = move[1]
                dlz = move[0] * sn + move[2] * c
                o.verts[vi][0] += dlx
                o.verts[vi][1] += dly
                o.verts[vi][2] += dlz
                o.rest_verts[vi][0] += dlx
                o.rest_verts[vi][1] += dly
                o.rest_verts[vi][2] += dlz
                if id(o) in self._pb_snapshot:
                    pos, ry_s, sv, srv = self._pb_snapshot[id(o)]
                    sv[vi] = list(o.rest_verts[vi])
                    srv[vi] = list(o.rest_verts[vi])
        elif self._vp_mode == "orbit":
            self.autopan = False
            self.cam.orbit(dx * 0.008, -dy * 0.008)
        elif self._vp_mode == "pan":
            self.autopan = False
            self.cam.pan(-dx * 0.012, dy * 0.012)
        self.render()

    def _vp_up(self, e):
        if self._vp_mode == "paint_click_or_draw" and not self._vp_moved:
            self._vp_mode = self._vert_drag = self._vp_last = self._vp_down_pt = None
            return self._paint_menus()
        # Plain click (without dragging) selects the clicked 3D object
        if not self._vp_moved and self._vp_mode in ("orbit", "pan"):
            hit = self._nearest_object(e.x, e.y)
            if hit is not None:
                self.selected = hit
                o = self.objects[hit]
                ai_tag = " [AI]" if o.ai_enabled else ""
                self.set_status(f"Selected: {o.name}{ai_tag}")
        self._vp_mode = self._vert_drag = self._vp_last = self._vp_down_pt = self._active_stroke = None

    def _zoom(self, d):
        self.cam.dolly(d)
        self.render()

    # ---- render & tick -----------------------------------------------------
    def render(self):
        v = self.vp
        v.delete("all")
        polys, self._proj_verts = scene_polygons(
            self.cam, self.objects, self.scale, self.show_pad, self.wire,
            self.int_mode, self.extra if self.int_mode else (), self.floor_strokes
        )
        for coords, fill, outline in polys:
            v.create_polygon(*coords, fill=fill, outline=outline)
        if self.tool == "vertex" and self.objects:
            r = self._s(3)
            for oi, vi, sx, sy in self._proj_verts:
                if oi == self.selected:
                    v.create_oval(sx - r, sy - r, sx + r, sy + r,
                                  fill="#dfb6be", outline="#111111")

    def _tick(self):
        redraw = False
        dt_base = 0.033
        if not self.paused:
            speed = self.play_speed if self.playing else 1
            dt = dt_base * speed
            dragged_oi = self._vert_drag[0] if (self._vp_mode == "vertex" and self._vert_drag) else -1
            if self.playing:
                self.timeline_t += dt
                # Animate non-AI objects smoothly during playback (turntable + gentle pulse)
                for oi, o in enumerate(self.objects):
                    if oi == dragged_oi:
                        continue
                    if not o.ai_enabled:
                        o.rot_y += 0.95 * dt
                        ys = [v[1] for v in o.rest_verts]
                        if ys:
                            min_y, max_y = min(ys), max(ys)
                            span = max(0.05, max_y - min_y)
                            pulse = 1.0 + 0.055 * math.sin(self.timeline_t * 3.0)
                            for i, (rx, ry, rz) in enumerate(o.rest_verts):
                                o.verts[i][0] = rx * (1.0 / math.sqrt(pulse))
                                o.verts[i][1] = min_y + (ry - min_y) * pulse if ry > 0.005 else ry
                                o.verts[i][2] = rz * (1.0 / math.sqrt(pulse))
                if self.status().startswith("Playing"):
                    self.set_status(f"Playing {self.play_speed}x ({self.timeline_t:.1f}s)")
                redraw = True
            for oi, o in enumerate(self.objects):
                if oi == dragged_oi:
                    continue
                if o.step_ai(dt, self.cam.pos):
                    redraw = True
            if self.int_mode and self.autopan:
                self.cam.yaw += 0.01
                redraw = True
        if redraw:
            self.render()
        self.root.after(33, self._tick)


def main():
    root = tk.Tk()
    GrisApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
