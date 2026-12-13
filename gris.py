#!/usr/bin/env python3
"""GRIS scene editor."""


import json
import math
import random
import sys
import time
import tkinter as tk
import tkinter.font as tkfont

from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox


WIDTH = 1024
HEIGHT = 768

WORKSPACE = (13, 68, 1007, 757)
TOOLBOX = (26, 81, 269, 739)

EDITOR_FRAME = (404, 80, 992, 518)
EDITOR_VIEW = (423, 99, 974, 502)

EXPANDED_FRAME = (37, 79, 997, 739)
EXPANDED_VIEW = (56, 98, 978, 721)

TRANSPORT = (574, 521, 817, 567)

TOOLS = {
    "create":   (33, 117, 139, 220),
    "delete":   (148, 117, 254, 220),
    "vertex":   (33, 235, 139, 338),
    "observer": (148, 235, 254, 338),
    "load":     (33, 357, 139, 460),
    "paint":    (148, 357, 254, 460),
    "int":      (33, 477, 139, 580),
}

LABELS = {
    "create": "CREATE\nOBJECT",
    "delete": "DELETE",
    "vertex": "EDIT VERTEX",
    "observer": "OBSERVER",
    "load": "LOAD OBJECT",
    "paint": "PAINT ATLAS",
    "int": "INT_MENU",
}

MENUS = {
    "file": (19, 39, 66, 66),
    "edit": (70, 39, 122, 66),
    "view": (132, 39, 189, 66),
    "help": (204, 39, 259, 66),
    "version": (273, 39, 354, 66),
}

CHROME = "#a6a6a6"
PANEL = "#a5a5a5"
BUTTON = "#bcbebd"
HIGHLIGHT = "#d4d6d5"
SHADOW = "#909292"
INK = "#141414"
ACTIVE = "#99ff99"
BLACK = "#080808"

FLOOR_A = "#626062"
FLOOR_B = "#191719"

PALETTE = {
    "Red": "#cb240b",
    "Green": "#438f22",
    "Blue": "#2549b6",
    "Yellow": "#dabd18",
    "Orange": "#da6921",
    "Purple": "#81348e",
    "Brown": "#572b1e",
    "White": "#eeeeee",
    "Gray": "#878787",
    "Black": "#151515",
    "None": None,
}


import os

APP_NAME = "gris.exe"
APP_VERSION = "1.1.0"
APP_IDENTIFIER = "com.gris.editor"

FROZEN = getattr(sys, "frozen", False)


def application_data():
    if not FROZEN:
        return Path(__file__).resolve().parent

    if sys.platform == "darwin":
        return (
            Path.home()
            / "Library"
            / "Application Support"
            / "gris"
        )

    if sys.platform == "win32":
        return Path(
            os.environ.get("APPDATA", str(Path.home()))
        ) / "gris"

    return Path(
        os.environ.get(
            "XDG_DATA_HOME",
            str(Path.home() / ".local" / "share")
        )
    ) / "gris"


APP_DATA = application_data()
SAVES = APP_DATA / "saves"



def clamp(x, a, b):
    return max(a, min(b, x))


def inside(rect, x, y):
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def add(a, b):
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def mul(a, k):
    return a[0] * k, a[1] * k, a[2] * k


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def normalize(v):
    length = math.sqrt(dot(v, v))
    return mul(v, 1 / length) if length > 1e-9 else (0, 1, 0)


def shade(color, amount):
    rgb = tuple(
        clamp(round(int(color[i:i + 2], 16) * amount), 0, 255)
        for i in (1, 3, 5)
    )
    return "#%02x%02x%02x" % rgb


def rotate(v, rotation):
    x, y, z = v
    rx, ry, rz = rotation

    c, s = math.cos(rx), math.sin(rx)
    y, z = y * c - z * s, y * s + z * c

    c, s = math.cos(ry), math.sin(ry)
    x, z = x * c - z * s, x * s + z * c

    c, s = math.cos(rz), math.sin(rz)
    x, y = x * c - y * s, x * s + y * c

    return x, y, z


def inverse_rotate(v, rotation):
    x, y, z = v
    rx, ry, rz = rotation

    c, s = math.cos(-rz), math.sin(-rz)
    x, y = x * c - y * s, x * s + y * c

    c, s = math.cos(-ry), math.sin(-ry)
    x, z = x * c - z * s, x * s + z * c

    c, s = math.cos(-rx), math.sin(-rx)
    y, z = y * c - z * s, y * s + z * c

    return x, y, z


class Mesh:

    def __init__(self, name, vertices, faces, pos=(0, 0, 20),
                 color=None):
        self.name = name
        self.base = [list(v) for v in vertices]
        self.vertices = [v[:] for v in self.base]
        self.faces = [tuple(f) for f in faces]

        self.pos = list(pos)
        self.rotation = [0.0, 0.0, 0.0]
        self.scale = [1.0, 1.0, 1.0]

        self.color = color
        self.outline = None
        self.lit = True

        self.ai = False
        self.phase = random.random() * math.tau
        self.state = 0
        self.timer = 2.0

        self.behavior = None
        self.posture = 0.0
        self.posture_target = 0.0
        self.posture_lock = None
        self.posture_time = 2.5
        self.lean = 0.0
        self.lean_target = 0.0

    def world(self):
        sx, sy, sz = self.scale
        result = []

        for x, y, z in self.vertices:
            point = rotate(
                (x * sx, y * sy, z * sz),
                self.rotation
            )
            result.append(add(point, self.pos))

        return result

    def reset(self):
        self.vertices = [v[:] for v in self.base]

    def init_cone_motion(self):
        self._motion_time = 0.0
        self._motion_lock = self.posture_lock

        self._motion_source = [
            v[:] for v in self.vertices
        ]

        self._motion_blend = 0.0

        self._motion_params = {
            "form": 0.0,
            "height": 1.0,
            "width": 1.0,
            "depth": 1.0,
            "bend_x": 0.0,
            "bend_z": 0.0,
            "curl": 0.0,
            "twist": 0.0,
            "bulge": 0.0,
            "offset": 0.5,
            "skew": 0.0,
            "tip": 0.0,
            "pinch": 0.0,
            "lateral": 0.0,
            "wave": 0.0,
            "attention": 0.0,
            "fold": 0.0,
        }

        self._motion_targets = self._motion_params.copy()

        self._motion_rates = {
            key: random.uniform(0.055, 0.16)
            for key in self._motion_params
        }

        self._motion_timers = {
            key: random.uniform(0.1, 6.0)
            for key in self._motion_params
        }

        self._motion_ranges = {
            "form": (0.0, 1.0),
            "height": (0.42, 1.85),
            "width": (0.52, 1.62),
            "depth": (0.48, 1.68),
            "bend_x": (-1.25, 1.25),
            "bend_z": (-1.15, 1.15),
            "curl": (-1.15, 1.15),
            "twist": (-1.5, 1.5),
            "bulge": (-0.30, 0.65),
            "offset": (0.14, 0.90),
            "skew": (-0.48, 0.48),
            "tip": (-0.70, 0.70),
            "pinch": (-0.40, 0.42),
            "lateral": (-0.65, 0.65),
            "wave": (-0.32, 0.32),
            "attention": (-0.20, 0.62),
            "fold": (-0.65, 0.65),
        }

        self._motion_event = random.uniform(4.0, 9.0)

    def change_cone_motion(self):
        p = self._motion_targets

        choice = random.random()

        if choice < 0.14:
            p["height"] = random.uniform(1.25, 1.85)
            p["width"] = random.uniform(0.55, 0.85)
            p["depth"] = random.uniform(0.55, 0.90)
            p["tip"] = random.uniform(0.15, 0.65)

        elif choice < 0.28:
            p["height"] = random.uniform(0.42, 0.72)
            p["width"] = random.uniform(1.15, 1.58)
            p["depth"] = random.uniform(1.1, 1.6)
            p["bulge"] = random.uniform(0.1, 0.5)

        elif choice < 0.42:
            p["curl"] = random.choice((-1, 1)) * random.uniform(
                0.7, 1.15
            )

            p["twist"] = random.uniform(-1.25, 1.25)
            p["bend_x"] = random.uniform(-1.1, 1.1)
            p["bend_z"] = random.uniform(-1.0, 1.0)

        elif choice < 0.56:
            p["bulge"] = random.uniform(0.38, 0.65)
            p["pinch"] = random.uniform(-0.38, -0.08)
            p["offset"] = random.uniform(0.18, 0.82)

        elif choice < 0.70:
            p["attention"] = random.uniform(0.32, 0.62)
            p["height"] = random.uniform(0.8, 1.45)
            p["skew"] = random.uniform(-0.30, 0.30)

        elif choice < 0.84:
            p["fold"] = random.uniform(-0.65, 0.65)
            p["wave"] = random.uniform(-0.32, 0.32)
            p["lateral"] = random.uniform(-0.65, 0.65)

        elif choice < 0.95:
            p["form"] = random.uniform(0.1, 0.9)
            p["height"] = random.uniform(0.7, 1.4)
            p["bend_x"] = random.uniform(-0.9, 0.9)
            p["twist"] = random.uniform(-0.9, 0.9)

        else:
            p["form"] = 1.0
            p["height"] = 1.0
            p["width"] = 1.0
            p["depth"] = 1.0

            for key in (
                "bend_x", "bend_z", "curl",
                "twist", "bulge", "skew",
                "tip", "pinch", "lateral",
                "wave", "attention", "fold"
            ):
                p[key] = 0.0

            for key in self._motion_timers:
                self._motion_timers[key] = random.uniform(
                    10.0, 17.0
                )

    def cone_target(self, index):
        segments = 28
        rings = (len(self.base) - 1) // segments

        if index == 0:
            return (0.0, 2.65, 0.0), 1.0, 0.0

        ring = (index - 1) // segments
        segment = (index - 1) % segments

        fraction = (ring + 1) / max(1, rings)
        theta = math.tau * segment / segments

        radius = fraction * 1.12

        return (
            (
                math.cos(theta) * radius,
                2.65 * (1.0 - fraction),
                math.sin(theta) * radius
            ),
            1.0 - fraction,
            theta
        )

    def animate_cone(self, dt, camera):
        if not self.base:
            return

        if (
            not hasattr(self, "_motion_params")
            or len(self._motion_source) != len(self.base)
        ):
            self.init_cone_motion()

        dt = min(dt, 0.12)
        self._motion_time += dt

        t = self._motion_time

        if self._motion_lock != self.posture_lock:
            self._motion_source = [
                v[:] for v in self.vertices
            ]

            self._motion_lock = self.posture_lock
            self._motion_blend = 0.0

        manual = self.posture_lock is not None

        if not manual:
            self._motion_event -= dt

            if self._motion_event <= 0:
                self.change_cone_motion()

                self._motion_event = random.uniform(
                    6.5, 16.0
                )

            for key in self._motion_params:
                self._motion_timers[key] -= dt

                if self._motion_timers[key] <= 0:
                    low, high = self._motion_ranges[key]

                    if key == "form":
                        self._motion_targets[key] = random.uniform(
                            0.04, 0.96
                        )

                        self._motion_timers[key] = random.uniform(
                            15.0, 38.0
                        )

                    else:
                        self._motion_targets[key] = random.uniform(
                            low, high
                        )

                        self._motion_timers[key] = random.uniform(
                            7.0, 24.0
                        )

                    self._motion_rates[key] = random.uniform(
                        0.045, 0.145
                    )

                current = self._motion_params[key]
                target = self._motion_targets[key]

                rate = self._motion_rates[key]

                self._motion_params[key] += (
                    target - current
                ) * (1 - math.exp(-rate * dt))

        duration = 16.0 if manual else 5.5

        self._motion_blend = min(
            1.0,
            self._motion_blend + dt / duration
        )

        progress = self._motion_blend

        mix = progress * progress * (
            3.0 - 2.0 * progress
        )

        params = self._motion_params

        dx = camera[0] - self.pos[0]
        dz = camera[2] - self.pos[2]

        distance = math.hypot(dx, dz) or 1.0

        dx /= distance
        dz /= distance

        vertices = []

        for i, original in enumerate(self.base):
            x, y, z = original

            cone, h, theta = self.cone_target(i)

            if manual:
                if self.posture_lock >= 0.5:
                    goal = cone
                else:
                    goal = original

            else:
                form = params["form"]

                form += (
                    math.sin(h * 4.2 + t * 0.13)
                    * 0.025
                )

                form = clamp(form, 0.0, 1.0)

                rx = x + (cone[0] - x) * form
                ry = y + (cone[1] - y) * form
                rz = z + (cone[2] - z) * form

                flexibility = h * h

                offset = params["offset"]

                bulge = math.exp(
                    -((h - offset) ** 2) / 0.055
                )

                pinch = math.sin(math.pi * h)

                radial = (
                    1.0
                    + bulge * params["bulge"]
                    + pinch * params["pinch"]
                )

                radial = clamp(radial, 0.28, 1.95)

                rx *= radial * params["width"]
                rz *= radial * params["depth"]
                ry *= params["height"]

                twist = params["twist"] * h

                c = math.cos(twist)
                s = math.sin(twist)

                rx, rz = (
                    rx * c - rz * s,
                    rx * s + rz * c
                )

                curl = params["curl"]

                rx += (
                    math.sin(math.pi * h)
                    * curl * 0.72
                )

                ry -= (
                    abs(curl)
                    * flexibility
                    * 0.43
                )

                rx += params["bend_x"] * flexibility
                rz += params["bend_z"] * flexibility

                rx += (
                    dx
                    * params["attention"]
                    * flexibility
                )

                rz += (
                    dz
                    * params["attention"]
                    * flexibility
                )

                rx += params["skew"] * h

                rz += (
                    params["lateral"]
                    * math.sin(math.pi * h)
                )

                ry += params["tip"] * h ** 3

                ry += (
                    params["fold"]
                    * math.sin(theta + h * 2.6)
                    * pinch
                    * 0.48
                )

                rx += (
                    params["wave"]
                    * math.sin(h * 5.3 + t * 0.21)
                    * pinch
                )

                rz += (
                    params["wave"]
                    * math.cos(h * 4.7 + t * 0.17)
                    * pinch
                )

                ripple = (
                    math.sin(theta * 2 + t * 0.29 + h * 3)
                    * 0.025
                    + math.cos(theta * 3 - t * 0.18)
                    * 0.015
                )

                rx += ripple * (1 - h) * math.cos(theta)
                rz += ripple * (1 - h) * math.sin(theta)

                goal = (rx, ry, rz)

            source = self._motion_source[i]

            vertices.append([
                source[axis] + (
                    goal[axis] - source[axis]
                ) * mix
                for axis in range(3)
            ])

        minimum = min(v[1] for v in vertices)

        for vertex in vertices:
            vertex[1] -= minimum
            vertex[1] += 0.012

        self.vertices = vertices

        self.posture = (
            self.posture_lock
            if manual
            else self._motion_params["form"]
        )

    def animate(self, dt, camera):
        if self.behavior == "cone":
            self.animate_cone(dt, camera)
            return

        if not self.base:
            return

        self.phase += dt
        self.timer -= dt

        if self.timer <= 0:
            self.state = random.randrange(4)
            self.timer = random.uniform(1.8, 4.2)

        t = self.phase

        dx = camera[0] - self.pos[0]
        dz = camera[2] - self.pos[2]

        distance = math.hypot(dx, dz) or 1
        dx /= distance
        dz /= distance

        bottom = min(v[1] for v in self.base)
        top = max(v[1] for v in self.base)
        height = max(0.01, top - bottom)

        for i, (x, y, z) in enumerate(self.base):
            h = (y - bottom) / height
            bend = h * h

            wave = math.sin(t * 2.2 + h)
            ripple = math.sin(t * 3.1 + i * 0.6)

            size = 1 + ripple * 0.025
            stretch = 1 + wave * 0.035

            bx = bz = twist = 0.0

            if self.state == 0:
                bx = dx * bend * height * 0.26
                bz = dz * bend * height * 0.26

            elif self.state == 1:
                size *= 0.85 + wave * 0.13
                stretch *= 0.91 + wave * 0.08

            elif self.state == 2:
                twist = math.sin(t * 1.8) * h * 0.75

            else:
                bx = math.sin(t) * bend * height * 0.3
                bz = math.cos(t) * bend * height * 0.2

            c = math.cos(twist)
            s = math.sin(twist)

            target = (
                (x * c - z * s) * size + bx,
                bottom + (y - bottom) * stretch,
                (x * s + z * c) * size + bz,
            )

            rate = min(1, dt * 5)

            for axis in range(3):
                current = self.vertices[i][axis]

                self.vertices[i][axis] += (
                    target[axis] - current
                ) * rate

    def serialize(self):
        return {
            "name": self.name,
            "verts": self.base,
            "faces": self.faces,
            "pos": self.pos,
            "rotation": self.rotation,
            "scale": self.scale,
            "color": self.color,
            "outline": self.outline,
            "lit": self.lit,
            "ai_enabled": self.ai,
            "behavior": self.behavior,
            "posture": self.posture,
            "posture_lock": self.posture_lock,
        }

    @classmethod
    def deserialize(cls, data):
        raw = data.get("rest_verts", data["verts"])

        vertices = [
            tuple(float(n) for n in v[:3])
            for v in raw
        ]

        if not vertices or any(
            len(v) != 3 or not all(math.isfinite(n) for n in v)
            for v in vertices
        ):
            raise ValueError("Invalid vertices.")

        faces = []

        for face in data["faces"]:
            if face and isinstance(face[0], list):
                face = face[0]

            indices = tuple(int(i) for i in face)

            if len(indices) >= 3 and all(
                0 <= i < len(vertices) for i in indices
            ):
                faces.append(indices)

        if not faces:
            raise ValueError("Invalid faces.")

        obj = cls(
            data.get("name", "Object"),
            vertices,
            faces,
            data.get("pos", (0, 0, 20)),
            data.get("color")
        )

        obj.rotation = list(data.get(
            "rotation",
            (0, data.get("rot_y", 0), 0)
        ))

        obj.scale = list(data.get("scale", (1, 1, 1)))
        obj.outline = data.get("outline")
        obj.lit = data.get("lit", True)
        obj.ai = data.get("ai_enabled", False)
        obj.behavior = data.get("behavior")
        obj.posture = clamp(float(data.get("posture", 0)), 0, 1)
        obj.posture_lock = data.get("posture_lock")
        obj.posture_target = obj.posture

        return obj


def cube(pos=(0, 0, 20), size=1.6):
    h = size / 2

    vertices = [
        (-h, 0, -h), (h, 0, -h),
        (h, 0, h), (-h, 0, h),
        (-h, size, -h), (h, size, -h),
        (h, size, h), (-h, size, h),
    ]

    faces = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]

    return Mesh("Cube", vertices, faces, pos)


def cone(pos=(0, 0, 20), radius=1, height=2):
    n = 32

    vertices = [
        (
            math.cos(math.tau * i / n) * radius,
            0,
            math.sin(math.tau * i / n) * radius,
        )
        for i in range(n)
    ]

    vertices.append((0, height, 0))

    faces = [
        (i, (i + 1) % n, n)
        for i in range(n)
    ]

    faces.append(tuple(range(n)))

    return Mesh("Cone", vertices, faces, pos)


def ellipsoid(pos, rx, ry, rz, name="Sphere", color=None):
    rings = 10
    segments = 18

    vertices = []
    faces = []

    for row in range(rings + 1):
        a = math.pi * row / rings

        for col in range(segments):
            b = math.tau * col / segments

            vertices.append((
                rx * math.sin(a) * math.cos(b),
                ry * (1 - math.cos(a)),
                rz * math.sin(a) * math.sin(b),
            ))

    for row in range(rings):
        for col in range(segments):
            a = row * segments + col
            b = row * segments + (col + 1) % segments

            faces.append((
                a, b,
                b + segments,
                a + segments
            ))

    return Mesh(name, vertices, faces, pos, color)


def primitive(kind, pos):
    if kind == "Cube":
        return cube(pos)

    if kind == "Cone":
        return cone(pos)

    if kind == "Sphere":
        return ellipsoid(pos, 1, 1, 1)

    if kind == "Oval":
        return ellipsoid(pos, 0.7, 1.5, 0.7, "Oval")

    if kind == "Square":
        vertices = [
            (-1, 0.01, -1),
            (1, 0.01, -1),
            (1, 0.01, 1),
            (-1, 0.01, 1),
        ]

    elif kind == "Triangle":
        vertices = [
            (-1, 0.01, -0.8),
            (1, 0.01, -0.8),
            (0, 0.01, 1),
        ]

    else:
        vertices = [
            (
                math.cos(math.tau * i / 32),
                0.01,
                math.sin(math.tau * i / 32)
            )
            for i in range(32)
        ]

    return Mesh(
        kind, vertices,
        [tuple(range(len(vertices)))],
        pos
    )


def palm_oval(start, end, radius, thickness, color,
              curve=0.0, name="Leaf"):
    direction = sub(end, start)
    length = math.sqrt(dot(direction, direction))

    if length < 0.001:
        length = 0.001

    axis = normalize(direction)

    horizontal = cross((0, 1, 0), axis)

    if dot(horizontal, horizontal) < 0.0001:
        horizontal = (1, 0, 0)

    horizontal = normalize(horizontal)
    vertical = normalize(cross(axis, horizontal))

    vertices = []
    faces = []

    rings = 9
    segments = 10

    for row in range(rings + 1):
        phi = math.pi * row / rings

        u = (1 - math.cos(phi)) * 0.5

        profile = math.sin(phi) ** 0.88

        center = mul(direction, u)

        bend = curve * math.sin(math.pi * u)

        center = (
            center[0],
            center[1] + bend,
            center[2]
        )

        for col in range(segments):
            theta = math.tau * col / segments

            side = (
                math.cos(theta)
                * radius
                * profile
            )

            up = (
                math.sin(theta)
                * thickness
                * profile
            )

            point = add(
                center,
                add(
                    mul(horizontal, side),
                    mul(vertical, up)
                )
            )

            vertices.append(point)

    for row in range(rings):
        for col in range(segments):
            a = row * segments + col
            b = row * segments + (col + 1) % segments

            faces.append((
                a,
                b,
                b + segments,
                a + segments
            ))

    obj = Mesh(
        name,
        vertices,
        faces,
        start,
        color
    )

    obj.lit = True

    return obj


def palm_tree(x, z, height, size, seed):
    rng = random.Random(seed)

    trunk = ellipsoid(
        (x, 0, z),
        0.79 * size,
        height * 0.5,
        0.72 * size,
        "Trunk",
        "#54291c"
    )

    objects = [trunk]

    greens = (
        "#39891d",
        "#489524",
        "#55a02b",
        "#3d8b20",
        "#5ba431",
        "#418d21",
        "#37821c",
        "#509926",
    )

    if seed == 23:
        directions = [
            (-6.9, -0.9,  0.8),
            (-5.7,  0.7,  2.4),
            (-4.3, -1.7, -2.4),
            (-1.5,  2.9,  0.3),
            ( 1.9,  2.8,  1.0),
            ( 4.3,  0.8,  2.7),
            ( 5.6, -1.0, -1.0),
            ( 1.1, -1.2, -5.1),
        ]

    else:
        directions = [
            (-4.8,  0.5,  1.4),
            (-3.8, -0.9, -2.2),
            (-1.7,  2.9,  0.5),
            ( 1.0,  2.0,  2.1),
            ( 3.7,  1.2,  0.3),
            ( 6.3, -1.0,  0.6),
            ( 4.1, -1.3, -2.5),
            ( 1.3, -0.5, -5.1),
        ]

    crown = (
        x,
        height * 0.91,
        z
    )

    for i, (dx, dy, dz) in enumerate(directions):
        start = (
            crown[0] + rng.uniform(-0.21, 0.21),
            crown[1] + rng.uniform(-0.25, 0.18),
            crown[2] + rng.uniform(-0.19, 0.19)
        )

        target = (
            crown[0] + dx * size,
            crown[1] + dy * size,
            crown[2] + dz * size
        )

        color = greens[(i + seed) % len(greens)]

        radius = rng.uniform(0.39, 0.72) * size
        thickness = rng.uniform(0.31, 0.62) * size

        if i in (0, 2, 4, 6):
            midpoint = (
                start[0] + (target[0] - start[0]) * 0.53,
                max(start[1], target[1]) + rng.uniform(0.6, 1.6) * size,
                start[2] + (target[2] - start[2]) * 0.53,
            )

            overlap = mul(sub(midpoint, start), 0.12)

            objects.append(
                palm_oval(
                    start,
                    add(midpoint, overlap),
                    radius,
                    thickness,
                    color,
                    curve=0.07 * size
                )
            )

            objects.append(
                palm_oval(
                    sub(midpoint, overlap),
                    target,
                    radius * 0.87,
                    thickness * 0.88,
                    greens[(i + seed + 1) % len(greens)],
                    curve=0.10 * size
                )
            )

        else:
            objects.append(
                palm_oval(
                    start,
                    target,
                    radius,
                    thickness,
                    color,
                    curve=rng.uniform(0.03, 0.25) * size
                )
            )

    return objects

def reference_cone():
    n = 28

    vertices = [(-2.0, 0.05, 0)]
    faces = []

    sections = [
        (-0.7, 0.55, 0.46),
        (0.5, 1.05, 0.93),
        (1.1, 1.08, 1.03),
        (1.55, 0.93, 0.87),
        (1.85, 0.67, 0.58),
        (1.97, 0.37, 0.25),
    ]

    for x, center, radius in sections:
        for i in range(n):
            a = math.tau * i / n

            vertices.append((
                x,
                max(0.015, center + math.cos(a) * radius),
                math.sin(a) * radius
            ))

    for i in range(n):
        faces.append((0, 1 + i, 1 + (i + 1) % n))

    for row in range(len(sections) - 1):
        for i in range(n):
            a = 1 + row * n + i
            b = 1 + row * n + (i + 1) % n

            faces.append((a, b, b + n, a + n))

    last = 1 + (len(sections) - 1) * n
    faces.append(tuple(range(last, last + n)))

    obj = Mesh(
        "Cone",
        vertices,
        faces,
        (0.2, 0, 20),
        "#d52b0c"
    )

    obj.ai = True
    obj.behavior = "cone"
    obj.posture_time = 3.5

    return obj


def reference_scene():
    objects = []

    objects.extend(palm_tree(-5.1, 25.2, 7.1, 1.0, 23))
    objects.extend(palm_tree(-2.0, 25.8, 5.6, 0.86, 46))
    objects.append(reference_cone())

    return objects


class Camera:

    def __init__(self):
        self.home()

    def home(self, interior=False):
        self.pos = (0, 2.4, 0)
        self.yaw = 0.0
        self.pitch = 0.0
        self.top = False

        if interior:
            self.pos = (0, 1.7, 6)
            self.pitch = -0.05

    def basis(self):
        if self.top:
            return (
                (0, -1, 0),
                (1, 0, 0),
                (0, 0, 1)
            )

        cp = math.cos(self.pitch)

        forward = (
            math.sin(self.yaw) * cp,
            math.sin(self.pitch),
            math.cos(self.yaw) * cp
        )

        right = normalize(cross((0, 1, 0), forward))
        up = cross(forward, right)

        return forward, right, up

    def orbit(self, dx, dy):
        if self.top:
            self.pan(-dx * 0.05, dy * 0.05)
            return

        direction = self.basis()[0]
        target = add(self.pos, mul(direction, 20))

        self.yaw += dx * 0.007
        self.pitch = clamp(
            self.pitch - dy * 0.007,
            -1.48, 1.3
        )

        direction = self.basis()[0]
        self.pos = sub(target, mul(direction, 20))

    def pan(self, x, y):
        _, right, up = self.basis()

        self.pos = add(
            self.pos,
            add(mul(right, x), mul(up, y))
        )

    def zoom(self, amount):
        if self.top:
            x, y, z = self.pos
            self.pos = (x, clamp(y - amount, 3, 80), z)
        else:
            self.pos = add(
                self.pos,
                mul(self.basis()[0], amount)
            )


def clip_floor(points, above):
    result = []

    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]

        a_in = a[1] >= 0 if above else a[1] <= 0
        b_in = b[1] >= 0 if above else b[1] <= 0

        if a_in:
            result.append(a)

        if a_in != b_in:
            t = -a[1] / (b[1] - a[1])

            result.append((
                a[0] + (b[0] - a[0]) * t,
                0.0,
                a[2] + (b[2] - a[2]) * t
            ))

    return result


import os
import pygame


import moderngl
import numpy as np

from types import SimpleNamespace


UI_VERTEX = """
#version 330

out vec2 uv;

void main() {
    vec2 p = vec2(
        float((gl_VertexID << 1) & 2),
        float(gl_VertexID & 2)
    );

    uv = vec2(p.x, 1.0 - p.y);
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

UI_FRAGMENT = """
#version 330

uniform sampler2D image;
in vec2 uv;
out vec4 frag;

void main() {
    frag = texture(image, uv);
}
"""

SCENE_VERTEX = """
#version 330

in vec3 position;
in vec3 color;

uniform vec3 camera;
uniform vec3 right_axis;
uniform vec3 up_axis;
uniform vec3 forward_axis;

uniform vec2 dimensions;
uniform vec2 center;
uniform float focal;

out vec3 face_color;

void main() {
    vec3 relative = position - camera;

    float x = dot(relative, right_axis);
    float y = dot(relative, up_axis);
    float z = dot(relative, forward_axis);

    float near_plane = 0.08;
    float far_plane = 500.0;

    float a = (far_plane + near_plane)
            / (far_plane - near_plane);

    float b = -2.0 * far_plane * near_plane
            / (far_plane - near_plane);

    gl_Position = vec4(
        x * 2.0 * focal / dimensions.x
            + (2.0 * center.x / dimensions.x - 1.0) * z,

        y * 2.0 * focal / dimensions.y
            + (1.0 - 2.0 * center.y / dimensions.y) * z,

        a * z + b,

        z
    );

    face_color = color;
}
"""

SCENE_FRAGMENT = """
#version 330

in vec3 face_color;
out vec4 frag;

void main() {
    frag = vec4(face_color, 1.0);
}
"""


def rgb(color):
    return tuple(
        int(color[i:i + 2], 16) / 255.0
        for i in (1, 3, 5)
    )


def inside_rect(rect, point):
    return inside(rect, *point)


class RetinaWindow:

    OPENGL = 0x00000002
    SHOWN = 0x00000004
    BORDERLESS = 0x00000010
    ALLOW_HIGHDPI = 0x00002000

    CENTERED = 0x2FFF0000

    def __init__(self, width, height):
        import ctypes
        import pygame.base

        self.ctypes = ctypes

        self.lib = ctypes.CDLL(
            pygame.base.__file__
        )

        self.handle = None
        self.context = None

        ptr = ctypes.c_void_p
        integer = ctypes.c_int
        uint = ctypes.c_uint32
        string = ctypes.c_char_p
        intptr = ctypes.POINTER(integer)

        def bind(name, result, *args):
            fn = getattr(self.lib, name)
            fn.restype = result
            fn.argtypes = list(args)
            return fn

        self._error = bind(
            "SDL_GetError",
            string
        )

        self._hint = bind(
            "SDL_SetHint",
            integer,
            string, string
        )

        self._create = bind(
            "SDL_CreateWindow",
            ptr,
            string,
            integer, integer,
            integer, integer,
            uint
        )

        self._destroy = bind(
            "SDL_DestroyWindow",
            None,
            ptr
        )

        self._create_context = bind(
            "SDL_GL_CreateContext",
            ptr,
            ptr
        )

        self._delete_context = bind(
            "SDL_GL_DeleteContext",
            None,
            ptr
        )

        self._make_current = bind(
            "SDL_GL_MakeCurrent",
            integer,
            ptr, ptr
        )

        self._swap = bind(
            "SDL_GL_SwapWindow",
            None,
            ptr
        )

        self._swap_interval = bind(
            "SDL_GL_SetSwapInterval",
            integer,
            integer
        )

        self._drawable = bind(
            "SDL_GL_GetDrawableSize",
            None,
            ptr, intptr, intptr
        )

        self._size = bind(
            "SDL_GetWindowSize",
            None,
            ptr, intptr, intptr
        )

        self._flags = bind(
            "SDL_GetWindowFlags",
            uint,
            ptr
        )

        self._get_position = bind(
            "SDL_GetWindowPosition",
            None,
            ptr, intptr, intptr
        )

        self._set_position = bind(
            "SDL_SetWindowPosition",
            None,
            ptr, integer, integer
        )

        self._mouse = bind(
            "SDL_GetMouseState",
            uint,
            intptr, intptr
        )

        self._title = bind(
            "SDL_SetWindowTitle",
            None,
            ptr, string
        )

        self._minimize = bind(
            "SDL_MinimizeWindow",
            None,
            ptr
        )

        self._raise = bind(
            "SDL_RaiseWindow",
            None,
            ptr
        )

        self._hint(
            b"SDL_VIDEO_HIGHDPI_DISABLED",
            b"0"
        )

        flags = (
            self.OPENGL
            | self.SHOWN
            | self.BORDERLESS
            | self.ALLOW_HIGHDPI
        )

        self.handle = self._create(
            b"gris.exe",
            self.CENTERED,
            self.CENTERED,
            width,
            height,
            flags
        )

        if not self.handle:
            raise RuntimeError(
                "SDL_CreateWindow: " + self.error()
            )

        self.context = self._create_context(
            self.handle
        )

        if not self.context:
            error = self.error()
            self.close()

            raise RuntimeError(
                "SDL_GL_CreateContext: " + error
            )

        if self._make_current(
            self.handle,
            self.context
        ) != 0:
            error = self.error()
            self.close()

            raise RuntimeError(
                "SDL_GL_MakeCurrent: " + error
            )

        self._swap_interval(1)
        self._raise(self.handle)

        pygame.event.pump()

        print()
        print("GRIS — Native SDL window")
        print("------------------------")
        print("Window size:", self.logical_size())
        print("Drawable size:", self.drawable_size())
        print(
            "SDL high-DPI flag:",
            bool(self._flags(self.handle) & self.ALLOW_HIGHDPI)
        )

    def error(self):
        raw = self._error()

        return (
            raw.decode("utf-8", errors="replace")
            if raw else "Unknown SDL error"
        )

    def logical_size(self):
        ct = self.ctypes

        w = ct.c_int()
        h = ct.c_int()

        self._size(
            self.handle,
            ct.byref(w),
            ct.byref(h)
        )

        return w.value, h.value

    def drawable_size(self):
        ct = self.ctypes

        w = ct.c_int()
        h = ct.c_int()

        self._drawable(
            self.handle,
            ct.byref(w),
            ct.byref(h)
        )

        return w.value, h.value

    def mouse_position(self):
        ct = self.ctypes

        x = ct.c_int()
        y = ct.c_int()

        self._mouse(
            ct.byref(x),
            ct.byref(y)
        )

        return x.value, y.value

    def position(self):
        ct = self.ctypes

        x = ct.c_int()
        y = ct.c_int()

        self._get_position(
            self.handle,
            ct.byref(x),
            ct.byref(y)
        )

        return x.value, y.value

    def move(self, x, y):
        self._set_position(
            self.handle,
            round(x),
            round(y)
        )

    def title(self, title):
        self._title(
            self.handle,
            title.encode("utf-8")
        )

    def minimize(self):
        self._minimize(self.handle)

    def flip(self):
        self._swap(self.handle)

    def close(self):
        if self.context:
            self._delete_context(self.context)
            self.context = None

        if self.handle:
            self._destroy(self.handle)
            self.handle = None


def configure_retina():
    if sys.platform != "darwin":
        return None

    if os.environ.get("GRIS_DISABLE_RETINA") == "1":
        print("Retina: disabled by environment")
        return None

    import ctypes
    import ctypes.util

    try:
        objc = ctypes.CDLL(
            ctypes.util.find_library("objc")
        )

        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.objc_getClass.restype = ctypes.c_void_p

        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p

        address = ctypes.cast(
            objc.objc_msgSend,
            ctypes.c_void_p
        ).value

        ptr = ctypes.c_void_p
        boolean = ctypes.c_bool

        def selector(name):
            return objc.sel_registerName(
                name.encode("ascii")
            )

        def send(obj, name, result=ptr, types=(), args=()):
            signature = ctypes.CFUNCTYPE(
                result,
                ptr,
                ptr,
                *types
            )

            return signature(address)(
                obj,
                selector(name),
                *args
            )

        def responds(obj, name):
            return send(
                obj,
                "respondsToSelector:",
                boolean,
                (ptr,),
                (selector(name),)
            )

        cls = objc.objc_getClass(b"NSOpenGLContext")

        if not cls:
            print("Retina: NSOpenGLContext unavailable")
            return None

        context = send(cls, "currentContext")

        if not context:
            print("Retina: no current Cocoa OpenGL context")
            return None

        view = send(context, "view")

        if not view:
            print("Retina: OpenGL view unavailable")
            return None

        window = send(view, "window")

        if not window:
            print("Retina: Cocoa window unavailable")
            return None

        backing = send(
            window,
            "backingScaleFactor",
            ctypes.c_double
        )

        print("Display backing scale:", backing)

        if backing <= 1.0:
            print("Retina: display reports a 1x backing scale")
            return None

        if not responds(view, "setWantsBestResolutionOpenGLSurface:"):
            print("Retina: unsupported OpenGL view")
            return None

        send(
            view,
            "setWantsBestResolutionOpenGLSurface:",
            None,
            (boolean,),
            (True,)
        )

        send(context, "update", None)
        send(context, "makeCurrentContext", None)

        enabled = send(
            view,
            "wantsBestResolutionOpenGLSurface",
            boolean
        )

        print("High-resolution OpenGL surface requested:", enabled)

        if not enabled:
            return None

        return float(backing)

    except Exception as error:
        print("Retina request failed:", error)
        return None


def drawable_size():
    """Read the actual SDL OpenGL drawable dimensions."""

    if sys.platform != "darwin":
        return None

    import ctypes
    import pygame.base

    try:
        library = ctypes.CDLL(pygame.base.__file__)

        current = library.SDL_GL_GetCurrentWindow
        current.argtypes = []
        current.restype = ctypes.c_void_p

        size = library.SDL_GL_GetDrawableSize

        size.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int)
        ]

        size.restype = None

        window = current()

        if not window:
            return None

        width = ctypes.c_int()
        height = ctypes.c_int()

        size(
            window,
            ctypes.byref(width),
            ctypes.byref(height)
        )

        if width.value <= 0 or height.value <= 0:
            return None

        return width.value, height.value

    except (AttributeError, OSError):
        return None


def find_gris_font():
    directory = Path(__file__).resolve().parent

    resources = Path(
        getattr(sys, "_MEIPASS", directory)
    )

    bundled_fonts = (
        resources / "fonts" / "Century Gothic.ttf",
        resources / "fonts" / "CenturyGothic.ttf",
        resources / "fonts" / "GOTHIC.TTF",
        resources / "fonts" / "GRIS-Regular.ttf",
    )

    for font_path in bundled_fonts:
        if font_path.is_file():
            return str(font_path)

    font_dir = resources / "fonts"

    if font_dir.is_dir():
        for font_path in sorted(font_dir.iterdir()):
            if font_path.suffix.lower() in (".ttf", ".otf"):
                return str(font_path)

    candidates = [
        directory / "CenturyGothic.ttf",
        directory / "Century Gothic.ttf",
        directory / "GOTHIC.TTF",
        directory / "fonts" / "CenturyGothic.ttf",
        directory / "fonts" / "GOTHIC.TTF",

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
    ]

    for file in candidates:
        if file.is_file():
            return str(file)

    for family in (
        "centurygothic",
        "avenir",
        "avenirnext",
        "futura",
        "optima",
        "helveticaneue",
        "helvetica",
        "arial"
    ):
        result = pygame.font.match_font(
            family,
            bold=False,
            italic=False
        )

        if result:
            return result

    return None


class Canvas:
    """Compatibility layer for the existing GRIS artwork."""

    def __init__(self, app):
        self.app = app
        self.target = None
        self.items = []
        self.offset = (0, 0)

    def clear(self):
        self.items.clear()

    def add(self, kind, coords, options):
        tags = options.get("tags", ())

        if isinstance(tags, str):
            tags = (tags,)

        self.items.append([
            kind,
            tuple(coords),
            dict(options),
            tuple(tags)
        ])

        return len(self.items)

    def create_rectangle(self, *coords, **kw):
        return self.add("rect", coords, kw)

    def create_polygon(self, *coords, **kw):
        return self.add("poly", coords, kw)

    def create_oval(self, *coords, **kw):
        return self.add("oval", coords, kw)

    def create_line(self, *coords, **kw):
        return self.add("line", coords, kw)

    def create_arc(self, *coords, **kw):
        return self.add("arc", coords, kw)

    def create_text(self, *coords, **kw):
        return self.add("text", coords, kw)

    def itemconfigure(self, tag, **options):
        changed = False

        for kind, coords, kw, tags in self.items:
            if tag in tags:
                kw.update(options)
                changed = True

        if changed:
            self.app.chrome_dirty = True

    def draw(self, surface):
        ss = 4

        width, height = WIDTH, HEIGHT
        output_size = surface.get_size()

        target = pygame.Surface(
            (width * ss, height * ss),
            pygame.SRCALPHA,
            32
        )

        # Supersample over the existing background to avoid
        # dark fringes on antialiased edges.
        opaque = surface.get_at((0, 0)).a == 255

        if opaque:
            pygame.transform.scale(
                surface,
                target.get_size(),
                target
            )
        else:
            target.fill((0, 0, 0, 0))

        def scale_point(x, y):
            return round(x * ss), round(y * ss)

        for kind, coords, kw, tags in self.items:
            if kw.get("state") == "hidden":
                continue

            fill = kw.get("fill")
            outline = kw.get("outline")

            thickness = max(
                1,
                round(float(kw.get("width", 1)) * ss)
            )

            if kind in ("rect", "oval", "arc"):
                x0, y0, x1, y1 = coords

                box = pygame.Rect(
                    round(x0 * ss),
                    round(y0 * ss),
                    max(1, round((x1 - x0) * ss)),
                    max(1, round((y1 - y0) * ss))
                )

            if kind == "rect":
                if fill:
                    pygame.draw.rect(target, fill, box)

                if outline:
                    dash = kw.get("dash")

                    if dash:
                        length = max(1, round(dash[0] * ss))
                        gap = max(1, round(dash[1] * ss))

                        for x in range(
                            box.left,
                            box.right,
                            length + gap
                        ):
                            for y in (box.top, box.bottom):
                                pygame.draw.line(
                                    target, outline,
                                    (x, y),
                                    (min(x + length, box.right), y),
                                    thickness
                                )

                        for y in range(
                            box.top,
                            box.bottom,
                            length + gap
                        ):
                            for x in (box.left, box.right):
                                pygame.draw.line(
                                    target, outline,
                                    (x, y),
                                    (x, min(y + length, box.bottom)),
                                    thickness
                                )
                    else:
                        pygame.draw.rect(
                            target,
                            outline,
                            box,
                            thickness
                        )

            elif kind == "oval":
                if fill:
                    pygame.draw.ellipse(target, fill, box)

                if outline:
                    pygame.draw.ellipse(
                        target,
                        outline,
                        box,
                        thickness
                    )

            elif kind == "arc":
                cx = (x0 + x1) * ss / 2
                cy = (y0 + y1) * ss / 2

                rx = (x1 - x0) * ss / 2
                ry = (y1 - y0) * ss / 2

                start = kw.get("start", 0)
                extent = kw.get("extent", 90)

                points = [(round(cx), round(cy))]

                steps = max(64, round(abs(extent) * 1.2))

                for i in range(steps + 1):
                    angle = math.radians(
                        start + extent * i / steps
                    )

                    points.append((
                        round(cx + math.cos(angle) * rx),
                        round(cy - math.sin(angle) * ry)
                    ))

                if fill:
                    pygame.draw.polygon(
                        target,
                        fill,
                        points
                    )

                if outline:
                    pygame.draw.lines(
                        target,
                        outline,
                        True,
                        points,
                        thickness
                    )

            elif kind in ("poly", "line"):
                points = [
                    scale_point(x, y)
                    for x, y in zip(
                        coords[::2],
                        coords[1::2]
                    )
                ]

                if kind == "poly":
                    if fill and len(points) >= 3:
                        pygame.draw.polygon(
                            target,
                            fill,
                            points
                        )

                    if outline and len(points) >= 3:
                        pygame.draw.polygon(
                            target,
                            outline,
                            points,
                            thickness
                        )

                elif fill and len(points) >= 2:
                    pygame.draw.lines(
                        target,
                        fill,
                        False,
                        points,
                        thickness
                    )

            elif kind == "text":
                x, y = coords

                original = kw.get("font")

                if original is None:
                    original = self.app.font(16)

                size, style = self.app.font_specs.get(
                    id(original),
                    (16, "normal")
                )

                font = self.app.hd_font(
                    size,
                    style,
                    ss
                )

                text = str(kw.get("text", ""))
                lines = text.splitlines() or [""]

                spacing = round(size * 1.12 * ss)

                for i, line in enumerate(lines):
                    if not line:
                        continue

                    image = font.render(
                        line,
                        True,
                        fill or INK
                    )

                    bounds = image.get_bounding_rect(
                        min_alpha=8
                    )

                    if bounds.width and bounds.height:
                        image = image.subsurface(bounds)

                    ty = (
                        y * ss
                        + (i - (len(lines) - 1) / 2)
                        * spacing
                    )

                    box = image.get_rect()

                    if kw.get("anchor") == "w":
                        box.midleft = (
                            round(x * ss),
                            round(ty)
                        )
                    else:
                        box.center = (
                            round(x * ss),
                            round(ty)
                        )

                    target.blit(image, box)

        if opaque:
            pygame.transform.smoothscale(
                target,
                output_size,
                surface
            )
        else:
            # Premultiply before resampling transparent artwork.
            reduced = pygame.transform.smoothscale(
                target.premul_alpha(),
                output_size
            )

            surface.fill((0, 0, 0, 0))
            surface.blit(reduced, (0, 0))

class Renderer:

    def __init__(self, ctx, camera):
        self.ctx = ctx
        self.camera = camera
        self.projected = []

        self.program = ctx.program(
            vertex_shader=SCENE_VERTEX,
            fragment_shader=SCENE_FRAGMENT
        )

        self.buffer = ctx.buffer(
            reserve=1024 * 1024,
            dynamic=True
        )

        self.vao = ctx.vertex_array(
            self.program,
            [(self.buffer, "3f 3f", "position", "color")]
        )

        self.cache = {}
        self.floor_cache = {}
        self.light = np.array(
            normalize((-0.4, 0.7, -0.6)),
            dtype="f4"
        )

    def configure(self, width, height, scale=1):
        self.width = width
        self.height = height
        self.scale = scale

        self.cx = width / 2

        if self.camera.top:
            self.cy = height * 0.55
            self.focal = width * 0.42
        else:
            self.cy = height * 0.48
            self.focal = width

        self.basis = self.camera.basis()

    def camera_coords(self, p):
        forward, right, up = self.basis
        d = sub(p, self.camera.pos)

        return dot(d, right), dot(d, up), dot(d, forward)

    def project(self, p):
        x, y, z = p

        if z <= 0.08:
            return None

        return (
            self.cx + self.focal * x / z,
            self.cy - self.focal * y / z
        )

    def floor_point(self, x, y):
        forward, right, up = self.basis

        ray = add(
            forward,
            add(
                mul(right, (x - self.cx) / self.focal),
                mul(up, (self.cy - y) / self.focal)
            )
        )

        if abs(ray[1]) < 1e-8:
            return None

        distance = (0.025 - self.camera.pos[1]) / ray[1]

        if not 0 < distance < 150:
            return None

        return add(self.camera.pos, mul(ray, distance))

    def mesh_data(self, obj, force=False):
        signature = (
            tuple(obj.pos),
            tuple(obj.rotation),
            tuple(obj.scale),
            obj.color,
            obj.lit,
            len(obj.vertices),
            len(obj.faces)
        )

        old = self.cache.get(obj)

        if old and old[0] == signature and not force:
            return old[1], old[2]

        world = np.asarray(obj.world(), dtype="f4")

        if old and old[3] is obj.faces:
            indices = old[4]
            parity = old[5]
        else:
            indices = []
            parity = []

            for fi, face in enumerate(obj.faces):
                for i in range(1, len(face) - 1):
                    indices.append((face[0], face[i], face[i + 1]))
                    parity.append(fi % 2)

            indices = np.asarray(indices, dtype=np.int32)
            parity = np.asarray(parity, dtype=bool)

        if not len(indices):
            return np.empty((0, 6), dtype="f4"), world

        triangles = world[indices]

        normals = np.cross(
            triangles[:, 1] - triangles[:, 0],
            triangles[:, 2] - triangles[:, 0]
        )

        lengths = np.linalg.norm(
            normals, axis=1, keepdims=True
        )

        normals /= np.maximum(lengths, 0.000001)

        if obj.color:
            colors = np.tile(
                np.array(rgb(obj.color), dtype="f4"),
                (len(indices), 1)
            )
        else:
            colors = np.where(
                parity[:, None],
                np.array(rgb("#db00d9"), dtype="f4"),
                np.array(rgb("#191919"), dtype="f4")
            )

        if obj.lit:
            ambient = {
                "Leaf": 0.84,
                "Trunk": 0.67,
                "Cone": 0.81,
            }.get(obj.name, 0.72)

            intensity = np.abs(normals @ self.light)

            colors *= (
                ambient + (1 - ambient) * intensity[:, None]
            )

        data = np.empty((len(indices) * 3, 6), dtype="f4")

        data[:, :3] = triangles.reshape(-1, 3)
        data[:, 3:] = np.repeat(colors, 3, axis=0)

        self.cache[obj] = (
            signature, data, world,
            obj.faces, indices, parity
        )

        return data, world

    def grid(self, interior, top):
        size = 2.5 if interior else 1.0

        if interior:
            cx = round(self.camera.pos[0] / size)
            cz = round(self.camera.pos[2] / size)

            key = ("int", cx, cz)
        else:
            cx = cz = 0
            key = ("pad", top)

        if key in self.floor_cache:
            return self.floor_cache[key]

        rows = []

        if interior:
            xs = range(cx - 20, cx + 21)
            zs = range(cz - 20, cz + 21)
        else:
            xs = range(-7, 7)
            zs = range(13, 27)

        for iz in zs:
            for ix in xs:
                x = ix * size
                z = iz * size
                y = -0.04 if interior else 0.0

                if interior:
                    fog = clamp(
                        (math.hypot(ix - cx, iz - cz) - 5) / 15,
                        0, 1
                    )

                    value = 225 if (ix + iz) % 2 else 20
                    value = (value * (1 - fog) + 149 * fog) / 255

                    color = (value, value, value)

                else:
                    light = (ix + iz) % 2

                    if top:
                        color = rgb("#9c9c9c" if light else "#292929")
                    else:
                        color = rgb(FLOOR_A if light else FLOOR_B)

                a = (x, y, z)
                b = (x + size, y, z)
                c = (x + size, y, z + size)
                d = (x, y, z + size)

                for point in (a, b, c, a, c, d):
                    rows.append((*point, *color))

        data = np.asarray(rows, dtype="f4")

        if len(self.floor_cache) > 8:
            self.floor_cache.clear()

        self.floor_cache[key] = data

        return data

    def strokes(self, app):
        rows = []

        for stroke in app.strokes:
            color = rgb(stroke["color"])
            points = stroke["pts"]

            for a, b in zip(points, points[1:]):
                dx = b[0] - a[0]
                dz = b[2] - a[2]

                length = math.hypot(dx, dz)

                if length < 0.001:
                    continue

                ox = -dz / length * 0.11
                oz = dx / length * 0.11

                q = [
                    (a[0] - ox, 0.025, a[2] - oz),
                    (a[0] + ox, 0.025, a[2] + oz),
                    (b[0] + ox, 0.025, b[2] + oz),
                    (b[0] - ox, 0.025, b[2] - oz),
                ]

                for i in (0, 1, 2, 0, 2, 3):
                    rows.append((*q[i], *color))

        return np.asarray(rows, dtype="f4").reshape(-1, 6)

    def draw(self, app, view):
        ctx = self.ctx

        x0, y0, x1, y1 = view

        self.configure(x1 - x0, y1 - y0)

        sx = app.fb_width / WIDTH
        sy = app.fb_height / HEIGHT

        left = round(x0 * sx)
        right = round(x1 * sx)
        top = round(y0 * sy)
        bottom = round(y1 * sy)

        region = (
            left,
            app.fb_height - bottom,
            max(1, right - left),
            max(1, bottom - top)
        )

        ctx.viewport = region
        ctx.scissor = region

        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)

        ctx.clear(
            0.025, 0.025, 0.025,
            depth=1.0,
            viewport=region
        )

        forward, right_axis, up_axis = self.basis

        uniforms = {
            "camera": self.camera.pos,
            "right_axis": right_axis,
            "up_axis": up_axis,
            "forward_axis": forward,
            "dimensions": (self.width, self.height),
            "center": (self.cx, self.cy),
            "focal": self.focal,
        }

        for name, value in uniforms.items():
            self.program[name].value = value

        arrays = []
        self.projected.clear()

        if app.interior:
            arrays.append(self.grid(True, False))

        if app.floor:
            arrays.append(self.grid(False, self.camera.top))

        if app.strokes:
            arrays.append(self.strokes(app))

        objects = app.objects + (app.extra if app.interior else [])

        alive = set(objects)

        for obj in tuple(self.cache):
            if obj not in alive:
                del self.cache[obj]

        for oi, obj in enumerate(objects):
            data, world = self.mesh_data(
                obj,
                force=obj.ai or (
                    app.drag == "vertex"
                    and oi == app.selected
                )
            )

            arrays.append(data)

            if oi >= len(app.objects):
                continue

            rel = world - np.asarray(self.camera.pos, dtype="f4")
            depths = rel @ np.asarray(forward, dtype="f4")

            mask = depths > 0.08
            valid = np.flatnonzero(mask)

            if not len(valid):
                continue

            rel = rel[mask]
            depth = depths[mask]

            xs = self.cx + (
                rel @ np.asarray(right_axis, dtype="f4")
            ) * self.focal / depth

            ys = self.cy - (
                rel @ np.asarray(up_axis, dtype="f4")
            ) * self.focal / depth

            for vi, x, y, z in zip(valid, xs, ys, depth):
                self.projected.append((
                    oi, int(vi),
                    float(x), float(y), float(z)
                ))

        if arrays:
            vertices = np.ascontiguousarray(
                np.concatenate(arrays, axis=0),
                dtype="f4"
            )

            if vertices.nbytes:
                if vertices.nbytes > self.buffer.size:
                    self.buffer.orphan(vertices.nbytes * 2)

                self.buffer.write(vertices)

                ctx.wireframe = app.wire

                self.vao.render(
                    moderngl.TRIANGLES,
                    vertices=len(vertices)
                )

                ctx.wireframe = False

        ctx.scissor = None
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.viewport = (0, 0, app.fb_width, app.fb_height)


class Gris:

    def __init__(self):
        pygame.display.init()
        pygame.font.init()

        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_MAJOR_VERSION, 3
        )
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_MINOR_VERSION, 3
        )
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_PROFILE_MASK,
            pygame.GL_CONTEXT_PROFILE_CORE
        )
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_FLAGS,
            getattr(pygame, "GL_CONTEXT_FORWARD_COMPATIBLE_FLAG", 2)
        )
        pygame.display.gl_set_attribute(
            pygame.GL_DEPTH_SIZE, 24
        )

        self.retina_window = None

        use_native_sdl = (
            sys.platform == "darwin"
            and os.environ.get("GRIS_LEGACY_WINDOW") != "1"
            and os.environ.get("GRIS_DISABLE_RETINA") != "1"
        )

        requested_scale = None
        detected = None

        if use_native_sdl:
            try:
                self.retina_window = RetinaWindow(
                    WIDTH,
                    HEIGHT
                )

                self.window = self.retina_window
                detected = self.retina_window.drawable_size()

                requested_scale = (
                    detected[0] / WIDTH
                )

            except (AttributeError, OSError, RuntimeError) as error:
                print("Native SDL window unavailable:", error)
                print("Falling back to pygame.display.")

                self.retina_window = None

        if self.retina_window is None:
            self.window = pygame.display.set_mode(
                (WIDTH, HEIGHT),
                pygame.OPENGL
                | pygame.DOUBLEBUF
                | pygame.NOFRAME,
                vsync=1
            )

            detected = drawable_size()

        pygame.event.pump()

        self.ctx = moderngl.create_context(require=330)

        if detected is not None:
            self.fb_width, self.fb_height = detected
        else:
            self.fb_width, self.fb_height = self.ctx.screen.size

        self.pixel_ratio = max(
            1,
            round(
                min(
                    self.fb_width / WIDTH,
                    self.fb_height / HEIGHT
                )
            )
        )

        self.pixel_ratio = min(2, self.pixel_ratio)

        self.ui_width = WIDTH * self.pixel_ratio
        self.ui_height = HEIGHT * self.pixel_ratio

        self.ui_size = (
            self.ui_width,
            self.ui_height
        )

        print()
        print("GRIS — Display configuration")
        print("----------------------------")
        print("Logical dimensions:", (WIDTH, HEIGHT))
        print("ModernGL screen:", self.ctx.screen.size)
        print("SDL drawable:", detected)
        print("Requested backing scale:", requested_scale)
        print("Physical framebuffer:", (self.fb_width, self.fb_height))
        print("Interface texture:", self.ui_size)
        print("Effective UI scale:", self.pixel_ratio)

        if self.pixel_ratio >= 2:
            print("Native Retina: ACTIVE")
        else:
            print("Native Retina: NOT DETECTED")

        print()

        self.ctx.viewport = (
            0, 0,
            self.fb_width,
            self.fb_height
        )

        self.ui_program = self.ctx.program(
            vertex_shader=UI_VERTEX,
            fragment_shader=UI_FRAGMENT
        )

        self.ui_program["image"].value = 0
        self.ui_vao = self.ctx.vertex_array(self.ui_program, [])

        self.ui_texture = self.ctx.texture(self.ui_size, 4)
        self.overlay_texture = self.ctx.texture(self.ui_size, 4)

        for texture in (self.ui_texture, self.overlay_texture):
            texture.filter = (
                moderngl.LINEAR,
                moderngl.LINEAR
            )

        self.chrome = pygame.Surface(
            self.ui_size,
            pygame.SRCALPHA,
            32
        )

        self.surface = self.chrome.copy()
        self.overlay = self.chrome.copy()

        self.clock = pygame.time.Clock()
        self.running = True
        self.scale = 1.0
        self.shaded = False
        self.native = False
        self.expanded = False
        self.viewport_animating = False

        self.progress = 0.0
        self.destination = 0.0
        self.transition_speed = 1 / 0.18

        self.chrome_dirty = True
        self.ui_dirty = True
        self.scene_name = "scene_test_1.dme"

        self.camera = Camera()
        self.saved_camera = None

        self.objects = reference_scene()
        self.selected = len(self.objects) - 1
        self.extra = []

        self.floor = True
        self.wire = False
        self.interior = False
        self.autopan = False

        self.tool = None
        self.icons = True
        self.labels = True

        self.playing = False
        self.paused = False
        self.speed = 1
        self.snapshot = []

        self.strokes = []
        self.brush = "#418c26"
        self.stroke = None

        self.menu = None
        self.modal = None
        self.modal_kind = None
        self.window_drag = None
        self.drag = None
        self.last_mouse = None
        self.start_mouse = None
        self.vertex_drag = None

        self.renderer = Renderer(self.ctx, self.camera)
        self.view = EDITOR_VIEW

        self.font_cache = {}
        self.hd_font_cache = {}
        self.font_specs = {}

        self.font_file = find_gris_font()

        self.transition_pending = False
        self.controls_visible = True

        print(
            "GRIS font:",
            self.font_file or "Pygame fallback"
        )

        self.tk_root = None

        self.canvas = Canvas(self)
        self.transport_canvas = Canvas(self)

        self.make_background()
        self.build()

        print("GRIS — GPU renderer")
        print("GPU:", self.ctx.info.get("GL_RENDERER"))
        print("OpenGL:", self.ctx.info.get("GL_VERSION"))

    def s(self, n):
        return round(n)

    def font(self, size, style="normal"):
        size = max(7, round(size))
        key = (size, style)

        if key not in self.font_cache:
            f = pygame.font.Font(
                self.font_file,
                size
            )

            f.set_bold(style == "bold")
            f.set_italic(style == "italic")

            self.font_cache[key] = f
            self.font_specs[id(f)] = key

        return self.font_cache[key]

    def hd_font(self, size, style, scale):
        key = (size, style, scale)

        if key not in self.hd_font_cache:
            f = pygame.font.Font(
                self.font_file,
                max(7, round(size * scale))
            )

            f.set_bold(style == "bold")
            f.set_italic(style == "italic")

            self.hd_font_cache[key] = f

        return self.hd_font_cache[key]

    def fitted(self, text, size, width):
        for px in range(round(size), 6, -1):
            f = self.hd_font(px, "normal", 4)

            if f.size(text)[0] <= width * 4:
                return self.font(px)

        return self.font(7)

    def make_background(self):
        r = self.pixel_ratio

        self.background = pygame.Surface(
            self.ui_size
        )

        self.background.fill(CHROME)

        tile = pygame.Surface((6 * r, 6 * r))

        tile.fill("#727272")

        pygame.draw.rect(
            tile,
            "#7d7d7d",
            (0, 0, 3 * r, 3 * r)
        )

        pygame.draw.rect(
            tile,
            "#7d7d7d",
            (3 * r, 3 * r, 3 * r, 3 * r)
        )

        self.background.set_clip((
            13 * r,
            68 * r,
            994 * r,
            689 * r
        ))

        for y in range(68 * r, 757 * r, 6 * r):
            for x in range(13 * r, 1007 * r, 6 * r):
                self.background.blit(tile, (x, y))

        self.background.set_clip(None)

    def update_title(self):
        title = (
            "gris.exe" if self.interior
            else f"gris.exe - {self.scene_name}"
        )

        if self.retina_window is not None:
            self.retina_window.title(title)
        else:
            pygame.display.set_caption(title)
        self.canvas.itemconfigure("title", text=title)

    def build(self, center=False):
        self.close_menu()
        self.close_modal()

        self.canvas.clear()
        self.draw_title()
        self.draw_tools()
        self.update_title()
        self.update_tools()

        main = self.canvas
        self.canvas = self.transport_canvas
        self.canvas.clear()
        self.draw_transport()
        self.canvas = main

        self.chrome_dirty = True
        self.ui_dirty = True

    def render(self):
        self.ui_dirty = True

    def refresh_chrome(self):
        r = self.pixel_ratio

        self.chrome.blit(self.background, (0, 0))
        self.canvas.draw(self.chrome)

        self.clean_chrome = self.chrome.copy()

        workspace = pygame.Rect(
            WORKSPACE[0] * r,
            WORKSPACE[1] * r,
            (WORKSPACE[2] - WORKSPACE[0]) * r,
            (WORKSPACE[3] - WORKSPACE[1]) * r
        )

        self.clean_chrome.blit(
            self.background,
            workspace.topleft,
            workspace
        )

        self.transport = pygame.Surface(
            self.ui_size,
            pygame.SRCALPHA,
            32
        )

        self.transport_canvas.draw(self.transport)

        self.chrome_dirty = False
        self.ui_dirty = True

    def update_tools(self):
        for key in TOOLS:
            active = (
                self.tool == key
                or (key == "observer" and self.camera.top)
            )

            self.canvas.itemconfigure(
                f"tool_{key}",
                fill=ACTIVE if active else BUTTON
            )

    def toggle_expanded(self):
        self.close_menu()
        self.close_modal()

        self.destination = 1.0 - self.destination

        self.controls_visible = False
        self.transition_pending = True
        self.viewport_animating = True

        self.drag = None
        self.vertex_drag = None
        self.last_mouse = None
        self.start_mouse = None

        self.ui_dirty = True

    def animate_view(self, dt):
        if self.transition_pending:
            self.transition_pending = False
            self.ui_dirty = True
            return

        if self.progress == self.destination:
            if self.viewport_animating:
                self.viewport_animating = False
                self.expanded = self.destination == 1.0
                self.controls_visible = not self.expanded
                self.ui_dirty = True

            return

        delta = self.destination - self.progress

        step = self.transition_speed * dt

        self.progress += clamp(delta, -step, step)

        if abs(self.progress - self.destination) < 0.0001:
            self.progress = self.destination

        self.expanded = self.progress == 1.0
        self.ui_dirty = True

    def draw_interface(self):
        p = self.progress
        t = p * p * (3 - 2 * p)

        r = self.pixel_ratio

        def mix(a, b):
            return tuple(
                round((x + (y - x) * t) * r) / r
                for x, y in zip(a, b)
            )

        self.view = mix(EDITOR_VIEW, EXPANDED_VIEW)
        frame = mix(EDITOR_FRAME, EXPANDED_FRAME)

        self.surface.blit(
            self.chrome if self.controls_visible else self.clean_chrome,
            (0, 0)
        )

        x0, y0, x1, y1 = self.view
        a, b, d, e = frame

        if self.controls_visible and not self.interior:
            self.surface.blit(
                self.transport,
                (0, 0),
                special_flags=pygame.BLEND_PREMULTIPLIED
            )

        def rectangle(color, x, y, w, h):
            pygame.draw.rect(
                self.surface,
                color,
                (
                    round(x * r),
                    round(y * r),
                    round(w * r),
                    round(h * r)
                )
            )

        rectangle(
            "#626262",
            a - 4, b + 7,
            d - a + 2, e - b + 4
        )

        rectangle(
            "#747474",
            a - 2, b + 4,
            d - a + 2, e - b + 3
        )

        rectangle(
            PANEL,
            a, b,
            d - a, e - b
        )

        rectangle(
            "#959595",
            x0 - 3, y0 - 3,
            x1 - x0 + 6,
            y1 - y0 + 6
        )

        rectangle(
            "#666666",
            x0 - 1, y0 - 1,
            x1 - x0 + 2,
            y1 - y0 + 2
        )

        rectangle(
            BLACK,
            x0, y0,
            x1 - x0, y1 - y0
        )

        self.ui_texture.write(
            pygame.image.tobytes(self.surface, "RGBA")
        )

        self.ui_dirty = False

    def draw_texture(self, texture):
        texture.use(0)
        self.ui_vao.render(moderngl.TRIANGLES, vertices=3)

    def draw_overlay(self):
        self.overlay.fill((0, 0, 0, 0))

        r = self.pixel_ratio

        def box(x, y, w, h):
            return pygame.Rect(
                round(x * r),
                round(y * r),
                round(w * r),
                round(h * r)
            )

        def text(label, x, y, size=16, color=INK,
                 style="normal", center=False):
            font = self.hd_font(size, style, r)

            image = font.render(
                str(label),
                True,
                color
            )

            rect = image.get_rect()

            if center:
                rect.center = (round(x * r), round(y * r))
            else:
                rect.midleft = (round(x * r), round(y * r))

            self.overlay.blit(image, rect)

        if self.tool == "vertex":
            self.overlay.set_clip(
                box(
                    self.view[0],
                    self.view[1],
                    self.view[2] - self.view[0],
                    self.view[3] - self.view[1]
                )
            )

            for oi, vi, x, y, depth in self.renderer.projected:
                if oi == self.selected:
                    pos = (
                        round((self.view[0] + x) * r),
                        round((self.view[1] + y) * r)
                    )

                    pygame.draw.circle(
                        self.overlay,
                        "#151515",
                        pos,
                        max(1, round(3.6 * r))
                    )

                    pygame.draw.circle(
                        self.overlay,
                        "#eab8c8",
                        pos,
                        max(1, round(2.8 * r))
                    )

            self.overlay.set_clip(None)

        if self.menu:
            rect, entries = self.menu

            pygame.draw.rect(
                self.overlay,
                "#626262",
                box(rect.x + 3, rect.y + 4, rect.w, rect.h)
            )

            pygame.draw.rect(
                self.overlay,
                BUTTON,
                box(rect.x, rect.y, rect.w, rect.h)
            )

            pygame.draw.rect(
                self.overlay,
                "#777777",
                box(rect.x, rect.y, rect.w, rect.h),
                max(1, r)
            )

            mouse = self.mouse_position()

            for row, label, fn in entries:
                if row.collidepoint(mouse):
                    pygame.draw.rect(
                        self.overlay,
                        ACTIVE,
                        box(row.x, row.y, row.w, row.h)
                    )

                text(
                    label,
                    row.x + 8,
                    row.centery,
                    16
                )

        if self.modal:
            title, body = self.modal

            lines = body.splitlines()

            if self.modal_kind == "int":
                width = 390
                height = 230

            elif title == "Controls":
                width = 410
                height = 368

            else:
                width = 390
                height = max(190, 116 + len(lines) * 23)

            x = (WIDTH - width) / 2
            y = (HEIGHT - height) / 2

            pygame.draw.rect(
                self.overlay,
                "#565656",
                box(x + 4, y + 5, width, height)
            )

            pygame.draw.rect(
                self.overlay,
                CHROME,
                box(x, y, width, height)
            )

            pygame.draw.rect(
                self.overlay,
                "#777777",
                box(x, y, width, height),
                max(1, r)
            )

            text(
                title,
                x + 13,
                y + 19,
                19,
                style="italic"
            )

            pygame.draw.line(
                self.overlay,
                "#c7c7c7",
                (round((x + 9) * r), round((y + 36) * r)),
                (
                    round((x + width - 9) * r),
                    round((y + 36) * r)
                ),
                max(1, r)
            )

            if title == "Controls":
                rows = [
                    ("Left drag", "Orbit"),
                    ("Right drag", "Pan"),
                    ("Scroll", "Zoom"),
                    ("Double click", "Expand viewport"),
                    ("F5 / F6", "Add / remove AI"),
                    ("F7", "Stand"),
                    ("F8", "Rest"),
                    ("F9", "Free deformation"),
                    ("F10", "Expand viewport"),
                    ("F11", "Observer"),
                    ("Space", "Playback"),
                    ("Escape", "Cancel"),
                ]

                for i, (key, value) in enumerate(rows):
                    py = y + 55 + i * 21

                    text(key, x + 21, py, 16)
                    text(value, x + 172, py, 16)

            else:
                for i, line in enumerate(lines):
                    text(
                        line,
                        x + 21,
                        y + 58 + i * 23,
                        16
                    )

            button_y = y + height - 40

            if self.modal_kind == "int":
                text(
                    "A  Yes",
                    x + width * 0.32,
                    button_y + 10,
                    18,
                    color="#991717",
                    center=True
                )

                text(
                    "B  No",
                    x + width * 0.68,
                    button_y + 10,
                    18,
                    color="#176c22",
                    center=True
                )

            else:
                bx = x + width - 94

                pygame.draw.rect(
                    self.overlay,
                    BUTTON,
                    box(bx, button_y, 78, 27)
                )

                pygame.draw.rect(
                    self.overlay,
                    "#858585",
                    box(bx, button_y, 78, 27),
                    max(1, r)
                )

                text(
                    "OK",
                    bx + 39,
                    button_y + 13.5,
                    15,
                    center=True
                )

        self.overlay_texture.write(
            pygame.image.tobytes(self.overlay, "RGBA")
        )

        self.ctx.enable(moderngl.BLEND)

        self.ctx.blend_func = (
            moderngl.SRC_ALPHA,
            moderngl.ONE_MINUS_SRC_ALPHA
        )

        self.draw_texture(self.overlay_texture)
        self.ctx.disable(moderngl.BLEND)

    def dialog_root(self):
        if self.tk_root is None:
            self.tk_root = tk.Tk()
            self.tk_root.withdraw()

        return self.tk_root

    def popup(self, x, y, entries):
        f = self.font(16)

        width = max(
            (f.size(item[0])[0] for item in entries if item),
            default=100
        ) + 30

        height = sum(26 if item else 8 for item in entries) + 6

        x = clamp(x, 4, WIDTH - width - 4)
        y = clamp(y, 36, HEIGHT - height - 4)

        rect = pygame.Rect(x, y, width, height)

        rows = []
        top = y + 3

        for item in entries:
            if not item:
                top += 8
                continue

            label, fn = item

            rows.append((
                pygame.Rect(x + 2, top, width - 4, 26),
                label,
                fn
            ))

            top += 26

        self.menu = rect, rows

    def close_menu(self):
        self.menu = None

    def close_modal(self):
        self.modal = None
        self.modal_kind = None

    def dialog(self, title, body):
        self.modal = title, body
        self.modal_kind = "info"

    def cancel(self):
        if self.menu or self.modal:
            self.close_menu()
            self.close_modal()
        elif self.destination:
            self.toggle_expanded()

        self.tool = None
        self.update_tools()

    def int_prompt(self):
        if self.interior:
            self.interior = False
            self.autopan = False
            self.camera.home()
            self.build()
            return

        self.modal = (
            "gris.exe",
            "Would you like to submit\nthis to INT_MENU?"
        )
        self.modal_kind = "int"

    def confirm_int(self):
        if self.modal_kind == "int":
            self.close_modal()
            self.interior = True
            self.camera.home(True)
            self.make_interior()
            self.build()

    def quit(self):
        self.running = False

    def toggle_native(self):
        self.dialog(
            "gris.exe",
            "The GPU renderer uses a borderless SDL window."
        )

    def resize(self, scale):
        self.dialog(
            "Display",
            "This GPU preview uses a fixed 1024 x 768 layout."
        )

    def mouse_position(self):
        if self.retina_window is not None:
            return self.retina_window.mouse_position()

        return pygame.mouse.get_pos()

    def click_ui(self, x, y):
        if self.modal:
            if self.modal_kind == "int":
                if y >= HEIGHT // 2 + 70:
                    if x < WIDTH // 2:
                        self.confirm_int()
                    else:
                        self.cancel()
            else:
                self.close_modal()

            return True

        if self.menu:
            rect, entries = self.menu

            for row, label, fn in entries:
                if row.collidepoint(x, y):
                    self.close_menu()
                    fn()
                    return True

            self.close_menu()

        if y < 36:
            if x >= 980:
                self.quit()
            elif x >= 948:
                if self.retina_window is not None:
                    self.retina_window.minimize()
                else:
                    pygame.display.iconify()
            elif x >= 916:
                self.toggle_expanded()
            else:
                self.window_drag = (x, y)

            return True

        for name, rect in MENUS.items():
            if inside(rect, x, y):
                self.top_menu(name, rect[0])
                return True

        if not self.controls_visible or self.viewport_animating:
            return False

        actions = {
            "create": self.create_menu,
            "delete": self.delete,
            "vertex": self.vertex,
            "observer": self.observer,
            "load": self.load_object,
            "paint": self.paint_menu,
            "int": self.int_prompt,
        }

        for key, rect in TOOLS.items():
            if inside(rect, x, y):
                actions[key]()
                return True

        if inside((36, 706, 139, 733), x, y):
            self.toggle_floor()
            return True

        if inside((151, 706, 254, 733), x, y):
            self.icon_menu()
            return True

        if not self.interior:
            for rect, fn in (
                ((608, 525, 654, 563), self.pause),
                ((673, 525, 719, 563), self.stop),
                ((738, 525, 784, 563), self.play)
            ):
                if inside(rect, x, y):
                    fn()
                    return True

        return False

    def local_event(self, position):
        return SimpleNamespace(
            x=position[0] - self.view[0],
            y=position[1] - self.view[1],
            state=1 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 0
        )

    def key(self, event):
        key = event.key
        mod = event.mod

        if key == pygame.K_ESCAPE:
            self.cancel()
            return

        if self.modal_kind == "int":
            if key == pygame.K_a:
                self.confirm_int()
            elif key == pygame.K_b:
                self.cancel()

            return

        if self.modal:
            if key == pygame.K_RETURN:
                self.close_modal()
            return

        if mod & (pygame.KMOD_GUI | pygame.KMOD_CTRL):
            if key == pygame.K_s:
                if mod & pygame.KMOD_SHIFT:
                    self.save_object()
                else:
                    self.save_scene()

            elif key == pygame.K_o:
                self.open_scene()

            elif key == pygame.K_q:
                self.quit()

            return

        actions = {
            pygame.K_F5: lambda: self.ai(True),
            pygame.K_F6: lambda: self.ai(False),
            pygame.K_F7: lambda: self.cone_posture(1.0),
            pygame.K_F8: lambda: self.cone_posture(0.0),
            pygame.K_F9: lambda: self.cone_posture(None),
            pygame.K_F10: self.toggle_expanded,
            pygame.K_F11: self.observer,
            pygame.K_SPACE: self.space,
            pygame.K_DELETE: self.delete,
            pygame.K_BACKSPACE: self.delete,
            pygame.K_LEFT: lambda: self.rotate_object(1, -0.1),
            pygame.K_RIGHT: lambda: self.rotate_object(1, 0.1),
            pygame.K_UP: lambda: self.rotate_object(0, -0.1),
            pygame.K_DOWN: lambda: self.rotate_object(0, 0.1),
        }

        if key in actions:
            actions[key]()

    def events(self):
        for event in pygame.event.get():
            if event.type in (
                pygame.QUIT,
                getattr(pygame, "WINDOWCLOSE", -1)
            ):
                self.quit()

            elif event.type == pygame.KEYDOWN:
                self.key(event)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                x, y = event.pos

                if event.button == 1 and self.click_ui(x, y):
                    continue

                if self.viewport_animating:
                    continue

                if inside(self.view, x, y):
                    if event.button == 1 and getattr(event, "clicks", 1) >= 2:
                        self.toggle_expanded()
                    elif event.button in (1, 2, 3):
                        self.mouse_down(
                            self.local_event(event.pos),
                            event.button != 1
                        )

            elif event.type == pygame.MOUSEMOTION:
                if self.window_drag:
                    if self.retina_window is not None:
                        wx, wy = self.retina_window.position()

                        self.retina_window.move(
                            wx + event.pos[0] - self.window_drag[0],
                            wy + event.pos[1] - self.window_drag[1]
                        )

                    else:
                        try:
                            from pygame._sdl2.video import Window

                            window = Window.from_display_module()

                            wx, wy = window.position

                            window.position = (
                                wx + event.pos[0] - self.window_drag[0],
                                wy + event.pos[1] - self.window_drag[1]
                            )

                        except (ImportError, pygame.error):
                            pass

                elif self.drag:
                    self.mouse_move(self.local_event(event.pos))

            elif event.type == pygame.MOUSEBUTTONUP:
                self.window_drag = None

                if self.drag:
                    self.mouse_up(self.local_event(event.pos))

            elif event.type == pygame.MOUSEWHEEL:
                if inside_rect(self.view, self.mouse_position()):
                    self.zoom(event.y * 0.65)

    def simulation(self, dt):
        if self.paused:
            return

        speed = self.speed if self.playing else 1

        for index, obj in enumerate(self.objects):
            if not obj.ai:
                continue

            if self.vertex_drag and self.vertex_drag[0] == index:
                continue

            for _ in range(speed):
                obj.animate(dt, self.camera.pos)

        if self.interior and self.autopan:
            self.camera.yaw += dt * 0.22

    def run(self):
        previous = time.perf_counter()

        while self.running:
            now = time.perf_counter()
            dt = min(now - previous, 0.05)
            previous = now

            self.events()
            self.animate_view(dt)
            self.simulation(dt)

            if self.chrome_dirty:
                self.refresh_chrome()

            if self.ui_dirty:
                self.draw_interface()

            self.ctx.viewport = (
                0, 0, self.fb_width, self.fb_height
            )

            self.ctx.clear(0.15, 0.15, 0.15)
            self.ctx.disable(moderngl.DEPTH_TEST)

            self.draw_texture(self.ui_texture)

            self.renderer.draw(self, self.view)

            if self.menu or self.modal or self.tool == "vertex":
                self.draw_overlay()

            if self.retina_window is not None:
                self.retina_window.flip()
            else:
                pygame.display.flip()

            self.clock.tick(120)

        if self.tk_root:
            self.tk_root.destroy()

        if self.retina_window is not None:
            self.ctx.release()
            self.retina_window.close()

        pygame.quit()


    def rect(self, x0, y0, x1, y1, color, **kwargs):
            return self.canvas.create_rectangle(
                x0, y0,
                x1, y1,
                fill=color, outline="",
                **kwargs
            )


    def line(self, color, *values, width=1):
            self.canvas.create_line(
                *(float(v) for v in values),
                fill=color,
                width=max(0.5, float(width))
            )


    def poly(self, color, *values, **kwargs):
            self.canvas.create_polygon(
                *(float(v) for v in values),
                fill=color,
                outline="",
                **kwargs
            )


    def oval(self, color, x0, y0, x1, y1):
            self.canvas.create_oval(
                x0, y0,
                x1, y1,
                fill=color, outline=""
            )


    def text(self, x, y, text, size, **kwargs):
            kwargs.setdefault("font", self.font(size))
            kwargs.setdefault("fill", INK)

            self.canvas.create_text(
                self.s(x), self.s(y),
                text=text,
                **kwargs
            )


    def bevel(self, rect, color, tag=None):
            x0, y0, x1, y1 = rect

            self.rect(
                *rect, color,
                tags=(tag,) if tag else ()
            )

            self.line(HIGHLIGHT, x0, y1, x0, y0, x1, y0)
            self.line(SHADOW, x0, y1, x1, y1, x1, y0)

            self.line(
                "#bdbdbd",
                x0 + 2, y1 - 2,
                x0 + 2, y0 + 2,
                x1 - 2, y0 + 2
            )


    def panel(self, rect):
            x0, y0, x1, y1 = rect

            self.rect(
                x0 - 4, y0 + 7,
                x1 - 2, y1 + 11,
                "#626262"
            )

            self.rect(
                x0 - 2, y0 + 4,
                x1, y1 + 7,
                "#707070"
            )

            self.rect(*rect, PANEL)


    def draw_title(self):
            self.poly(
                "#121212",
                20, 2, 34, 9,
                29, 13, 40, 29,
                36, 35, 33, 34,
                23, 16, 20, 15,
                14, 19, 16, 9
            )

            self.poly(
                "#484848",
                20, 3, 33, 9,
                28, 12, 16, 9
            )

            self.poly(
                "#686868",
                20, 3, 28, 7,
                22, 9, 17, 7
            )

            self.text(
                44, 18, "", 25,
                font=self.font(25, "italic"),
                anchor="w",
                tags=("title",)
            )

            for i, label in enumerate(("<", "_", "x")):
                x = 916 + 32 * i

                self.rect(
                    x, 2, x + 30, 35,
                    "#b7b7b7",
                    tags=(f"window{i}",)
                )

                if i == 0:
                    self.line(
                        "#171717",
                        x + 22, 10,
                        x + 9, 18,
                        x + 22, 26,
                        width=2
                    )

                elif i == 1:
                    self.line(
                        "#151515",
                        x + 7, 25,
                        x + 23, 25,
                        width=2
                    )

                else:
                    self.line(
                        "#111111",
                        x + 8, 10,
                        x + 22, 26,
                        width=3
                    )

                    self.line(
                        "#111111",
                        x + 22, 10,
                        x + 8, 26,
                        width=3
                    )

            self.canvas.create_rectangle(
                self.s(15), self.s(38),
                self.s(1005), self.s(66),
                outline="#d2d2d2",
                dash=(self.s(7), self.s(4))
            )

            for key, rect in MENUS.items():
                x0, y0, x1, y1 = rect

                self.rect(
                    x0, y0 + 2, x1, y1 - 2,
                    CHROME,
                    tags=(f"menu_{key}",)
                )

                self.text(
                    (x0 + x1) / 2,
                    53,
                    key,
                    21,
                    font=self.fitted(key, 21, x1 - x0)
                )


    def draw_tools(self):
            self.panel(TOOLBOX)

            self.text(131, 98, "TOOLBOX", 21)

            for key, rect in TOOLS.items():
                x0, y0, x1, y1 = rect

                self.bevel(rect, BUTTON, f"tool_{key}")

                if self.icons:
                    self.draw_icon(key)

                if self.labels:
                    label = LABELS[key]
                    widest = max(label.splitlines(), key=len)

                    y = (
                        y1 - (23 if key == "create" else 14)
                        if self.icons
                        else (y0 + y1) / 2
                    )

                    self.text(
                        (x0 + x1) / 2,
                        y,
                        label,
                        16,
                        font=self.fitted(widest, 16, 99),
                        justify="center"
                    )

            self.bevel((36, 706, 139, 733), "#b0b0b0")
            self.bevel((151, 706, 254, 733), "#b0b0b0")

            self.text(87, 719, "TOGGLE", 12)
            self.text(
                202, 719,
                "ADJUST ICONS", 12,
                font=self.fitted("ADJUST ICONS", 12, 96)
            )


    def draw_icon(self, key):
            x0, y0, x1, y1 = TOOLS[key]

            cx = (x0 + x1) / 2
            cy = y0 + (34 if key == "create" else 41)

            factor = 1.30

            def xy(x, y):
                return cx + x * factor, cy + y * factor

            def poly(color, *values):
                coords = []

                for i in range(0, len(values), 2):
                    coords.extend(xy(values[i], values[i + 1]))

                self.poly(color, *coords)

            def oval(color, a, b, c, d):
                self.oval(color, *xy(a, b), *xy(c, d))

            def line(color, a, b, c, d, width=1):
                self.line(
                    color,
                    *xy(a, b),
                    *xy(c, d),
                    width=width
                )

            if key == "create":
                poly(
                    "#f0f0f0",
                    0, -21, 19, -13,
                    0, -4, -19, -13
                )

                poly(
                    "#e0e0e0",
                    -19, -13, 0, -4,
                    0, 20, -19, 11
                )

                poly(
                    "#4a4a4a",
                    0, -4, 19, -13,
                    19, 11, 0, 20
                )

                line("#fafafa", -18, -13, 0, -21)

            elif key == "delete":
                poly(
                    "#721422",
                    -14, -24, -6, -21,
                    3, -6, 13, -21,
                    19, -18, 7, 0,
                    19, 20, 11, 22,
                    1, 7, -10, 23,
                    -18, 20, -5, 0
                )

            elif key == "vertex":
                pts = [
                    (0, -20), (14, -12),
                    (-22, -9), (8, -4),
                    (-8, 4), (21, 8),
                    (-13, 10), (0, 21)
                ]

                edges = [
                    (0, 1), (0, 2), (0, 3),
                    (1, 5), (2, 4), (2, 6),
                    (3, 4), (3, 5), (4, 7),
                    (5, 7), (6, 7), (1, 6)
                ]

                for a, b in edges:
                    line("#202020", *pts[a], *pts[b], width=1.3)

                for x, y in pts[1:]:
                    oval(
                        "#111111",
                        x - 2.7, y - 2.7,
                        x + 2.7, y + 2.7
                    )

                oval("#d8aeb8", -7.5, -27.5, 7.5, -12.5)
                oval("#ebb8c6", -5, -25, 5, -15)

                poly(
                    "#ff9eb8",
                    0, -31.5, 2.4, -22.4,
                    10.5, -20, 2.4, -17.6,
                    0, -8.5, -2.4, -17.6,
                    -10.5, -20, -2.4, -22.4
                )

                poly(
                    "#fff0f4",
                    0, -26, 1.6, -21.6,
                    5.5, -20, 1.6, -18.4,
                    0, -14, -1.6, -18.4,
                    -5.5, -20, -1.6, -21.6
                )

            elif key == "observer":
                rx, ry = 26.5, 15

                oval("#585858", -rx, -ry, rx, ry)

                for i in range(1, 15):
                    t = i / 14
                    u = t * 0.175
                    d = rx * u

                    a = rx - d
                    b = ry * math.sqrt(1 - u)

                    value = int(92 + 163 * t ** 0.72)
                    color = f"#{value:02x}{value:02x}{value:02x}"

                    oval(color, d - a, -b, d + a, b)

                oval("#19287e", -20, -12.1, 19, 12.1)

                for i in range(1, 6):
                    t = i / 5

                    color = (
                        f"#{int(26 + 18*t):02x}"
                        f"{int(42 + 20*t):02x}"
                        f"{int(140 + 68*t):02x}"
                    )

                    oval(
                        color,
                        -19 + 3 * t,
                        -11.8 + t * 0.6,
                        18.6,
                        11.8 - t * 0.6
                    )

                oval("#030303", -10.7, -8.3, 9.7, 8.3)

            elif key == "load":
                a, b = xy(-15, -22)
                c, d = xy(20, 27)

                self.rect(a, b, c, d, "#9a9a9a")

                a, b = xy(-8, -25)
                c, d = xy(18, 25)

                self.rect(a, b, c, d, "#ffffff")

                for i in range(16):
                    t = i / 15
                    v = int(76 + 179 * t ** 0.75)
                    color = f"#{v:02x}{v:02x}{v:02x}"

                    a, b = xy(
                        -18 + 11 * i / 16,
                        -25 + (1 - t) * 4.5
                    )

                    c, d = xy(
                        -18 + 11 * (i + 1) / 16 + 0.6,
                        25
                    )

                    self.rect(a, b, c, d, color)

            elif key == "paint":
                poly(
                    "#969898",
                    -13, -5, 17, 9,
                    15, 21, 10, 26,
                    -16, 12, -18, 2
                )

                poly(
                    "#767878",
                    3, -25, 17, -19,
                    12, -6, -2, -12
                )

                poly(
                    "#8e9090",
                    3, -25, 8, -23,
                    3, -10, -2, -12
                )

                poly(
                    "#a0a2a2",
                    -11, -14, 19, 0,
                    15, 6, -15, -8
                )

                line("#c4c6c6", -11, -12, 18, 1, width=1.4)

                poly(
                    "#6d184c",
                    -15, -8, 15, 6,
                    14, 16, 11, 23,
                    7, 24, -16, 11,
                    -20, 4, -19, -3
                )

                poly(
                    "#882860",
                    -15, -7, 14, 7,
                    12, 11, -17, -3
                )

                line("#4a0d32", -17, 10, 8, 23, width=2)

            elif key == "int":
                oval("#949696", -20, -19, 23, 24)

                for radius, inverse in ((21.5, False), (15.2, True)):
                    for quadrant in range(4):
                        magenta = (quadrant % 2 == 1) != inverse

                        self.canvas.create_arc(
                            (cx - radius * factor),
                            (cy - radius * factor),
                            (cx + radius * factor),
                            (cy + radius * factor),
                            start=quadrant * 90,
                            extent=90,
                            fill="#e604ec" if magenta else "#222222",
                            outline=""
                        )

                    self.canvas.create_oval(
                        (cx - radius * factor),
                        (cy - radius * factor),
                        (cx + radius * factor),
                        (cy + radius * factor),
                        outline="#4a104e" if not inverse else "#181818"
                    )


    def draw_transport(self):
            self.panel(TRANSPORT)

            cy = (TRANSPORT[1] + TRANSPORT[3]) / 2

            for cx in (631, 696, 761):
                self.rect(
                    cx - 23, cy - 19,
                    cx + 23, cy + 19,
                    "#b5b5b5"
                )

            for x in (620, 635):
                self.rect(
                    x, cy - 12,
                    x + 7, cy + 12,
                    "#111111",
                    tags=("pause",)
                )

            self.rect(
                684, cy - 12,
                708, cy + 12,
                "#111111"
            )

            for x in (747, 760):
                self.poly(
                    "#111111",
                    x, cy - 12,
                    x + 13, cy,
                    x, cy + 12,
                    tags=("play",)
                )


    def current(self):
            if (
                self.selected is not None
                and 0 <= self.selected < len(self.objects)
            ):
                return self.objects[self.selected]

            return None


    def top_menu(self, name, x):
            entries = {
                "file": [
                    ("New scene", self.new_scene),
                    ("Open scene...", self.open_scene),
                    ("Save scene...", self.save_scene),
                    None,
                    ("Load object...", self.load_object),
                    ("Save object...", self.save_object),
                    None,
                    ("scene_test_1.dme", self.load_reference),
                    ("Exit", self.quit),
                ],

                "edit": [
                    ("Add AI                 F5", lambda: self.ai(True)),
                    ("Remove AI          F6", lambda: self.ai(False)),
                    None,
                    ("Stand                  F7", lambda: self.cone_posture(1.0)),
                    ("Rest                    F8", lambda: self.cone_posture(0.0)),
                    ("Free deformation  F9", lambda: self.cone_posture(None)),
                    None,
                    ("Edit vertex", self.vertex),
                    ("Delete object", self.delete),
                    None,
                    ("Rotate X", lambda: self.rotate_object(0, 0.15)),
                    ("Rotate Y", lambda: self.rotate_object(1, 0.15)),
                    ("Rotate Z", lambda: self.rotate_object(2, 0.15)),
                    ("Scale up", lambda: self.scale_object(1.1)),
                    ("Scale down", lambda: self.scale_object(0.9)),
                ],

                "view": [
                    ("Expand viewport    F10", self.toggle_expanded),
                    ("Observer               F11", self.observer),
                    ("Reset camera", self.reset_camera),
                    ("Toggle floor", self.toggle_floor),
                    ("Wireframe", self.toggle_wire),
                    None,
                    ("75%", lambda: self.resize(0.75)),
                    ("100%", lambda: self.resize(1.0)),
                    ("125%", lambda: self.resize(1.25)),
                    ("150%", lambda: self.resize(1.5)),
                    None,
                    ("Native title bar", self.toggle_native),
                ],

                "help": [
                    ("Controls", self.help),
                ],

                "version": [
                    ("About gris.exe", self.about),
                ],
            }

            self.popup(x, 67, entries[name])


    def icon_menu(self):
            def icons():
                self.icons = not self.icons
                self.build()

            def labels():
                self.labels = not self.labels
                self.build()

            self.popup(257, 645, [
                ("Toggle icons", icons),
                ("Toggle labels", labels),
            ])


    def create_menu(self):
            kinds = (
                "Cube", "Sphere", "Cone",
                "Square", "Circle", "Oval", "Triangle"
            )

            self.popup(143, 117, [
                (kind, lambda k=kind: self.create(k))
                for kind in kinds
            ])


    def create(self, kind):
            n = len(self.objects)

            pos = (
                -3 + (n % 4) * 2,
                0,
                15 + ((n // 4) % 5) * 2
            )

            self.objects.append(primitive(kind, pos))
            self.selected = len(self.objects) - 1
            self.tool = None

            self.update_tools()
            self.render()


    def delete(self):
            if self.current():
                self.objects.pop(self.selected)

                self.selected = (
                    len(self.objects) - 1
                    if self.objects else None
                )

            self.render()


    def vertex(self):
            self.tool = None if self.tool == "vertex" else "vertex"
            self.update_tools()
            self.render()


    def rotate_object(self, axis, amount):
            obj = self.current()

            if obj:
                obj.rotation[axis] += amount
                self.render()


    def scale_object(self, amount):
            obj = self.current()

            if obj:
                obj.scale = [
                    clamp(v * amount, 0.05, 30)
                    for v in obj.scale
                ]

                self.render()


    def observer(self):
            if self.camera.top:
                if self.saved_camera:
                    pos, yaw, pitch = self.saved_camera

                    self.camera.pos = pos
                    self.camera.yaw = yaw
                    self.camera.pitch = pitch
                    self.camera.top = False

                else:
                    self.camera.home(self.interior)

            else:
                self.saved_camera = (
                    self.camera.pos,
                    self.camera.yaw,
                    self.camera.pitch
                )

                self.camera.top = True
                self.camera.pos = (2.6, 18.5, 20)

            self.tool = None
            self.update_tools()
            self.render()


    def reset_camera(self):
            self.camera.home(self.interior)
            self.update_tools()
            self.render()


    def toggle_floor(self):
            self.floor = not self.floor
            self.render()


    def toggle_wire(self):
            self.wire = not self.wire
            self.render()


    def cone_posture(self, posture=None):
            obj = self.current()

            if obj is None or obj.behavior != "cone":
                obj = next(
                    (
                        item for item in self.objects
                        if item.behavior == "cone"
                    ),
                    None
                )

            if obj is None:
                return

            obj.ai = True
            obj.posture_lock = posture

            if posture is None and hasattr(obj, "_motion_event"):
                obj._motion_event = random.uniform(0.5, 2.0)

            self.paused = False
            self.transport_canvas.itemconfigure("pause", fill="#151515")


    def ai(self, enabled):
            obj = self.current()

            if obj is None:
                return

            obj.ai = enabled

            if not enabled:
                obj.reset()
                obj.posture = 0.0
                obj.posture_lock = None

                if hasattr(obj, "_motion_params"):
                    del obj._motion_params

            self.render()


    def paint_menu(self):
            self.tool = "paint"
            self.update_tools()

            entries = [
                (name, lambda c=color: self.paint(c))
                for name, color in PALETTE.items()
            ]

            entries.extend([
                None,
                ("Custom...", self.pick_color),
                ("Outline", self.outline),
            ])

            if self.camera.top:
                entries.append(("Clear floor", self.clear_floor))

            self.popup(258, 325, entries)


    def paint(self, color):
            obj = self.current()

            if color:
                self.brush = color

            if obj:
                obj.color = color
                obj.outline = None

            if not self.camera.top:
                self.tool = None

            self.update_tools()
            self.render()


    def pick_color(self):
            result = colorchooser.askcolor(parent=self.dialog_root())

            if result[1]:
                self.paint(result[1])


    def outline(self):
            obj = self.current()

            if obj:
                obj.outline = None if obj.outline else "#efefef"

            self.render()


    def clear_floor(self):
            self.strokes.clear()
            self.render()


    def nearest(self, x, y, radius=25):
            best = None
            distance = radius ** 2

            for oi, vi, px, py, depth in self.renderer.projected:
                d = (px - x) ** 2 + (py - y) ** 2

                if d < distance:
                    best = (oi, vi, depth)
                    distance = d

            return best


    def mouse_down(self, event, pan=False):
            if self.viewport_animating:
                return

            self.close_menu()

            x = event.x / self.scale
            y = event.y / self.scale

            self.last_mouse = (x, y)
            self.start_mouse = (x, y)

            if pan or event.state & 1:
                self.drag = "pan"
                return

            if self.tool == "vertex":
                hit = self.nearest(x, y, 12)

                if hit:
                    self.selected = hit[0]
                    self.vertex_drag = hit
                    self.drag = "vertex"
                    return

            if self.tool == "paint":
                hit = self.nearest(x, y, 14)

                if hit:
                    self.selected = hit[0]
                    self.paint_menu()
                    return

                if self.camera.top:
                    point = self.renderer.floor_point(x, y)

                    if point:
                        self.stroke = {
                            "color": self.brush,
                            "pts": [point]
                        }

                        self.strokes.append(self.stroke)
                        self.drag = "paint"
                        return

            self.drag = "orbit"


    def mouse_move(self, event):
            if self.last_mouse is None:
                return

            x = event.x / self.scale
            y = event.y / self.scale

            dx = x - self.last_mouse[0]
            dy = y - self.last_mouse[1]

            self.last_mouse = (x, y)

            if self.drag == "orbit":
                self.camera.orbit(dx, dy)

            elif self.drag == "pan":
                self.camera.pan(-dx * 0.035, dy * 0.035)

            elif self.drag == "vertex" and self.vertex_drag:
                oi, vi, depth = self.vertex_drag

                if oi >= len(self.objects):
                    return

                obj = self.objects[oi]

                _, right, up = self.camera.basis()

                unit = depth / self.renderer.focal

                shift = add(
                    mul(right, dx * unit),
                    mul(up, -dy * unit)
                )

                local = inverse_rotate(shift, obj.rotation)

                for axis in range(3):
                    delta = local[axis] / obj.scale[axis]

                    obj.base[vi][axis] += delta
                    obj.vertices[vi][axis] += delta

            elif self.drag == "paint" and self.stroke:
                point = self.renderer.floor_point(x, y)

                if point:
                    if math.dist(point, self.stroke["pts"][-1]) > 0.08:
                        self.stroke["pts"].append(point)

            self.autopan = False
            self.render()


    def mouse_up(self, event):
            x = event.x / self.scale
            y = event.y / self.scale

            if (
                self.start_mouse
                and self.drag == "orbit"
                and math.dist(self.start_mouse, (x, y)) < 3
            ):
                hit = self.nearest(x, y, 35)

                if hit:
                    self.selected = hit[0]

            self.last_mouse = None
            self.start_mouse = None
            self.drag = None
            self.vertex_drag = None
            self.stroke = None

            self.render()


    def zoom(self, amount):
            if self.viewport_animating:
                return

            self.camera.zoom(amount)
            self.render()


    def play(self):
            if not self.playing:
                self.snapshot = [
                    (
                        obj,
                        [v[:] for v in obj.vertices],
                        obj.rotation[:],
                        obj.pos[:]
                    )
                    for obj in self.objects
                ]

                self.playing = True
                self.speed = 1

            elif not self.paused:
                self.speed = {
                    1: 2,
                    2: 4,
                    4: 1
                }.get(self.speed, 1)

            self.paused = False

            self.transport_canvas.itemconfigure(
                "play",
                fill="#275529"
            )

            self.transport_canvas.itemconfigure(
                "pause",
                fill="#151515"
            )


    def pause(self):
            self.paused = not self.paused

            self.transport_canvas.itemconfigure(
                "pause",
                fill="#852020" if self.paused else "#151515"
            )

            self.transport_canvas.itemconfigure(
                "play",
                fill=(
                    "#275529"
                    if self.playing and not self.paused
                    else "#111111"
                )
            )


    def stop(self):
            self.playing = False
            self.paused = True
            self.speed = 1

            for entry in self.snapshot:
                if len(entry) != 4:
                    continue

                obj, vertices, rotation, position = entry

                if obj not in self.objects:
                    continue

                obj.rotation = rotation[:]
                obj.pos = position[:]
                obj.vertices = [v[:] for v in vertices]

                if hasattr(obj, "_motion_params"):
                    del obj._motion_params

            self.snapshot.clear()

            self.transport_canvas.itemconfigure(
                "play",
                fill="#111111"
            )

            self.transport_canvas.itemconfigure(
                "pause",
                fill="#151515"
            )

            self.render()


    def space(self):
            if self.interior:
                self.autopan = not self.autopan
                return

            if self.paused:
                self.paused = False

                self.transport_canvas.itemconfigure(
                    "pause",
                    fill="#151515"
                )

                return

            if self.playing or any(obj.ai for obj in self.objects):
                self.pause()
            else:
                self.play()


    def about(self):
            self.dialog(
                "gris.exe",
                "GRIS\n"
                f"Version {APP_VERSION}\n\n"
                "Scene authoring environment"
            )


    def help(self):
            self.dialog(
                "Controls",
                "Left drag          Orbit\n"
                "Right drag        Pan\n"
                "Scroll              Zoom\n"
                "Double click     Expand viewport\n\n"
                "F5                   Add AI\n"
                "F6                   Remove AI\n"
                "F10                 Expand viewport\n"
                "F11                 Observer\n"
                "Space             Playback\n"
                "Escape            Cancel"
            )


    def make_interior(self):
            self.extra = [
                cube((0, 0, 39), 2.5),
                ellipsoid(
                    (-16, 0, 19),
                    1.2, 1.2, 1.2,
                    "Sphere", "#59351c"
                ),
                cone((-14, 0, 18), 0.8, 1.6),
                ellipsoid(
                    (-12, 0, 19),
                    0.8, 1.6, 0.8,
                    "Oval", "#185c24"
                ),
            ]

            self.extra[2].color = "#1c4ee0"


    def new_scene(self):
            self.objects = []
            self.extra = []
            self.selected = None

            self.scene_name = "scene_test_1.dme"

            self.camera.home()
            self.saved_camera = None

            self.interior = False
            self.autopan = False
            self.floor = True
            self.wire = False
            self.tool = None

            self.playing = False
            self.paused = False
            self.snapshot.clear()

            self.strokes.clear()

            self.build()


    def load_reference(self):
            self.new_scene()

            self.objects = reference_scene()
            self.selected = len(self.objects) - 1

            self.render()


    def saves_dir(self):
            try:
                SAVES.mkdir(parents=True, exist_ok=True)
                return str(SAVES)

            except OSError:
                return str(Path.home())


    def save_scene(self):
            filename = filedialog.asksaveasfilename(
                parent=self.dialog_root(),
                title="Save scene",
                initialdir=self.saves_dir(),
                initialfile=self.scene_name,
                defaultextension=".dme",
                filetypes=[("GRIS scene", "*.dme")]
            )

            if not filename:
                return

            data = {
                "format": "gris_scene_v3",
                "objects": [obj.serialize() for obj in self.objects],
                "selected": self.selected,
                "floor_strokes": self.strokes,
                "show_pad": self.floor,
                "wire": self.wire,
                "int_mode": self.interior,
                "camera": {
                    "pos": self.camera.pos,
                    "yaw": self.camera.yaw,
                    "pitch": self.camera.pitch,
                    "topdown": self.camera.top,
                },
            }

            try:
                Path(filename).write_text(
                    json.dumps(data, indent=2),
                    encoding="utf-8"
                )

                self.scene_name = Path(filename).name
                self.update_title()

            except Exception as error:
                messagebox.showerror("Save scene", str(error))


    def open_scene(self):
            filename = filedialog.askopenfilename(
                parent=self.dialog_root(),
                title="Open scene",
                initialdir=self.saves_dir(),
                filetypes=[
                    ("GRIS scene", "*.dme"),
                    ("All files", "*"),
                ]
            )

            if not filename:
                return

            try:
                data = json.loads(
                    Path(filename).read_text(encoding="utf-8")
                )

                objects = [
                    Mesh.deserialize(obj)
                    for obj in data["objects"]
                ]

                self.objects = objects
                self.snapshot.clear()

                self.playing = False
                self.paused = False

                selected = data.get("selected")

                self.selected = (
                    selected
                    if isinstance(selected, int)
                    and 0 <= selected < len(objects)
                    else (0 if objects else None)
                )

                self.strokes = data.get("floor_strokes", [])
                self.floor = data.get("show_pad", True)
                self.wire = data.get("wire", False)
                self.interior = data.get("int_mode", False)

                camera = data.get("camera", {})

                self.camera.pos = tuple(
                    camera.get("pos", (0, 2.4, 0))
                )

                self.camera.yaw = float(camera.get("yaw", 0))
                self.camera.pitch = float(camera.get("pitch", 0))
                self.camera.top = camera.get("topdown", False)

                if self.interior:
                    self.make_interior()

                self.scene_name = Path(filename).name
                self.build()

            except Exception as error:
                messagebox.showerror("Open scene", str(error))


    def save_object(self):
            obj = self.current()

            if obj is None:
                return

            filename = filedialog.asksaveasfilename(
                parent=self.dialog_root(),
                initialdir=self.saves_dir(),
                initialfile=f"{obj.name}.gobj",
                defaultextension=".gobj",
                filetypes=[
                    ("GRIS object", "*.gobj"),
                    ("Wavefront OBJ", "*.obj"),
                ]
            )

            if not filename:
                return

            try:
                path = Path(filename)

                if path.suffix.lower() == ".obj":
                    lines = []

                    for x, y, z in obj.vertices:
                        lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")

                    for face in obj.faces:
                        indices = " ".join(str(i + 1) for i in face)
                        lines.append(f"f {indices}")

                    path.write_text(
                        "\n".join(lines) + "\n",
                        encoding="utf-8"
                    )

                else:
                    path.write_text(
                        json.dumps(obj.serialize(), indent=2),
                        encoding="utf-8"
                    )

            except Exception as error:
                messagebox.showerror("Save object", str(error))


    def load_object(self):
            filename = filedialog.askopenfilename(
                parent=self.dialog_root(),
                initialdir=self.saves_dir(),
                filetypes=[
                    ("GRIS object", "*.gobj"),
                    ("Wavefront OBJ", "*.obj"),
                    ("All files", "*"),
                ]
            )

            if not filename:
                return

            try:
                path = Path(filename)

                if path.suffix.lower() == ".obj":
                    obj = self.read_obj(path)

                else:
                    obj = Mesh.deserialize(
                        json.loads(path.read_text(encoding="utf-8"))
                    )

                self.objects.append(obj)
                self.selected = len(self.objects) - 1

                self.render()

            except Exception as error:
                messagebox.showerror("Load object", str(error))


    def read_obj(self, path):
            vertices = []
            faces = []

            with path.open(encoding="utf-8", errors="ignore") as file:
                for line in file:
                    parts = line.split()

                    if not parts:
                        continue

                    if parts[0] == "v" and len(parts) >= 4:
                        vertices.append(
                            tuple(float(n) for n in parts[1:4])
                        )

                    elif parts[0] == "f" and len(parts) >= 4:
                        face = []

                        for item in parts[1:]:
                            index = int(item.split("/")[0])

                            if index < 0:
                                index += len(vertices)
                            else:
                                index -= 1

                            face.append(index)

                        if all(0 <= i < len(vertices) for i in face):
                            faces.append(tuple(face))

            if not vertices or not faces:
                raise ValueError("No valid geometry.")

            minimum = [
                min(v[i] for v in vertices)
                for i in range(3)
            ]

            maximum = [
                max(v[i] for v in vertices)
                for i in range(3)
            ]

            span = max(
                maximum[i] - minimum[i]
                for i in range(3)
            ) or 1

            cx = (minimum[0] + maximum[0]) / 2
            cz = (minimum[2] + maximum[2]) / 2

            vertices = [
                (
                    (x - cx) * 2 / span,
                    (y - minimum[1]) * 2 / span,
                    (z - cz) * 2 / span,
                )
                for x, y, z in vertices
            ]

            return Mesh(path.stem, vertices, faces)



def main():
    app = Gris()
    app.run()


if __name__ == "__main__":
    main()
