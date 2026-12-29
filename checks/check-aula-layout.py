#!/usr/bin/env python3
"""Check bounds, collision spacing, and glass seams of the Aula pack."""

from pathlib import Path
import argparse
import math
import re

from PIL import Image


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
ROOT = parser.parse_args().root / "Furniture" / "realrack-aula"


def points(filename):
    raw = [tuple(map(float, line.split()[1:])) for line in (ROOT / filename).read_text().splitlines()
           if line.startswith("v ")]
    return [(-x, y, z) for x, y, z in raw]


def bounds(vertices, axis):
    return min(p[axis] for p in vertices), max(p[axis] for p in vertices)


def field(definition, key):
    return re.search(rf"^        {key} (.+)$", definition, re.M)[1]


def verify_row(name, width, depth):
    definition = (ROOT / f"{name}.tyd").read_text()
    assert field(definition, "OnXEdge") == str(width % 2 == 0), name
    assert field(definition, "OnYEdge") == str(depth % 2 == 0), name
    geometry = points(f"{name}.obj")
    assert bounds(geometry, 0) == (-width / 2, width / 2), name
    polygon = list(map(float, re.findall(r"-?\d+\.\d+", field(definition, "BuildBoundary"))))
    assert math.isclose(max(polygon[0::2]) - min(polygon[0::2]), width - 0.004), name
    assert math.isclose(max(polygon[1::2]) - min(polygon[1::2]), depth - 0.004), name


for slug, width in (
    ("counter-single", 1), ("counter-straight", 2), ("counter-corner", 1), ("counter-end", 1), ("counter-low", 1),
    ("counter-straight-xl", 3), ("counter-corner-mirrored", 1),
    ("sofa-straight", 2), ("sofa-corner", 1), ("lounge-table", 2),
    ("planter-row", 2), ("landing-tile", 2), ("gallery-bench", 2),
    ("reception-desk", 2), ("reception-desk-xl", 3), ("security-guide", 1), ("security-guide-long", 2),
    ("railing-1", 1), ("railing-2", 2), ("railing-corner", 1), ("railing-corner-mirrored", 1),
):
    verify_row(slug, width, 1)
assert bounds(points("reception-desk.obj"), 2)[0] >= -0.28

for slug, waypoint_count in (("stair-straight", 2), ("stair-quarter", 5), ("stair-quarter-mirrored", 5),
                             ("stair-quarter-core", 5), ("stair-quarter-mirrored-core", 5)):
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert field(spec, "Category").startswith('[ "Construction"')
    names = re.findall(r"AulaStairWaypoint\d+", field(spec, "OffsetPoints"))
    assert len(set(names)) == waypoint_count
    for name in names:
        assert spec.index(f'Name "{name}"; Position [') < spec.index("OffsetPoints")
    assert spec.index(f'Name {field(spec, "CustomHoleTransform")}; Position [') < spec.index("CustomHoleTransform")

for slug, door_count in (("elevator-1", 1), ("elevator-2", 2), ("elevator-2-xl", 2)):
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert field(spec, "Category").startswith('[ "Construction"')
    assert spec.count("Scale True") == door_count
    names = re.findall(r"AulaLiftHinge\d+", field(spec, "ElevatorDoors"))
    assert len(names) == door_count
    for index, name in enumerate(names, 1):
        setup = spec.index(f'TransformParent "{name}"\n        Scale True')
        anchor = spec.index(f'Name "{name}"; Position [')
        assert anchor < setup < spec.index("ElevatorDoors"), slug
        leaf = points(f"{slug}-leaf-{index}.obj")
        x_extent, z_extent = bounds(leaf, 0), bounds(leaf, 2)
        assert z_extent[1] - z_extent[0] > 4 * (x_extent[1] - x_extent[0]), slug

for slug, mode, is_controller in (
    ("air-handler", "Cooling", True), ("heating-station", "Heating", True),
    ("wall-grille", "Cooling", False), ("floor-grille", "Cooling", False), ("heat-outlet", "Heating", False),
):
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert field(spec, "TemperatureController") == str(is_controller)
    assert field(spec, "TemperatureOutput") == str(not is_controller)
    assert field(spec, "TempControlType") == f'"{mode}"'
    assert f'Name {field(spec, "TempAccessPoint")}; Position [' in spec

for width in (1, 2):
    verify_row(f"security-cabinet-{width}", width, 1)

for slug in ("security-gate", "stairwell-door"):
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert spec.count("RemoveComponent True") == spec.count("Owner self")
    assert spec.count("IsSegment True") == spec.count("Owner self")
print("modulare Reihen, Schrankraster und Türzuordnung geprüft.")

speed_gate = (ROOT / "security-speed-gate.tyd").read_text()
assert speed_gate.startswith("RoomSegment")
assert field(speed_gate, "IsConnector") == "True"
assert field(speed_gate, "Type") == '"Door"'
assert speed_gate.count("Scale True") == 2
assert speed_gate.index("Transforms [") < speed_gate.index("Models [")

assert "SecurityPlaque" not in (ROOT / "reception-security.tyd").read_text()
assert "security-counter-plaque" not in (ROOT / "materials.tyd").read_text()
plates = list(ROOT.glob("directory-*-face.obj"))
assert len(plates) == 11
for stem in (p.stem for p in plates):
    plate = (ROOT / f"{stem}.obj").read_text()
    vertices = points(f"{stem}.obj")
    assert vertices[0][0] < vertices[1][0], stem
    assert re.search(r"^vt 0 0$\n^vt 1 0$", plate, re.M), stem
    assert re.search(r"^f 3/3/1 2/2/1 1/1/1$", plate, re.M), stem

for stem, front in (("counter-straight", 0.50), ("reception-security", -1.0)):
    slab = [point for point in points(f"{stem}.obj") if math.isclose(point[1], 0.98)]
    assert slab
    assert math.isclose(min(point[0] for point in slab), -1.0)
    if front > 0:
        assert math.isclose(max(point[2] for point in slab), front - 0.008)
    else:
        assert math.isclose(min(point[2] for point in slab), front + 0.008)
print("Aufzugtüren, Schildleserichtung, Schleusenmodule und gemeinsame Thekenfront geprüft.")

for slug, cable_count in (("ceiling-led", 2), ("ceiling-panel-round", 1),
                          ("ceiling-panel-long", 2), ("ceiling-spot-trio", 2)):
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert field(spec, "CeilingFixture") == "True", slug
    assert field(spec, "AtriumFixture") == "True", slug
    assert field(spec, "AtriumObject") == '"AulaCeilingSuspension"', slug
    assert field(spec, "ReverseAtriumScale") == "False", slug
    support = re.search(r'ComponentName "AulaCeilingSuspension"(.*?)\}', spec, re.S)[1]
    assert f'File "{slug}-suspension.obj"' in support
    position = float(re.search(r'Position \[ [\d.]+; ([\d.]+);', support)[1])
    scale = float(re.search(r'Scale \[ [\d.]+; ([\d.]+);', support)[1])
    assert math.isclose(position + scale, 2), slug
    cables = points(f"{slug}-suspension.obj")
    assert bounds(cables, 1) == (0, 1), slug
    columns = {0 if abs(x) < 0.1 else math.copysign(1, x) for x, _, _ in cables}
    assert max(abs(x) for x, _, _ in cables) <= 1, slug
    assert len(columns) == cable_count, slug
    assert 'Lights [ Emitter ]' in spec, slug

print("Einheitsseile, Deckenanschlüsse und Leuchtenreferenzen geprüft.")


def end_profile(vertices, x_end):
    return {(round(y, 5), round(z, 5)) for x, y, z in vertices if math.isclose(x, x_end, abs_tol=1e-6)}


profile = end_profile(points("counter-straight.obj"), 1)
assert max(y for y, z in profile) == 1.14
assert min(z for y, z in profile if y == 1.14) == 0.26
assert min(z for y, z in profile if y == 0.98) == -0.272
for slug, side in (("counter-corner", 1), ("counter-corner-mirrored", -1)):
    corner = points(f"{slug}.obj")
    assert end_profile(corner, -0.5 * side) == profile, slug
    assert end_profile([(z, y, side * x) for x, y, z in corner], -0.5) == profile, slug
    assert all(x * side >= -0.28 or z >= -0.28 for x, y, z in corner), slug
    assert all(x * side >= 0.26 or z >= 0.26 for x, y, z in corner if y == 1.14), slug

for slug, width in (("reception-desk", 2), ("reception-desk-xl", 3), ("counter-single", 1),
                    ("counter-straight-xl", 3), ("counter-end", 1)):
    for side in (-1, 1):
        assert profile <= end_profile(points(f"{slug}.obj"), side * width / 2), slug
security = [(-x, y, -z - 0.5) for x, y, z in points("reception-security.obj")]
for side in (-1, 1):
    assert end_profile(security, side) == profile

for width in (1, 2, 3):
    slug = f"security-sidelight-{width}"
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert field(spec, "WallWidth") == str(width)
    assert field(spec, "OnlyInterior") == "True" and field(spec, "Type") == '"Window"'
    assert field(spec, "IsConnector") == "False"
    assert bounds(points(f"{slug}.obj"), 0) == (-width / 2, width / 2)
    assert bounds(points(f"{slug}-glass.obj"), 1) == (0.07, 1.964)
lane = (ROOT / "security-lane.tyd").read_text()
assert bounds(points("security-lane.obj"), 0) == (-0.114, 0.114)
assert bounds(points("security-lane.obj"), 2) == (-1.0, 1.0)
assert "DoorScript" not in lane and 'Type "Door"' not in lane
print("Beide Eckprofile, Kundenkante, Arbeitsplatzanschlüsse und Schleusenfenster geprüft.")

for width in (2, 4):
    face = f"cascade-{width}"
    assert bounds(points(f"{face}.obj"), 1) == (-1, 1)
    with Image.open(ROOT / f"{face}.png") as texture:
        assert texture.size == (width * 256, 1024)
        top = texture.crop((0, 0, texture.width, 512))
        bottom = texture.crop((0, 512, texture.width, 1024))
        assert top.tobytes() == bottom.tobytes()
        assert len(top.getcolors(maxcolors=1024)) > 64
    for level in ("single", "base", "middle", "top"):
        spec = (ROOT / f"waterfall-{width}-{level}.tyd").read_text()
        assert field(spec, "WallWidth") == str(width)
        assert field(spec, "AtriumValid") == field(spec, "WallFurn") == "True"
        basin = level in ("base", "single")
        assert field(spec, "BlocksFloor") == str(basin)
        assert ("        Water " in spec) == ("        Wattage " in spec) == basin
        assert 'ComponentName "AulaWaterSheet"' in spec and f'File "{face}.obj"' in spec
        assert "Position [ 0.0000; 1.0000; 0.2630 ]" in spec
        assert field(spec, "YOffset") == "1.0000"
    # Niche furniture reserves half the game's 0.20 m wall offset at both ends.
    clear = width - 0.2
    for level in ("single", "base", "middle", "top"):
        slug = f"waterfall-niche-{width}-{level}"
        spec = (ROOT / f"{slug}.tyd").read_text()
        assert field(spec, "OnXEdge") == field(spec, "WallFurn") == field(spec, "AtriumValid") == "True"
        assert math.isclose(float(field(spec, "WallWidth")), clear)
        assert bounds(points(slug + ".obj"), 0) == (-clear / 2, clear / 2)
        assert bounds(points(slug + ".obj"), 1) == (0, 2)
        assert field(spec, "BlocksFloor") == str(level in ("single", "base"))
        assert f'File "cascade-niche-{width}.obj"' in spec
        assert bounds(points(f"cascade-niche-{width}.obj"), 0) == (-(clear-0.126)/2, (clear-0.126)/2)
        assert "Position [ 0.0000; 1.0000; 0.2630 ]" in spec
print("Beide Wasserwandbreiten, Geschosshöhen, Anschlüsse und wiederholbare Fließtexturen geprüft.")

# The L has two skins. Both share the mitred edge and meet straight sections.
joint = points("atrium-partition-corner-glass.obj")
assert len(joint) == 16
for start in (0, 8):
    common = set(joint[start:start+4]) & set(joint[start+4:start+8])
    assert len(common) == 2 and all(x == -z and abs(z) == 0.009 for x, y, z in common)
    assert {y for x, y, z in common} == {0, 2}
for width in (1, 2):
    run = points(f"atrium-partition-{width}-glass.obj")
    assert len(run) == 8 and bounds(run, 0) == (-width/2, width/2)
    assert {(y, z) for x, y, z in run if x == -width/2} == {(y,z) for x,y,z in joint if x == 0.5}
    assert {(y, z) for x, y, z in run if x == width/2} == {(y,x) for x,y,z in joint if z == -0.5}
corner = (ROOT / "window-corner.tyd").read_text()
assert all(field(corner, key) == "True" for key in ("MergeNeighbors", "DynamicWidth", "IsTransparent"))
assert field(corner, "ScalableObjectsEdgeToEdge") == '[ "Body"; "Glazing" ]'
assert bounds(points("window-corner-glass.obj"), 0) == (-0.5, 0.5)
rails = points("window-corner.obj")
assert len(rails) == 32
for rail in (rails[:16], rails[16:]):
    assert bounds(rail, 1) in ((0, 0.1), (1.97, 2))
for slug, panels in (("window-slim", 1), ("window-double", 2), ("window-panoramic", 3)):
    spec = (ROOT / f"{slug}.tyd").read_text()
    assert field(spec, "Type") == '"Window"' and field(spec, "WallWidth") == str(panels)
    assert bounds(points(f"{slug}.obj"), 0) == (-panels / 2, panels / 2)
    panes = points(f"{slug}-glass.obj")
    assert len(panes) == 24 * panels and bounds(panes, 1) == (0.19, 1.973)
    assert 'Material "Glass"' in spec
# The game scales both named meshes by width. No side face should meet
# an adjacent pane, and no part of the frame may cross the viewing area.
wall = (ROOT / "full-glass-wall.tyd").read_text()
assert wall.startswith("RoomSegment") and field(wall, "Type") == '"Window"'
assert all(field(wall, name) == "True" for name in ("DynamicWidth", "MergeNeighbors", "IsTransparent"))
assert field(wall, "OnlyInterior") == field(wall, "IsConnector") == "False"
assert field(wall, "WallWidth") == "1" and float(field(wall, "MaxDynamicWidth")) == -1
assert (field(wall, "Height1"), field(wall, "Height2")) == ("0", "2")
assert re.findall(r'ComponentName "(\w+)"', wall) == ["Body", "Glazing"]
assert field(wall, "ScalableObjectsEdgeToEdge") == '[ "Body"; "Glazing" ]'
assert 'Material "Glass"' in wall and 'size [ 1.0000; 2.0000; 0.2400 ]' in wall
frame = points("full-glass-wall.obj")
glass = points("full-glass-wall-glass.obj")
assert len(frame) == 32 and len(glass) == 16
assert bounds(glass, 1) == (0.02, 1.98)
assert math.isclose(float(field(wall, "LightAddition")), (1.98 - 0.02) / 2)
for rail in (frame[:16], frame[16:]):
    assert bounds(rail, 1) in ((0, 0.02), (1.98, 2))
for mesh in (frame, glass):
    for start in range(0, len(mesh), 4):
        assert bounds(mesh[start:start + 4], 0) == (-0.5, 0.5)
print("Vollglaswand mit variabler Breite, durchgehender Scheibe und zwei Abschlussprofilen geprüft.")

atrium = (ROOT / "atrium-glass-wall.tyd").read_text()
assert atrium.startswith("RoomSegment") and field(atrium, "Type") == '"Window"'
for key in ("DynamicWidth", "MergeNeighbors", "IsTransparent", "OnlyInterior", "IsConnector",
            "WallWidth", "MaxDynamicWidth", "Height1", "Height2"):
    assert field(atrium, key) == field(wall, key), key
assert re.findall(r'ComponentName "(\w+)"', atrium) == ["Glazing"]
assert field(atrium, "ScalableObjectsEdgeToEdge") == '[ "Glazing" ]'
assert 'Material "Glass"' in atrium and 'size [ 1.0000; 2.0000; 0.2400 ]' in atrium
assert float(field(atrium, "LightAddition")) == 1
pane = points("atrium-glass-wall-glass.obj")
assert len(pane) == 8 and {z for x, y, z in pane} == {-0.009, 0.009}
for face in (pane[:4], pane[4:]):
    assert {(x, y) for x, y, z in face} == {(-0.5, 0), (0.5, 0), (0.5, 2), (-0.5, 2)}
    assert len({z for x, y, z in face}) == 1

# Test both surfaces with different horizontal joins on successive storeys.
layouts = ((12,), (3, 4, 5), (1, 2, 2, 1, 6))
previous_top = 0
for floor in range(10):
    left = -6
    for width in layouts[floor % len(layouts)]:
        placed = [(left + (x + 0.5) * width, y + 2 * floor, z) for x, y, z in pane]
        start, end = bounds(placed, 0)
        bottom, top = bounds(placed, 1)
        assert start == left and bottom == previous_top
        left = end
    assert left == 6
    previous_top = top
assert previous_top == 20
print("Atriumglas ohne Abschlussflächen über 10 Geschosse mit wechselnder Feldbreite geprüft.")

materials = (ROOT.parents[1] / "Materials" / "realrack-aula" / "materials.tyd").read_text()
floor = re.search(r"^RealRackAulaGlasboden\s*\{([^}]+)\}", materials, re.M)[1]
assert "Category Floor" in floor and 'Base "aula-glass-base.png"' in floor
print("Panoramafenster, Bodenmaterial geprüft.")
