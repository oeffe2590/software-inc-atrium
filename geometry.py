"""Helpers for generating Atrium geometry."""

import json
from array import array
from dataclasses import dataclass
from math import ceil, floor, sqrt

from PIL import Image, ImageDraw, ImageFont


PALETTE = {
    "shadow": (17, 22, 29),
    "black": (25, 30, 39),
    "graphite": (44, 51, 62),
    "steel": (66, 78, 93),
    "silver": (124, 142, 158),
    "light": (173, 189, 202),
    "vent": (32, 39, 49),
    "blue": (42, 159, 241),
    "mint": (60, 220, 179),
    "amber": (252, 173, 61),
    "copper": (167, 107, 58),
    "screen": (15, 58, 75),
}


SWATCH_SIZE = 32


TEXTURE_WIDTH = 512


FLOOR_GRID_CLEARANCE = 0.004


@dataclass(frozen=True)
class Part:
    x: float
    y: float
    z: float
    width: float
    height: float
    depth: float
    color: str

    def faces(self):
        x0, x1 = self.x - self.width / 2, self.x + self.width / 2
        y0, y1 = self.y - self.height / 2, self.y + self.height / 2
        z0, z1 = self.z - self.depth / 2, self.z + self.depth / 2
        points = ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                  (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
        for indices, normal in (
            ((0, 3, 2, 1), (0, 0, -1)),
            ((4, 5, 6, 7), (0, 0, 1)),
            ((0, 4, 7, 3), (-1, 0, 0)),
            ((1, 2, 6, 5), (1, 0, 0)),
            ((0, 1, 5, 4), (0, -1, 0)),
            ((3, 7, 6, 2), (0, 1, 0)),
        ):
            yield tuple(points[index] for index in indices), normal


def floor_grid_fields(width, depth):
    if any(size < 1 or size != int(size) for size in (width, depth)):
        raise ValueError(f"Expected whole grid cells, got {width} × {depth}")
    # Beta 2.0.8 snaps to a grid line when the flag is true, and to a cell center otherwise.
    return f"        OnXEdge {width % 2 == 0}\n        OnYEdge {depth % 2 == 0}\n"


def floor_grid_boundary(width, depth):
    half_width = (width - FLOOR_GRID_CLEARANCE) / 2
    half_depth = (depth - FLOOR_GRID_CLEARANCE) / 2
    return " ".join(
        f"[ {sign_x * half_width:.4f}; {sign_z * half_depth:.4f} ]"
        for sign_x, sign_z in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    )


def save_obj(path, parts, palette=PALETTE, *, index_positions=False):
    # A slightly inset sample in each swatch avoids filtering into adjacent colors.
    lines = ["# Original RealRack model"]
    colors = tuple(palette)
    if len(colors) * SWATCH_SIZE > TEXTURE_WIDTH:
        raise ValueError("Material swatches exceed the texture width")
    lines.extend(f"vt {(index + 0.5) * SWATCH_SIZE / TEXTURE_WIDTH:.8f} 0.5" for index in range(len(colors)))
    normal_indices = {normal: index for index, normal in enumerate(
        ((0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0)), start=1)}
    positions = {}
    vertex_count = 0
    geometry = []
    for part in parts:
        uv = colors.index(part.color) + 1
        for points, normal in part.faces():
            normal = tuple(round(component, 7) for component in normal)
            normal_index = normal_indices.setdefault(normal, len(normal_indices) + 1)
            # OBJ indexes positions independently of UVs and hard-edge normals.
            corners = []
            for x, y, z in points:
                vertex = f"v {x:.6f} {y:.6f} {z:.6f}"
                index = positions.get(vertex) if index_positions else None
                if index is None:
                    vertex_count += 1
                    index = vertex_count
                    geometry.append(vertex)
                    if index_positions:
                        positions[vertex] = index
                corners.append(f"{index}/{uv}/{normal_index}")
            for index in range(1, len(corners) - 1):
                geometry.append(f"f {corners[0]} {corners[index]} {corners[index + 1]}")
    lines.extend(f"vn {nx} {ny} {nz}" for nx, ny, nz in normal_indices)
    lines.extend(geometry)
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def save_texture(path, palette=PALETTE):
    texture = Image.new("RGB", (TEXTURE_WIDTH, 128), palette["black"])
    draw = ImageDraw.Draw(texture)
    for index, rgb in enumerate(palette.values()):
        draw.rectangle((index * SWATCH_SIZE, 0, (index + 1) * SWATCH_SIZE - 1, texture.height - 1), fill=rgb)
    texture.save(path)


def spec_string(value):
    return json.dumps(value, ensure_ascii=False)


def dot(left, right):
    return sum(a * b for a, b in zip(left, right))


def unit(vector):
    length = sqrt(dot(vector, vector))
    return tuple(value / length for value in vector)


def cross(left, right):
    x, y, z = left
    a, b, c = right
    return y * c - z * b, z * a - x * c, x * b - y * a


def font(size, bold=False):
    family = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(family, size)
    except OSError:
        return ImageFont.load_default(size=size)


def render(parts, size, maximum=0, view=(1.68, 1.44, 2.5), palette=PALETTE):
    camera = unit(view)
    right = unit(cross((0, 1, 0), camera))
    up = cross(camera, right)
    light = unit((-1, 2.3, 2))
    faces = []
    for part in parts:
        for points, normal in part.faces():
            if dot(camera, normal) > 0:
                vertices = [(dot(point, right), -dot(point, up), dot(point, camera)) for point in points]
                shade = 0.64 + 0.49 * max(0, dot(light, normal))
                color = tuple(min(255, round(value * shade)) for value in palette[part.color])
                faces.append((vertices, (*color, 255)))
    x_values, y_values, _ = zip(*(point for vertices, _ in faces for point in vertices))
    x_min, x_max = min(x_values), max(x_values)
    y_min, y_max = min(y_values), max(y_values)
    edge = 2 * size
    scale = edge * 0.85 / max(x_max - x_min, y_max - y_min, maximum)
    x_offset = (edge - (x_min + x_max) * scale) / 2
    y_offset = edge * 0.91 - y_max * scale if maximum else (edge - (y_min + y_max) * scale) / 2

    canvas = Image.new("RGBA", (edge, edge))
    pixels = canvas.load()
    depth = array("f", [float("-inf")]) * (edge * edge)
    for vertices, color in faces:
        corners = [(x * scale + x_offset, y * scale + y_offset, z) for x, y, z in vertices]
        x0, y0, z0 = corners[0]
        ux, uy, uz = (value - origin for value, origin in zip(corners[1], corners[0]))
        vx, vy, vz = (value - origin for value, origin in zip(corners[-1], corners[0]))
        determinant = ux * vy - uy * vx
        x_values, y_values, _ = zip(*corners)
        x_start, x_stop = max(0, floor(min(x_values))), min(edge, ceil(max(x_values)))
        y_start, y_stop = max(0, floor(min(y_values))), min(edge, ceil(max(y_values)))
        for y in range(y_start, y_stop):
            dy = y + 0.5 - y0
            for x in range(x_start, x_stop):
                dx = x + 0.5 - x0
                u = (dx * vy - dy * vx) / determinant
                v = (ux * dy - uy * dx) / determinant
                if 0 <= u <= 1 and 0 <= v <= 1 and (len(corners) != 3 or u + v <= 1):
                    z = z0 + u * uz + v * vz
                    index = y * edge + x
                    if z > depth[index]:
                        depth[index] = z
                        pixels[x, y] = color
    return canvas.resize((size, size), Image.Resampling.LANCZOS)
