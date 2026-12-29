#!/usr/bin/env python3
"""Audit the assembled meshes, placement boundaries, and reachable Aula use points."""

import argparse
from functools import lru_cache
from math import cos, isfinite, radians, sin
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
PAIR_RE = re.compile(r"\[\s*([-\d.]+);\s*([-\d.]+)\s*\]")
VECTOR_RE = re.compile(r"\[\s*([-\d.]+);\s*([-\d.]+);\s*([-\d.]+)\s*\]")


def vector(text, key):
    value = re.search(rf"\b{key}\s+{VECTOR_RE.pattern}", text)
    return tuple(map(float, value.groups())) if value else None


def field(text, key, default=""):
    record = re.search(rf"^        {key} (.+)$", text, re.M)
    return record[1] if record else default


def polygon(text, key):
    return [tuple(map(float, point)) for point in PAIR_RE.findall(field(text, key))]


def polygon_area(points):
    return sum(x0 * z1 - x1 * z0 for (x0, z0), (x1, z1) in zip(points, points[1:] + points[:1])) / 2


def inside(point, polygon_points):
    x, z = point
    crossed = False
    for (x0, z0), (x1, z1) in zip(polygon_points, polygon_points[1:] + polygon_points[:1]):
        if (z0 > z) != (z1 > z) and x < x0 + (x1 - x0) * (z - z0) / (z1 - z0):
            crossed = not crossed
    return crossed


@lru_cache(maxsize=None)
def mesh_points(path):
    vertices = [tuple(map(float, line.split()[1:])) for line in path.read_text().splitlines()
                if line.startswith("v ")]
    assert vertices and all(all(map(isfinite, vertex)) for vertex in vertices), path
    return [(-x, y, z) for x, y, z in vertices]


def stages(record):
    position = vector(record, "Position")
    rotation = vector(record, "Rotation")
    scale = vector(record, "Scale") or (1, 1, 1)
    assert position is not None and rotation is not None, record
    assert rotation[0] == rotation[2] == 0, record
    return position, radians(rotation[1]), scale


def transform(points, stage):
    (px, py, pz), angle, (sx, sy, sz) = stage
    sine, cosine = sin(angle), cos(angle)
    return [(x * sx * cosine + z * sz * sine + px, y * sy + py, -x * sx * sine + z * sz * cosine + pz)
            for x, y, z in points]


def bounds(points):
    return tuple((min(axis), max(axis)) for axis in zip(*points))


def assembled_points(mod, text):
    models = re.search(r"^    Models \[\n(.*?)^    \]", text, re.M | re.S)
    assert models, text[:90]
    anchors = {name: record for name, record in re.findall(
        r'^        \{ Name "([^"]+)"; (Position [^\n]+)', text, re.M
    )}
    meshes = []
    for model in re.findall(r"^        \{\n(.*?)^        \}", models[1], re.M | re.S):
        name = re.search(r'ComponentName "([^"]+)"', model)[1]
        filename = re.search(r'File "([^"]+)"', model)[1]
        anchors[name] = model
        meshes.append((name, filename))

    for name, filename in meshes:
        points = mesh_points(mod / filename)
        parent = name
        visited = set()
        while parent:
            assert parent not in visited and parent in anchors, (filename, parent)
            visited.add(parent)
            record = anchors[parent]
            points = transform(points, stages(record))
            link = re.search(r'TransformParent "([^"]+)"', record)
            parent = link[1] if link else None
        yield name, points


def check_passage(text, path, body, navigation, build):
    open_side = -1 if path.stem.endswith("links") else 1
    assert all(x * open_side <= 1e-5 for x, y, _ in body if y > 0.015), path
    assert all(x * open_side < 0 for x, _ in navigation), path
    assert max(x for x, _ in build) - min(x for x, _ in build) == 1.996, path
    collider = re.search(r"^    BoxCollider \{(.*?)^    \}", text, re.M | re.S)
    assert collider, path
    center = vector(collider[1], "center")
    size = vector(collider[1], "size")
    assert center[0] * open_side + size[0] / 2 <= 0.001, path
    assert all(not inside((x * open_side, z), navigation) for x in (0.15, 0.5, 0.85)
               for z in (-0.45, 0, 0.45)), path


def check_surfaces(mod, path, text, body):
    records = re.findall(r'\{ ComponentName "AulaSurface(\d+)"; Name "OnTable"; (.*?) \}', text)
    expected_counts = {"counter-straight": 2, "counter-straight-xl": 3, "reception-desk-xl": 2,
                       "reception-security": 2, "lounge-table": 2}
    assert len(records) == expected_counts.get(path.stem, 1), path
    radius = max(float(field((mod / f"{stem}.tyd").read_text(), "SurfaceSnapRadius"))
                 for stem in ("plant-table", "table-lamp"))
    for number, (index, record) in enumerate(records):
        assert int(index) == number and "CheckValid False" in record
        x, y, z = vector(record, "Position")
        points = [(round(x + float(dx), 4), round(z + float(dz), 4))
                  for dx, dz in PAIR_RE.findall(record.split("Surface ")[1])]
        assert len(points) == 4 and polygon_area(points) > 0
        (left, right), (back, front) = bounds(points)
        assert min(x - left, right - x, z - back, front - z) >= radius, path
        assert any(abs(vy - y) < 1e-5 for _, vy, _ in body), path
        assert not any(left < vx < right and back < vz < front and vy > y + 0.001
                       for vx, vy, vz in body), path
        if path.stem == "reception-security":
            assert (right <= -0.66 or left >= 0.66) and back >= -0.74 and front <= -0.22
        elif path.stem == "lounge-table":
            assert abs(y - 0.3985) < 1e-5 and -0.39 <= back < front <= 0.39
        elif path.stem == "counter-low":
            assert y == 0.76 and -0.27 <= back < front <= 0.48
        else:
            assert y == 0.98 and -0.27 <= back < front <= 0.25
            if path.stem.startswith("counter-passage-"):
                assert (right < 0 if path.stem.endswith("rechts") else left > 0), path
            if path.stem.startswith("reception-desk"):
                assert right <= -0.73 or left >= 0.15, path
            if path.stem.startswith("counter-corner"):
                assert -0.26 <= left < right <= 0.26


def check_corner_stair(path, text, body, build, nav):
    turn = -1 if "mirrored" in path.stem else 1
    core = path.stem.endswith("-core")
    dx, dz = (-0.5 * turn, 0.5) if core else (0, 0)
    assert field(text, "OnXEdge") == field(text, "OnYEdge") == str(not core), path
    assert polygon(text, "MeshBoundary") == build, path
    if core:
        # The placement origin must stay on the landing, away from the core walls.
        for shape in (build, nav):
            assert all(inside((x, z), shape) for x in (-0.25, 0.25) for z in (-0.25, 0.25)), path
    body = [(x - dx, y, z - dz) for x, y, z in body]
    build = [(x - dx, z - dz) for x, z in build]
    nav = [(x - dx, z - dz) for x, z in nav]
    assert field(text, "GenerateBoundaryOnStart") == "False", path
    assert len(build) == len(nav) == 6, path
    # The inner quadrant is a 1 m room with a 12.5 cm wall face extending into each run.
    def clears_room(x, z):
        return x * turn >= 0.1399 or z <= -0.1399

    opening = next(line for line in text.splitlines() if 'Name "AulaStairOpening"' in line)
    x, y, z = vector(opening, "Position")
    assert abs(x - dx - 0.11 * turn) < 1e-6 and y == 2 and abs(z - dz + 0.11) < 1e-6, path
    boxes = re.findall(r"^    BoxCollider \{\n(.*?)^    \}", text, re.M | re.S)
    assert len(boxes) == text.count("BoxCollider { RemoveComponent True }") == 3, path
    centers = set()
    for box in boxes:
        anchor = re.search(r'TransformParent "([^"]+)"', box)[1]
        record = next(line for line in text.splitlines() if f'Name "{anchor}"' in line)
        x, _, z = vector(record, "Position")
        cx, _, cz = vector(box, "center")
        w, _, d = vector(box, "size")
        x, z = x + cx - dx, z + cz - dz
        assert clears_room(x - turn * w / 2, z + d / 2), path
        assert inside((x, z), build), path
        centers.add((x > 0, z > 0))
    assert len(centers) == 3, path
    assert all(clears_room(x, z) for x, _, z in body), path
    assert all(abs(x) <= 1.001 and abs(z) <= 1.001 and -0.011 <= y <= 2.005 for x, y, z in body), path
    for polygon_points in (build, nav):
        assert all(clears_room(x, z) for x, z in polygon_points), path
        for x in range(-20, 3):
            for z in range(-2, 21):
                assert not inside((turn * x / 20, z / 20), polygon_points), path
        for x, z in ((0.5, 0.5), (0.5, -0.5), (-0.5, -0.5)):
            assert inside((turn * x, z), polygon_points), path
    route = [vector(line, "Position") for line in text.splitlines() if 'Name "AulaStairWaypoint' in line]
    route = [(x - dx, y, z - dz) for x, y, z in route]
    assert len(route) == 5 and route[0][1] == 0 and route[-1][1] == 2, path
    for (x, y, z), (end_x, end_y, end_z) in zip(route, route[1:]):
        assert y <= end_y, path
        for step in range(21):
            px = turn * (x + (end_x - x) * step / 20)
            pz = z + (end_z - z) * step / 20
            assert max(px, -pz) >= 0.38, path


def check_sliding_doors(path, text, models):
    count = 2 if path.stem == "security-gate" else 1
    half = count / 2 - 0.072
    frame, pane = "Leaf", "LeafGlass"
    assert float(field(text, "Height2")) == 2 and bounds(models["Body"])[1] == (0, 2), path
    assert text.count("Scale True") == count, path
    assert text.count("Rotation [ 0; 90; 0 ]") == count, path
    for index in range(1, count + 1):
        (left, right), (low, high), (back, front) = bounds(models[f"{frame}{index}"])
        (glass_left, glass_right), (bottom, top), (rear, face) = bounds(models[f"{pane}{index}"])
        assert abs(left - (-half if index == 1 else 0)) < 0.0001, path
        assert abs(right - (half if index == count else 0)) < 0.0001, path
        assert left < glass_left < glass_right < right and low < bottom < top < high, path
        assert back < rear < face < front and front - back < 0.18, path
        assert abs(low - 0.012) < 0.0001 and abs(high - 1.862) < 0.0001, path
        assert abs(front + back) < 0.0001, path


def audit(mod):
    totals = {"floor": 0, "wall": 0, "ceiling": 0, "segment": 0, "inherited": 0}
    outliers = []
    seats = {"sofa-straight": 2, "sofa-corner": 1, "lounge-chair": 1, "gallery-bench": 2}
    for path in sorted(mod.glob("*.tyd")):
        text = path.read_text()
        if not text.startswith(("Furniture\n", "RoomSegment\n")):
            continue
        model_groups = list(assembled_points(mod, text))
        body = [point for name, vertices in model_groups for point in vertices]
        (x_min, x_max), (y_min, y_max), (z_min, z_max) = bounds(body)
        build, nav = polygon(text, "BuildBoundary"), polygon(text, "NavBoundary")
        for shape in (build, nav):
            assert not shape or len(shape) >= 3 and polygon_area(shape) > 0, path
        if nav:
            assert build
            box = bounds(build)
            assert all(box[0][0] - 0.006 <= x <= box[0][1] + 0.006 and
                       box[1][0] - 0.006 <= z <= box[1][1] + 0.006 for x, z in nav), path

        if path.stem in ("security-gate", "stairwell-door"):
            check_sliding_doors(path, text, dict(model_groups))
        if text.startswith("RoomSegment"):
            totals["segment"] += 1
            collider = re.search(r"^    BoxCollider \{(.*?)^    \}", text, re.M | re.S)
            assert collider, path
            cx, cy, cz = vector(collider[1], "center")
            sx, sy, sz = vector(collider[1], "size")
            assert abs(float(field(text, "WallWidth")) - sx) < 0.001, path
            assert cx - sx / 2 - 0.006 <= x_min <= x_max <= cx + sx / 2 + 0.006, path
            assert cy - sy / 2 - 0.006 <= y_min <= y_max <= cy + sy / 2 + 0.006, path
            assert cz - sz / 2 - 0.006 <= z_min <= z_max <= cz + sz / 2 + 0.006, path
            assert (field(text, "IsConnector") == "True") == (field(text, "Type") == '"Door"'), path
        elif path.stem.startswith("stair-quarter"):
            totals["floor"] += 1
            check_corner_stair(path, text, body, build, nav)
        elif not build:
            totals["inherited"] += 1
            assert path.stem.startswith(("stair-", "elevator-")) or path.stem == "reception-chair", path
        else:
            placement = ("ceiling" if field(text, "CeilingFixture") == "True"
                         else "wall" if field(text, "WallFurn") == "True" else "floor")
            totals[placement] += 1
            (build_x_min, build_x_max), (build_z_min, build_z_max) = bounds(build)
            excess = max(build_x_min - x_min, x_max - build_x_max, build_z_min - z_min, z_max - build_z_max,
                         float(field(text, "Height1")) - y_min, y_max - float(field(text, "Height2")))
            if excess > 0.009:
                outliers.append((path.stem, round(excess, 4)))

        interactions = re.findall(r'\{ Name "(Use|Visit|Repair)"; Position (\[[^\]]+\]);', text)
        if path.stem in ("reception-desk", "reception-desk-xl", "security-desk", "reception-security", *seats):
            assert sum(action == "Use" for action, _ in interactions) == seats.get(path.stem, 1), path
            for action, position in interactions:
                x, _, z = map(float, VECTOR_RE.fullmatch(position).groups())
                assert not inside((x, z), nav), (path, action, position)
        if path.stem.startswith("reception-desk"):
            assert 'ReceptionDesk {' in text and 'Furn self' in text
            assert sum(action == "Visit" for action, _ in interactions) == 1, path
        if path.stem in ("security-desk", "reception-security"):
            assert field(text, "Type") == '"SurveillanceDesk"' and 'Furn self' in text
            assert len(re.findall(r"ComponentName \"AulaMonitor\d\"", text)) == 4, path
        if path.stem.startswith(("counter-", "reception-desk")) or path.stem in ("reception-security", "lounge-table"):
            check_surfaces(mod, path, text, body)
        if path.stem in ("plant-table", "table-lamp"):
            assert field(text, "SnapsTo") == '[ "OnTable" ]' and field(text, "IsSnapping") == "True"
            assert nav == [] and field(text, "BlocksFloor") == "False"
        if path.stem.startswith("waterfall-"):
            collider = text.split("BoxCollider {")[1]
            assert vector(collider, "size")[:2] == (float(field(text, "WallWidth")), 2.0)
            assert bool(nav) == path.stem.endswith(("-single", "-base"))
        if path.stem.startswith("counter-passage-"):
            check_passage(text, path, body, nav, build)
        if path.stem.startswith("railing-"):
            assert nav and not inside((0, 0), nav)
            assert inside((0, 0.4), nav)
        if path.stem in ("landing-tile", "floor-grille"):
            assert nav == [] and field(text, "BlocksFloor") == "False" and y_max <= 0.055

    assert not outliers, outliers
    print(f"{sum(totals.values())} Objekte geprüft: " + ", ".join(f"{key}={value}" for key, value in totals.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    audit(args.root / "Furniture" / "realrack-aula")
