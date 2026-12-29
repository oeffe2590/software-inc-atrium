#!/usr/bin/env python3
"""Build original modular lobby assets for Software Inc. Beta 2."""

import argparse
from dataclasses import dataclass
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw


import finishes
import fittings
import geometry as mesh
import surfaces
from catalog import function_group
from geometry import render


ROOT = Path(__file__).resolve().parent
Part = mesh.Part
RoundedMesh = fittings.RoundedMesh
rectangle = fittings.rectangle
grid_fields = mesh.floor_grid_fields
grid_boundary = mesh.floor_grid_boundary
quote = mesh.spec_string
# Keep legacy asset IDs stable for existing saves. Only the catalog uses the new name.
BRAND = "Atrium"
FINISH = "RealRackAulaFinish"
PALETTE = {
    "black": (25, 30, 34), "graphite": (59, 67, 70), "steel": (110, 121, 124),
    "silver": (158, 163, 159), "ivory": (226, 218, 198), "light": (253, 240, 197),
    "oak": (177, 129, 83), "oak-dark": (128, 88, 59), "teal": (39, 101, 103),
    "blue": (82, 176, 185), "screen": (37, 83, 102), "leaf": (56, 103, 63),
    "fern": (114, 139, 76), "coral": (215, 120, 74), "mint": (133, 216, 159),
    "shadow": (38, 42, 44),
}


@dataclass(frozen=True)
class Item:
    slug: str
    label: str
    description: str
    width: int
    depth: int
    height: float
    cost: int
    base: str = ""

    @property
    def name(self):
        return "RealRackAula" + "".join(word.title() for word in self.slug.split("-"))


@dataclass(frozen=True)
class GameObjPart:
    part: object

    @property
    def color(self):
        return self.part.color

    def faces(self):
        # The game's OBJ importer reflects X and reverses the winding.
        for points, (nx, ny, nz) in self.part.faces():
            yield tuple((-x, y, z) for x, y, z in reversed(points)), (-nx, ny, nz)


def save_game_obj(path, parts, *, index_positions=False):
    mesh.save_obj(path, [GameObjPart(part) for part in parts], PALETTE,
                       index_positions=index_positions)


@dataclass(frozen=True)
class EasedEdges:
    part: Part

    @property
    def color(self):
        return self.part.color

    def faces(self):
        p = self.part
        low_y, high_y = p.y - p.height / 2, p.y + p.height / 2
        low_z, high_z = p.z - p.depth / 2, p.z + p.depth / 2
        edge = min(0.012, p.height * 0.11, p.depth * 0.11)
        yz = ((low_y + edge, low_z), (high_y - edge, low_z), (high_y, low_z + edge),
              (high_y, high_z - edge), (high_y - edge, high_z), (low_y + edge, high_z),
              (low_y, high_z - edge), (low_y, low_z + edge))
        left = tuple((p.x - p.width / 2, y, z) for y, z in yz)
        right = tuple((p.x + p.width / 2, y, z) for y, z in yz)
        yield tuple(reversed(left)), (-1, 0, 0)
        yield right, (1, 0, 0)
        for index in range(len(yz)):
            next_index = (index + 1) % len(yz)
            y0, z0 = yz[index]
            y1, z1 = yz[next_index]
            normal = mesh.unit((0, z1 - z0, y0 - y1))
            yield (left[index], left[next_index], right[next_index], right[index]), normal


def ease_casework(parts):
    # Easing the cross-section preserves the full width of every row module.
    return [EasedEdges(part) if isinstance(part, Part)
            and part.color in ("graphite", "steel", "silver", "ivory", "oak", "teal")
            and part.width >= 0.115 and part.height >= 0.060 and part.depth >= 0.060 else part
            for part in parts]


def outline(x_min, x_max, z_min, z_max):
    return " ".join(f"[ {x:.4f}; {z:.4f} ]"
                    for x, z in ((x_min, z_min), (x_max, z_min), (x_max, z_max), (x_min, z_max)))


def finish_channels(slug, parts):
    colors = {part.color for part in parts}
    order = ("graphite", "oak", "ivory", "steel", "teal", "silver", "light", "coral", "black")
    if slug.startswith(("elevator-", "waterfall-")):
        order = ("graphite", "steel", "silver")
    elif slug.startswith(("security-guide", "railing-")):
        order = ("graphite", "steel")
    elif slug in ("security-gate", "security-speed-gate", "stairwell-door"):
        # The door leaves use the same material as the stationary frame.
        colors.update(("graphite", "steel", "silver"))
        order = ("graphite", "steel", "silver")
    elif slug.startswith(("plant-", "planter-", "indoor-tree", "tall-plant")):
        order = ("graphite", "ivory", "coral", "steel", "oak")
    channels = tuple(color for color in order if color in colors)[:3]
    if len(channels) < 2:
        raise ValueError(f"No editable finish for {slug}")
    return channels


class Pack:
    def __init__(self, path):
        self.path = path
        self.material_prefix = "RealRackAula"
        self.texture_materials = []
        self.finish_materials = {}
        path.mkdir(parents=True, exist_ok=True)

    def mesh(self, stem, parts, name="Body", parent="", material=FINISH):
        save_game_obj(self.path / f"{stem}.obj", parts)
        return fittings.model_record(stem, name, parent=parent, material=material)

    def image_panel(self, stem, name, size, position, *, image=None):
        width, height = (axis / 2 for axis in size)
        # Full UVs are also needed for the live render textures on security monitors.
        (self.path / f"{stem}.obj").write_text(
            f"v {width} {-height} 0\nv {-width} {-height} 0\n"
            f"v {-width} {height} 0\nv {width} {height} 0\n"
            "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\n"
            "f 3/3/1 2/2/1 1/1/1\nf 4/4/1 3/3/1 1/1/1\n", encoding="ascii",
        )
        material = FINISH
        if image is not None:
            filename = f"{stem}.png"
            image.save(self.path / filename)
            material = "RealRackAula" + "".join(word.title() for word in stem.split("-"))
            self.texture_materials.append(
                f'    {material} {{\n        Type Unity\n        Textures {{ _MainTex "{filename}" }}\n'
                '        Colors { _Color FFFFFFFF }\n        Floats { _Glossiness 0.10; _Metallic 0 }\n    }\n'
            )
        return fittings.model_record(stem, name, position, material=material)

    def write(self, item, parts, *, mounting="floor",
              fields="", records="", children="", glass=(), collider=True, preserve=False,
              segment="", preview=None, construction=False, wall_end=None, anchors="", early_records="", nav=None,
              collision_parts=None, wall_width=None):
        if item.slug != "security-desk" and not item.slug.startswith(
            ("window-corner", "waterfall-", "landing-", "railing-", "elevator-", "stair-")
        ):
            parts = ease_casework(parts)
        shape = parts + list(glass)
        center, size = fittings.fixture_bounds(shape)
        x, y, z = center
        sx, sy, sz = size
        glass_only = not parts and bool(glass) and (segment == "Window" or item.slug.startswith("atrium-partition-"))
        if glass_only:
            channels = ()
            material = "Glass"
        else:
            channels = finish_channels(item.slug, parts)
            if channels not in self.finish_materials:
                material, record = finishes.save_finish(self.path, channels, PALETTE, mesh.save_texture, self.material_prefix)
                self.finish_materials[channels] = material
                self.texture_materials.append(record)
            material = self.finish_materials[channels]
        if segment == "Door" or item.slug.startswith("elevator-"):
            children = children.replace(f'Material "{FINISH}"', f'Material "{material}"')
        geometry = "" if glass_only else self.mesh(item.slug, parts, material=material)
        geometry += children
        if glass:
            glazing = self.mesh(item.slug + "-glass", glass, "Glazing", material="Glass")
            geometry += glazing
        name = "RoomSegment" if segment else "Furniture"
        base = f'    Base {quote(item.base)}\n' if item.base else ""
        height = item.height
        if segment:
            placement = f'        Type "{segment}"\n        WallWidth {item.width}\n        Height1 0\n        Height2 {height}\n'
        elif preserve:
            placement = ""
        elif mounting == "table":
            footprint = outline(x - sx / 2, x + sx / 2, z - sz / 2, z + sz / 2)
            placement = (
                '        IsSnapping True\n        SnapsTo [ "OnTable" ]\n'
                f"        SurfaceSnapRadius {max(sx, sz) / 2:.4f}\n"
                f"        ValidOutdoors False\n        BlocksFloor False\n        Height1 0\n        Height2 {height}\n"
                f"        BuildBoundary [ {footprint} ]\n        NavBoundary [ ]\n        MeshBoundary [ ]\n"
            )
        elif mounting == "wall":
            limits = (z - sz / 2, z + sz / 2)
            if wall_end is not None:
                limits = (0.127, wall_end - 0.002)
            wall_width = item.width if wall_width is None else wall_width
            wall_boundary = rectangle(wall_width - 0.004, *limits)
            navigation = wall_boundary if wall_end is not None else ""
            placement = (
                "        WallFurn True\n        WallFurnHide False\n        ValidOutdoors False\n"
                f"        BlocksFloor {wall_end is not None}\n        CustomHeight False\n        WallWidth {wall_width}\n"
                f"        OnXEdge {item.width % 2 == 0}\n        YOffset {y:.4f}\n"
                f"        Height1 {max(0, y - sy / 2):.4f}\n        Height2 {height}\n"
                f"        BuildBoundary [ {wall_boundary} ]\n"
                f"        NavBoundary [ {navigation} ]\n        MeshBoundary [ ]\n"
            )
        elif mounting == "ceiling":
            placement = (
                "        WallFurn False\n        CeilingFixture True\n        AtriumFixture True\n"
                f"        BlocksFloor False\n        ValidOutdoors False\n{grid_fields(item.width, item.depth)}"
                f"        Height1 {y - sy / 2:.4f}\n        Height2 2\n"
                f"        BuildBoundary [ {rectangle(item.width - 0.004, z - sz / 2, z + sz / 2)} ]\n"
                "        NavBoundary [ ]\n        MeshBoundary [ ]\n"
            )
        else:
            boundary = grid_boundary(item.width, item.depth)
            floor = "        BlocksFloor False\n" if mounting == "floor-overlay" else ""
            if nav is None:
                nav = ""
                if mounting != "floor-overlay":
                    # Preserve the raster for placement, but block only the physical furniture in pathfinding.
                    half_width = item.width / 2 - 0.002
                    half_depth = item.depth / 2 - 0.002
                    nav = outline(max(-half_width, x - sx / 2), min(half_width, x + sx / 2),
                                  max(-half_depth, z - sz / 2), min(half_depth, z + sz / 2))
            placement = (
                f"        ValidOutdoors False\n{grid_fields(item.width, item.depth)}"
                f"        Height1 0\n        Height2 {height}\n{floor}"
                f"        BuildBoundary [ {boundary} ]\n        NavBoundary [ {nav} ]\n        MeshBoundary [ ]\n"
            )
        settings = f'        Cost {item.cost}\n'
        if not segment:
            catalog = f'"Construction"; "{BRAND}"' if construction else f'"{BRAND}"'
            category = function_group(item.slug, BRAND)
            settings += f'        Category [ {catalog} ]\n        FunctionCategory "{category}"\n'
        settings += finishes.finish_fields(item.slug, channels, PALETTE)
        if not segment and item.slug.startswith(("planter-", "plant-", "indoor-tree", "tall-plant",
                                                 "wall-art-", "painting-", "sculpture-", "atrium-sculpture")):
            settings += "        Environment 1.025\n"
        box = ""
        if collider:
            if collision_parts is not None:
                center, size = fittings.fixture_bounds(collision_parts)
                size = tuple(dimension - 0.030 for dimension in size)
            if mounting == "floor" and not segment:
                size = (min(size[0], item.width - 0.004), size[1], min(size[2], item.depth - 0.004))
            if segment:
                center, size = (0, height / 2, z), (item.width, height, max(0.24, sz))
            box = (
                "    BoxCollider {\n"
                f"        center [ {'; '.join(f'{v:.4f}' for v in center)} ]\n"
                f"        size [ {'; '.join(f'{v:.4f}' for v in size)} ]\n"
                "    }\n"
            )
        definition = (
            f'{name}\n{{\n    Name "{item.name}"\n{base}    Thumbnail "{item.slug}.png"\n'
            f'{anchors}    Models [\n{geometry}    ]\n{early_records}    {name} {{\n'
            f'        LocalizedName {quote(BRAND + " - " + item.label)}\n'
            f'        ButtonDescription {quote(item.description)}\n'
            f"{settings}{placement}{fields}    }}\n{box}{records}}}\n"
        )
        (self.path / f"{item.slug}.tyd").write_text(definition, encoding="utf-8")
        icon = render(
            preview if preview is not None else parts + list(glass), 256, palette=PALETTE)
        icon.save(self.path / f"{item.slug}.png")


@dataclass(frozen=True)
class PlacedMesh:
    part: object
    angle: float = 0
    x: float = 0
    z: float = 0

    @property
    def color(self):
        return self.part.color

    def faces(self):
        rotated = fittings.RotatedPart(self.part, self.angle, self.z)
        for points, normal in rotated.faces():
            yield tuple((x + self.x, y, z) for x, y, z in points), normal


WORKTOP = 0.98
LEDGE = 1.14


def table_surfaces(*areas):
    # The loader expects the polygon in snap-local X/Z coordinates.
    records = []
    for index, (left, right, back, front, y) in enumerate(areas):
        x, z = (left + right) / 2, (back + front) / 2
        surface = outline(left - x, right - x, back - z, front - z)
        records.append(
            f'        {{ ComponentName "AulaSurface{index}"; Name "OnTable"; '
            f'Position [ {x:.4f}; {y:.4f}; {z:.4f} ]; Rotation [ 0; 0; 0 ]; '
            f'CheckValid False; Surface [ {surface} ] }}\n'
        )
    return "    SnapPoints [\n" + "".join(records) + "    ]\n"


def work_area(x, width):
    return x - width / 2 + 0.02, x + width / 2 - 0.02, -0.25, 0.24, WORKTOP


def counter_surfaces(width):
    return table_surfaces(*(work_area(i - (width - 1) / 2, 1) for i in range(width)))


@dataclass(frozen=True)
class Miter:
    part: object
    side: int

    @property
    def color(self):
        return self.part.color

    def faces(self):
        # Cut every continuous layer on the same diagonal. Skip the internal end cap.
        for points, normal in self.part.faces():
            if normal[0] == self.side:
                continue
            cut = [(self.side * z if x * self.side > 0 else x, y, z) for x, y, z in points]
            for i in range(1, len(cut) - 1):
                yield (cut[0], cut[i], cut[i + 1]), normal


def counter_corner(side):
    result = []
    for part in reception_counter(1):
        # Joint lines stop short of the mitre, retaining the exact 12 per metre pitch.
        if part.width < 1:
            result.extend((part, PlacedMesh(part, side * tau / 4)))
        else:
            layer = ease_casework([part])[0]
            result.extend((Miter(layer, side), PlacedMesh(Miter(layer, -side), side * tau / 4)))
    return result


def reception_counter(width, height=WORKTOP, *, open_access=False):
    z_min, z_max = -0.28, 0.5
    depth = z_max - z_min
    center_z = (z_min + z_max) / 2
    pieces = [
        Part(0, height - 0.047, center_z, width, 0.067, depth, "ivory"),
        Part(0, height - 0.008, center_z, width, 0.016, depth - 0.016, "ivory"),
        Part(0, height - 0.103, z_max - 0.065, width, 0.044, 0.093, "oak-dark"),
        Part(0, height - 0.114, z_max - 0.024, width, 0.011, 0.012, "light"),
    ]
    if open_access:
        for side in (-1, 1):
            pieces.append(Part(side * (width / 2 - 0.039), (height - 0.068) / 2,
                               center_z, 0.078, height - 0.068, depth - 0.046, "oak"))
        return pieces

    pieces.extend([
        Part(0, 1.040, 0.421, width, 0.120, 0.095, "oak"),
        Part(0, 1.094, 0.382, width, 0.012, 0.208, "graphite"),
        Part(0, 1.120, 0.380, width, 0.040, 0.240, "ivory"),
        Part(0, 1.080, 0.471, width, 0.009, 0.008, "light"),
        Part(0, (height - 0.168) / 2 + 0.07, z_max - 0.099, width, height - 0.168, 0.137, "oak"),
        Part(0, 0.035, z_max - 0.103, width, 0.07, 0.144, "graphite"),
    ])
    count = round(width / 0.083)
    for index in range(count):
        x = ((index + 0.5) / count - 0.5) * width
        pieces.append(Part(x, (height - 0.204) / 2 + 0.072, z_max - 0.027, 0.011, height - 0.204,
                           0.008, "oak-dark"))
    return pieces


def counter_passages(pack):
    for open_side, title in ((-1, "links"), (1, "rechts")):
        solid_x = -open_side * 0.50
        opening_x = open_side * 0.50
        solid = [PlacedMesh(part, x=solid_x) for part in ease_casework(reception_counter(1))]
        # The doorway-side cheek hides the end of the slats and supports the stone top.
        solid += [Part(-open_side * 0.021, 0.453, 0.105, 0.042, 0.906, 0.748, "oak"),
                  Part(-open_side * 0.021, 0.033, 0.101, 0.042, 0.066, 0.741, "graphite")]
        threshold = [
            Part(opening_x, 0.004, 0.376, 1, 0.008, 0.152, "steel"),
            Part(opening_x, 0.009, 0.376, 0.945, 0.002, 0.089, "graphite"),
            Part(opening_x, 0.011, 0.376, 0.92, 0.002, 0.061, "oak-dark"),
        ]
        x_min, x_max = (0.002, 0.998) if solid_x > 0 else (-0.998, -0.002)
        item = Item(f"counter-passage-{title}", f"Thekendurchgang {title}",
                    "Thekenabschluss mit einem Meter freiem Personaldurchgang. Die Öffnung führt durch die Thekenreihe.",
                    2, 1, LEDGE, 285)
        pack.write(item, solid + threshold, collision_parts=solid, records=table_surfaces(work_area(solid_x, 1)),
                   nav=outline(x_min, x_max, -0.278, 0.498))


def interaction_records(*points):
    entries = []
    for action, animation, x, z, turn in points:
        primary = action in ("Use", "Visit")
        entries.append(f'        {{ Name "{action}"; Position [ {x:g}; 0; {z:g} ]; Rotation [ 0; {turn}; 0 ]; '
                       f'Animation "{animation}"; MainAction {primary}; MinimumNeeded 1 }}\n')
    return "    InteractionPoints [\n" + "".join(entries) + "    ]\n"


def reception_points():
    return interaction_records(("Use", "Idle", 0, -0.63, 0), ("Visit", "Idle", 0, 0.76, 180))


def surveillance_points():
    return interaction_records(("Use", "SitStill", 0, 0.64, 180), ("Repair", "Repair", 0, 0.67, 180))


def lounge_points(*positions):
    return interaction_records(*(("Use", "SitStill", x, z, 0) for x, z in positions))


def reception(pack):
    for slug, width in (("counter-single", 1), ("counter-straight", 2), ("counter-straight-xl", 3)):
        pack.write(Item(slug, f"Empfangstheke gerade {width} m",
                        "Eiche mit erhöhter Kundenkante und Ablagefläche für Tischobjekte auf der Arbeitsseite.",
                        width, 1, LEDGE, width * 180), reception_counter(width),
                   records=counter_surfaces(width))
    for direction, slug, label in ((1, "counter-corner", "rechts"), (-1, "counter-corner-mirrored", "links")):
        area = (-0.25, 0.24) if direction > 0 else (-0.24, 0.25)
        pack.write(Item(slug, f"Empfangstheke Ecke {label}", "Gehrung mit umlaufender Kundenkante und Ablage.",
                        1, 1, LEDGE, 260), counter_corner(direction),
                   records=table_surfaces((*area, -0.25, 0.24, WORKTOP)))
    end = reception_counter(1)
    for side in (-1, 1):
        end.extend([Part(side * 0.48, 0.487, 0.10, 0.04, 0.838, 0.73, "oak"),
                    Part(side * 0.48, 0.035, 0.10, 0.04, 0.07, 0.73, "graphite")])
    pack.write(Item("counter-end", "Empfangstheke Abschluss", "Seitlich geschlossener Abschluss mit offener Bedienseite.",
                    1, 1, LEDGE, 245), end, records=counter_surfaces(1))
    low = reception_counter(1, 0.76, open_access=True)
    pack.write(Item("counter-low", "Empfangstheke unterfahrbar", "Niedrige Platte mit freiem Knieraum.",
                    1, 1, 0.76, 230), low, records=table_surfaces((-0.46, 0.46, -0.25, 0.47, 0.76)))
    counter_passages(pack)
    for slug, width in (("reception-desk", 2), ("reception-desk-xl", 3)):
        desk = reception_counter(width)
        desk += [Part(-0.49, 1.135, 0.066, 0.40, 0.233, 0.031, "graphite"),
                 Part(-0.49, 1.135, 0.048, 0.366, 0.204, 0.005, "screen"),
                 Part(-0.49, 1.004, 0.059, 0.106, 0.062, 0.109, "graphite"),
                 Part(-0.46, 0.987, -0.116, 0.282, 0.014, 0.104, "black")]
        item = Item(slug, f"Empfang Arbeitsplatz {width} m",
                    "Aktiver Empfang. Hinter der Theke zwei Rasterreihen für Bedienpunkt und Durchgang freilassen.",
                    width, 1, 1.27, 820 + width * 175, "Reception desk")
        areas = [(0.16, width / 2 - 0.03, -0.25, 0.24, WORKTOP)]
        if width == 3:
            areas.append((-1.47, -0.80, -0.25, 0.24, WORKTOP))
        pack.write(item, desk, early_records=table_surfaces(*areas), nav=rectangle(width - 0.004, -0.25, 0.498),
                   records=reception_points() + "    ReceptionDesk {\n        Furn self\n    }\n")
    chair = fittings.chair_model()
    pack.write(Item("reception-chair", "Empfangsstuhl", "Kompakter drehbarer Stuhl für die Leitstelle und Schreibtische.",
                    1, 1, 0.99, 335, "Office Chair"), chair, preserve=True, collider=False)
    console = fittings.SURVEILLANCE
    desk, screens = fittings.surveillance_model()
    pack.image_panel("monitor-display", "AulaMonitorTemplate", (0.596, 0.257), (0, 0, 0))
    parameters = [(f"AulaMonitor{index}", x, y, z) for index, (x, y, z) in enumerate(screens, 1)]
    children = "".join(fittings.model_record("monitor-display", name, (x, y, z), material=FINISH)
                       for name, x, y, z in parameters)
    names = "; ".join(quote(name) for name, *_ in parameters)
    records = surveillance_points() + f'    SurveillanceDesk {{\n        Furn self\n        Monitors [ {names} ]\n    }}\n'
    pack.write(Item("security-desk", "Sicherheitsleitstand", "Arbeitsplatz für einen Wachmitarbeiter und bis zu vier Kameras.",
                    2, 2, 1.49, 4900, console.base), desk, records=records,
               fields='        Type "SurveillanceDesk"\n', children=children, nav=rectangle(1.996, -0.52, 0.32),
               preview=desk + [Part(x, y, z, 0.596, 0.257, 0.004, "screen") for x, y, z in screens])
    access_readers(pack)
    security_modules(pack, console.base)
    camera = fittings.camera_model(fittings.CEILING_CAMERA)
    camera_records = '''    InteractionPoints [
        { Name "Repair"; Position [ 0; 0; 0.35 ]; Rotation [ 0; 180; 0 ];
          Animation "Repair"; SubAnimation 2; MinimumNeeded 1 }
    ]
'''
    pack.write(Item("ceiling-camera", "Dome-Deckenkamera", "Kamera für die echte Gebäudeüberwachung.",
                    1, 1, 2, 650, "Security camera"), camera, mounting="ceiling",
               records=camera_records, fields='        Type "CCTV"\n')


def access_readers(pack):
    for wall in (False, True):
        z = 0.152 if wall else 0
        y = 1.16
        reader = [
            Part(0, y, z + 0.009, 0.276, 0.346, 0.167, "graphite"),
            Part(0, y, z + 0.089, 0.244, 0.302, 0.018, "silver"),
            Part(0, y + 0.040, z + 0.104, 0.183, 0.144, 0.014, "screen"),
            Part(0, y - 0.088, z + 0.105, 0.107, 0.048, 0.018, "graphite"),
            Part(-0.051, y + 0.040, z + 0.114, 0.025, 0.042, 0.008, "blue"),
            Part(0.033, y + 0.045, z + 0.114, 0.060, 0.011, 0.007, "light"),
            Part(0.016, y + 0.023, z + 0.114, 0.042, 0.006, 0.007, "blue"),
            Part(0.072, y + 0.130, z + 0.105, 0.015, 0.015, 0.009, "black"),
            Part(0, y - 0.143, z + 0.105, 0.165, 0.010, 0.010, "mint"),
        ]
        if not wall:
            reader += [
                Part(0, 0.021, 0, 0.345, 0.041, 0.305, "graphite"),
                Part(0, 0.518, 0, 0.139, 0.999, 0.123, "steel"),
                Part(0, 0.131, 0.063, 0.088, 0.143, 0.009, "graphite"),
            ]
        family = "Zutrittsleser Wand" if wall else "Zutrittssäule Karte und NFC"
        desc = "Leser für Karte, Smartphone und Fingerabdruck. Ergänzt die Schleusentüren optisch."
        pack.write(Item("access-reader-wall" if wall else "access-reader", family, desc,
                        1, 1, 1.35, 285 if wall else 380),
                   reader, mounting="wall" if wall else "floor")

    for slug, title in (("security-guide", "Schleusenführung"), ("security-guide-long", "Schleusenführung 2 m")):
        length = 2 if slug.endswith("long") else 1
        rail = [Part(0, 0.047, 0, length, 0.094, 0.205, "graphite"),
                Part(0, 0.925, 0, length, 0.064, 0.135, "steel"),
                Part(0, 0.90, 0.074, length, 0.009, 0.011, "mint")]
        rail.extend(Part(side * (length / 2 - 0.027), 0.47, 0, 0.054, 0.83, 0.154, "steel")
                    for side in (-1, 1))
        pane = [Part(0, 0.48, 0, length - 0.052, 0.77, 0.021, "blue")]
        pack.write(Item(slug, title, "Glastrennelement für die seitliche Führung zur Zugangsschleuse.",
                        length, 1, 0.97, 275 * length), rail, glass=pane,
                   nav=rectangle(length - 0.004, -0.101, 0.101))


def security_modules(pack, console_base):
    # Preserve the existing front-facing side and put it on the same row plane as the reception.
    desk = [PlacedMesh(part, tau / 2, z=-0.5) for part in ease_casework(reception_counter(2))]
    desk += [Part(0, 0.987, -0.385, 0.40, 0.014, 0.14, "black"),
             Part(0, 0.990, -0.632, 0.33, 0.020, 0.17, "steel"),
             Part(0, 1.236, -0.662, 0.066, 0.482, 0.043, "graphite")]
    desk += [PlacedMesh(part, tau / 2, z=0.56) for part in fittings.chair_model()]
    children = ""
    for index, (x, y) in enumerate(((-0.31, 1.20), (0.31, 1.20), (-0.31, 1.49), (0.31, 1.49)), 1):
        desk.append(Part(x, y, -0.61, 0.62, 0.28, 0.046, "graphite"))
        desk.append(Part(x, y - 0.134, -0.583, 0.020, 0.008, 0.009, "mint"))
        children += fittings.model_record("monitor-display", f"AulaMonitor{index}", (x, y, -0.584), material=FINISH)
    monitor_surfaces = table_surfaces((-0.97, -0.66, -0.736, -0.25, WORKTOP), (0.66, 0.97, -0.736, -0.25, WORKTOP))
    records = surveillance_points() + (
        "    SurveillanceDesk {\n        Furn self\n"
        "        Monitors [ AulaMonitor1; AulaMonitor2; AulaMonitor3; AulaMonitor4 ]\n    }\n"
    )
    pack.write(Item("reception-security", "Empfang Sicherheitsplatz",
                    "Passender Thekenplatz für den Wachdienst. Überwacht bis zu vier Kameras.",
                    2, 2, 1.64, 4820, console_base), desk,
               fields='        Type "SurveillanceDesk"\n', nav=rectangle(1.996, -1.0, -0.205),
               early_records=monitor_surfaces, records=records, children=children)
    for width in (1, 2):
        height = 1.80
        parts = [Part(0, 0.05, 0, width, 0.10, 0.81, "graphite"),
                 Part(0, 0.938, 0, width, 1.676, 0.82, "graphite"),
                 Part(0, height - 0.021, 0, width, 0.041, 0.83, "steel")]
        for bay in range(width):
            x = bay - (width - 1) / 2
            for offset, y, h in ((-0.207, 0.919, 1.51), (0.207, 1.207, 0.92), (0.207, 0.443, 0.52)):
                parts += [Part(x + offset, y, 0.423, 0.391, h, 0.036, "oak" if offset < 0 else "graphite"),
                          Part(x + offset + 0.135, y, 0.452, 0.034, 0.172, 0.044, "silver")]
            parts.extend(PlacedMesh(part, x=x + 0.207) for part in grille(0.31, 0.10, 0.215, 0.448))
            if bay == 0:
                parts += [Part(-0.28, 1.41, 0.447, 0.095, 0.055, 0.024, "screen"),
                          Part(-0.28, 1.414, 0.465, 0.018, 0.012, 0.009, "mint")]
        pack.write(Item(f"security-cabinet-{width}", f"Sicherheitsschrank {width} × 1 m",
                        "Bündiges Schrankmodul für Ausweise, Schlüssel und Ausrüstung des Wachdiensts.",
                        width, 1, height, 540 * width), parts)


def upholstery(width, depth=1, corner=False, armchair=False):
    depth_edge = depth / 2
    parts = [Part(0, 0.08, 0, width - 0.10, 0.16, depth - 0.10, "graphite"),
             Part(0, 0.27, 0, width, 0.20, depth, "teal"),
             Part(0, 0.602, -depth_edge + 0.08, width, 0.48, 0.16, "teal")]
    if corner or armchair:
        sides = (-1, 1) if armchair else (-1,)
        for side in sides:
            parts.append(Part(side * (width / 2 - 0.08), 0.51, 0.045, 0.16, 0.35, depth - 0.14, "teal"))
    count = width
    for index in range(count):
        x = index - (count - 1) / 2
        parts += [Part(x, 0.408, 0.05, 0.978 if width > 1 else 0.78, 0.073,
                       depth - 0.26, "teal"),
                  Part(x, 0.585, -depth_edge + 0.165, 0.92 if width > 1 else 0.66,
                       0.339, 0.039, "teal")]
    return parts


@dataclass(frozen=True)
class Leaf:
    origin: tuple
    azimuth: float
    length: float
    width: float
    rise: float
    color: str

    def faces(self):
        x, y, z = self.origin
        ax, az = cos(self.azimuth), sin(self.azimuth)

        def vertex(t, side):
            reach = self.length * t
            span = side * self.width * sin(pi * t) * (1.14 - 0.48 * t)
            arch = self.rise * t + self.length * 0.27 * sin(pi * t)
            return x + ax * reach - az * span, y + arch - abs(span) * 0.28, z + az * reach + ax * span

        for step in range(5):
            u, v = step / 5, (step + 1) / 5
            for sign in (-1, 1):
                a, b, c, d = vertex(u, 0), vertex(v, 0), vertex(v, sign), vertex(u, sign)
                for points in ((a, b, c), (a, c, d)):
                    first, second, third = points
                    e1 = tuple(j - i for i, j in zip(first, second))
                    e2 = tuple(j - i for i, j in zip(first, third))
                    normal = mesh.cross(e1, e2)
                    if sum(value * value for value in normal) < 1e-14:
                        continue
                    normal = mesh.unit(normal)
                    yield points, normal
                    yield tuple(reversed(points)), tuple(-value for value in normal)


def greenery(x, y, z, radius, height, seed, *, aquatic=False, canopy=False):
    rng = Random(seed)
    parts = []
    count = 12 if aquatic else 16
    for index in range(count):
        angle = index * tau / count + rng.uniform(-0.19, 0.19)
        level = index / count
        length = radius * rng.uniform(0.52, 1.05) * (1.1 - level * 0.4)
        rise = height * rng.uniform(0.25, 0.95) * (0.53 + level * 0.47)
        if canopy:
            rise *= rng.uniform(-0.36, 0.76)
        drift = radius * (0.34 if canopy else 0.11) * level
        origin = (x + cos(angle) * drift, y + height * (level * (0.65 if canopy else 0.29)),
                  z + sin(angle) * drift)
        width = length * (0.08 if aquatic else 0.20) * rng.uniform(0.62, 1.18)
        parts.append(Leaf(origin, angle, length, width, rise, "fern" if index % 4 == 0 else "leaf"))
        if aquatic and index % 3 == 0:
            secondary = (origin[0], origin[1] + height * 0.38, origin[2])
            parts.append(Leaf(secondary, angle + 0.8, length * 0.48, width * 0.75, rise * 0.57, "fern"))
    return parts


def tabletop_items(pack):
    shell = fittings.round_shell
    pot = [shell((0, 0, 0), "ivory", ((0, 0.061), (0.012, 0.064), (0.115, 0.077)), segments=24),
           shell((0, 0, 0), "oak-dark", ((0.115, 0.072), (0.119, 0.072)), segments=24)]
    pot.append(shell((0, 0, 0), "steel", ((0, 0.065), (0.014, 0.066)), segments=24))
    pot += greenery(0, 0.117, 0, 0.102, 0.130, 23)
    pack.write(Item("plant-table", "Thekenpflanze", "Kleine Pflanze für freie Tisch- und Thekenflächen.",
                    1, 1, 0.30, 55), pot, mounting="table")
    lamp = [shell((0, 0, 0), "graphite", ((0, 0.079), (0.014, 0.079), (0.021, 0.065))),
            shell((0, 0, 0), "steel", ((0.020, 0.012), (0.274, 0.012))),
            shell((0, 0, 0), "light", ((0.252, 0.098), (0.269, 0.101))),
            shell((0, 0, 0), "teal", ((0.266, 0.111), (0.287, 0.111), (0.327, 0.045), (0.329, 0.034)))]
    pack.write(Item("table-lamp", "Thekenleuchte", "Gedimmtes Licht für die Arbeitsfläche am Empfang.",
                    1, 1, 0.33, 115), lamp, mounting="table",
               fields="        Wattage 5\n        Lighting 0.12\n",
               records=lamp_records((0, 0.246, 0), 0.32, 1.65))


def lounge(pack):
    couch = "Couch"
    pack.write(Item("sofa-straight", "Loungesofa gerade", "Armloses, bündiges 2-m-Modul mit Sitzplätzen.",
                    2, 1, 0.85, 640, couch), upholstery(2),
               nav=rectangle(1.996, -0.498, 0.355), records=lounge_points((-0.41, 0.45), (0.41, 0.45)))
    pack.write(Item("sofa-corner", "Loungesofa Ecke", "Bündiges Eckmodul mit seitlicher Lehne und offenem Anschluss.",
                    1, 1, 0.85, 395, couch), upholstery(1, corner=True),
               nav=rectangle(0.996, -0.498, 0.355), records=lounge_points((0.07, 0.45)))
    pack.write(Item("lounge-chair", "Loungesessel", "Einzelsessel aus der modularen Loungereihe.",
                    1, 1, 0.85, 390, couch), upholstery(1, armchair=True),
               nav=rectangle(0.996, -0.498, 0.355), records=lounge_points((0, 0.45)))
    table = [Part(0, 0.36, 0, 2, 0.064, 0.83, "oak"),
             Part(0, 0.393, 0, 1.95, 0.011, 0.78, "oak")]
    table += [Part(s * 0.76, 0.16, 0, 0.065, 0.32, 0.68, "graphite") for s in (-1, 1)]
    pack.write(Item("lounge-table", "Loungentisch Eiche", "Niedriger Tisch mit bündigen Enden.",
                    2, 1, 0.41, 315), table,
               records=table_surfaces((-0.96, -0.01, -0.37, 0.37, 0.3985), (0.01, 0.96, -0.37, 0.37, 0.3985)))
    planter = [Part(0, 0.22, 0, 2, 0.36, 0.67, "ivory"),
               Part(0, 0.02, 0, 2, 0.04, 0.64, "steel"),
               Part(0, 0.402, 0, 1.93, 0.025, 0.59, "oak-dark")]
    for index in range(6):
        planter += greenery((index - 2.5) * 0.30, 0.41, 0, 0.245, 0.49, index)
    pack.write(Item("planter-row", "Pflanzkasten Reihe", "2-m-Pflanzkasten mit bündigen Seiten.",
                    2, 1, 0.99, 470), planter)
    for is_tree in (False, True):
        size = 0.66 if is_tree else 0.53
        parts = [fittings.round_shell((0, 0, 0), "graphite", ((0.006, size * 0.41), (0.32, size * 0.5)), segments=16),
                 fittings.round_shell((0, 0, 0), "oak-dark", ((0.319, size * 0.46), (0.326, size * 0.46)), segments=16)]
        parts.append(fittings.round_shell((0, 0, 0), "steel", ((0, size * 0.42), (0.039, size * 0.43)), segments=16))
        if is_tree:
            parts.append(fittings.round_shell((0, 0, 0), "oak", ((0.30, 0.047), (1.67, 0.023)), segments=8))
            for idx, (x, z) in enumerate(((-0.18, 0.02), (0.16, -0.08), (0.04, 0.13))):
                parts += greenery(x, 1.25 + idx * 0.10, z, 0.30, 0.34, 81 + idx, canopy=True)
        else:
            parts += greenery(0, 0.32, 0, 0.47, 1.11, 42)
        title = "Atriumbaum" if is_tree else "Hohe Bodenpflanze"
        pack.write(Item("indoor-tree" if is_tree else "tall-plant", title, title + " im runden Pflanzkübel.",
                        1, 1, 2 if is_tree else 1.49, 630 if is_tree else 245), parts)
    sculpture = [Part(0, 0.12, 0, 0.77, 0.24, 0.77, "ivory")]
    for index in range(15):
        angle = index * 0.17
        sculpture.append(PlacedMesh(Part(0, 0.275 + 0.102 * index, 0, 0.68, 0.09, 0.17, "oak"), angle))
    pack.write(Item("atrium-sculpture", "Skulptur Eichenlamellen", "Gedrehte Lamellenskulptur auf Steinsockel.",
                    1, 1, 1.76, 910), sculpture)
    pack.write(Item("visitor-sign", "Besucherwegweiser", "Freistehende Stele für das Foyer.",
                    1, 1, 1.5, 245), sign_body(0.39, 1.15, 0.91, floor=True))


def sign_body(width, height, y, *, floor=False, glyph="arrow"):
    z = 0 if floor else 0.145
    parts = [Part(0, y, z, width, height, 0.071, "graphite"),
             Part(0, y + height * 0.39, z + 0.038, width * 0.84, 0.019, 0.009, "blue")]
    if floor:
        parts.append(Part(0, (y - height / 2) / 2, 0, 0.090, y - height / 2, 0.064, "steel"))
        parts.append(Part(0, 0.021, 0, width + 0.12, 0.042, 0.39, "steel"))
    if glyph == "arrow":
        parts += [Part(0, y + 0.07, z + 0.039, 0.025, 0.17, 0.01, "ivory"),
                  Part(0, y + 0.161, z + 0.039, 0.092, 0.02, 0.01, "ivory")]
    for index in range(3):
        parts.append(Part(-0.02, y - 0.075 - index * height * 0.12, z + 0.040,
                          width * (0.64 - index * 0.11), 0.014, 0.01, "silver"))
    return parts


def sign_texture(title, rows, compact=False):
    if compact:
        image = Image.new("RGB", (512, 128), (38, 48, 52))
        draw = ImageDraw.Draw(image)
        font = mesh.font(53, True)
        if draw.textlength(title, font=font) > 468:
            raise ValueError(title)
        draw.text((256, 64), title, font=font, fill=(240, 233, 212), anchor="mm")
        return image

    image = Image.new("RGB", (512, 1024), (32, 43, 46))
    draw = ImageDraw.Draw(image)
    draw.rectangle((38, 64, 474, 75), fill=(104, 173, 165))
    draw.text((41, 123), title, font=mesh.font(55, True), fill=(249, 242, 222))
    draw.line((42, 244, 469, 244), fill=(120, 139, 135), width=3)
    for index, (number, place) in enumerate(rows):
        y = 287 + index * 149
        draw.rounded_rectangle((40, y, 126, y + 67), radius=7, fill=(68, 109, 110))
        draw.text((83, y + 33), number, font=mesh.font(36, True), fill=(249, 242, 222), anchor="mm")
        draw.text((157, y + 33), place, font=mesh.font(34), fill=(249, 242, 222), anchor="lm")
        draw.line((42, y + 105, 469, y + 105), fill=(96, 116, 113), width=2)
    return image


def directory_signs(pack):
    for slug, label, title, rows in (
        ("directory-building", "Etagenübersicht Gebäude", "Directory",
         (("↑", "Offices"), ("G", "Reception"), ("B", "Facilities"), ("P", "Parking"))),
        ("directory-lobby", "Wegweiser Aula", "Lobby",
         (("→", "Reception"), ("←", "Security"), ("↑", "Elevators"), ("↗", "Gallery"))),
        ("directory-basement", "Wegweiser Untergeschoss", "Basement",
         (("P", "Parking"), ("→", "Access gates"), ("←", "Facilities"), ("↑", "Lobby"))),
        ("directory-gallery", "Wegweiser Obergeschosse", "Gallery",
         (("↑", "Offices"), ("→", "Meeting rooms"), ("←", "Lounge"), ("↓", "Reception"))),
    ):
        panel_width, panel_height = 0.56, 1.12
        z = 0.044
        parts = [Part(0, 0.035, 0, 0.68, 0.070, 0.45, "graphite"),
                 Part(0, 0.358, 0, 0.115, 0.647, 0.093, "steel"),
                 Part(0, 0.089, 0, 0.171, 0.046, 0.143, "silver"),
                 Part(0, 1.08, 0, panel_width + 0.031, panel_height + 0.032, 0.081, "graphite")]
        image = sign_texture(title, rows)
        face = f"{slug}-face"
        children = pack.image_panel(face, "AulaSignFace", (panel_width, panel_height), (0, 1.08, z), image=image)
        back = children.replace('ComponentName "AulaSignFace"', 'ComponentName "AulaSignBack"')
        children += back.replace("0.0440 ]", "-0.0440 ]").replace("Rotation [ 0; 0; 0 ]", "Rotation [ 0; 180; 0 ]")
        pack.write(Item(slug, label, "Freistehende, lesbare Übersicht. Beim Aufstellen passend zum Laufweg ausrichten.",
                        1, 1, 1.67, 315), parts, children=children)

    for slug, title, caption in (
        ("directory-stair", "Treppenhaus", "STAIRS"), ("directory-lift", "Aufzüge", "ELEVATORS"),
        ("directory-exit", "Ausgang", "EXIT"), ("directory-security", "Sicherheit", "SECURITY"),
        ("directory-reception", "Empfang", "RECEPTION"), ("directory-staff", "Personal", "STAFF ONLY"),
        ("directory-visitors", "Besucher", "VISITORS"),
    ):
        parts = [Part(0, 1.62, 0.139, 0.99, 0.25, 0.051, "graphite"),
                 Part(-0.478, 1.62, 0.165, 0.021, 0.23, 0.006, "steel")]
        children = pack.image_panel(f"{slug}-face", "AulaSignFace", (0.93, 0.2325), (0, 1.62, 0.167),
                                   image=sign_texture(caption, (), compact=True))
        pack.write(Item(slug, f"Wandschild {title}", "Wegweiser zum Kombinieren mit den Etagenzeichen.",
                        1, 1, 1.75, 110), parts, mounting="wall", children=children)


def lamp_records(xyz, intensity, distance, color="FFF1D8FF"):
    transform = "; ".join(str(value) for value in xyz)
    return f'''    Transforms [
        {{ Name "Emitter"; Position [ {transform} ]; Rotation [ 90; 0; 0 ] }}
    ]
    PipLight {{
        TransformParent "Emitter"
        type Spot
        angle 100
        range {distance}
        intensity {intensity}
        color {color}
    }}
    LampScript {{
        Lights [ Emitter ]
        EnableShadows False
    }}
'''


def ceiling_suspension(pack, slug, mounts, anchor_height):
    # Software Inc. stretches AtriumObject from its origin to the local ceiling.
    # The body, collider, and light emitter retain their own transforms.
    cables = [fittings.round_shell((x, 0, 0), "graphite", ((0, 0.0105), (1, 0.0105)), segments=10)
              for x in mounts]
    stem = f"{slug}-suspension"
    save_game_obj(pack.path / f"{stem}.obj", cables)
    geometry = fittings.model_record(stem, "AulaCeilingSuspension", (0, anchor_height, 0),
                                       (1, 2 - anchor_height, 1), material=FINISH)
    fields = '        AtriumObject "AulaCeilingSuspension"\n        ReverseAtriumScale False\n'
    return geometry, fields


def lighting(pack):
    for slug, label, parts, position, intensity, distance, mounting in (
        ("ceiling-led", "Lineare Deckenleuchte", [
            Part(0, 1.962, 0, 2, 0.069, 0.17, "graphite"),
            Part(0, 1.928, 0, 2, 0.024, 0.104, "light")], (0, 1.905, 0), 0.78, 6.4, "ceiling"),
        ("wall-led", "Vertikale Wandleuchte", [
            Part(0, 1.23, 0.126, 0.12, 1.11, 0.076, "graphite"),
            Part(0, 1.23, 0.17, 0.034, 1.04, 0.016, "light")], (0, 1.37, 0.21), 0.48, 4, "wall"),
        ("step-led", "Treppenlicht bodennah", [
            Part(0, 0.18, 0.122, 0.26, 0.094, 0.054, "graphite"),
            Part(0, 0.162, 0.155, 0.205, 0.022, 0.017, "light")], (0, 0.19, 0.20), 0.33, 2.2, "wall"),
        ("exit-light", "Notausgangsleuchte", [
            Part(0, 1.79, 0.132, 0.48, 0.17, 0.064, "graphite"),
            Part(0, 1.79, 0.169, 0.43, 0.12, 0.014, "teal"),
            Part(-0.15, 1.79, 0.179, 0.05, 0.013, 0.009, "light"),
            Part(0.13, 1.79, 0.18, 0.068, 0.081, 0.008, "mint"),
            Part(0.13, 1.79, 0.186, 0.037, 0.055, 0.009, "teal")], (0, 1.68, 0.2), 0.29, 2.5, "wall"),
    ):
        ceiling = mounting == "ceiling"
        geometry, suspension = ("", "")
        if ceiling:
            geometry, suspension = ceiling_suspension(pack, slug, (-0.65, 0.65), 1.970)
        description = ("Deckenleuchte mit Seilabhängung bis zur Decke des Luftraums." if ceiling
                       else "Platzierbare Leuchte mit Spielbeleuchtung.")
        pack.write(Item(slug, label, description, 2 if mounting == "ceiling" else 1,
                        1, 2 if mounting == "ceiling" else max(p.y + p.height / 2 for p in parts), 225),
                   parts, mounting=mounting, children=geometry,
                   fields="        Wattage 24\n        Lighting 0.75\n" + suspension,
                   records=lamp_records(position, intensity, distance))

    for slug, label, width, mounts, anchor, parts in (
        ("ceiling-panel-round", "Runde Deckenleuchte", 1, (0,), 1.963, [
            fittings.round_shell((0, 0, 0), "graphite", ((1.914, 0.274), (1.977, 0.288)), segments=40),
            fittings.round_shell((0, 0, 0), "light", ((1.897, 0.248), (1.917, 0.271)), segments=40)]),
        ("ceiling-panel-long", "Deckenpanel 3 m", 3, (-0.98, 0.98), 1.978, [
            Part(0, 1.956, 0, 3, 0.077, 0.29, "graphite"),
            Part(0, 1.912, 0, 2.95, 0.026, 0.247, "light")]),
        ("ceiling-spot-trio", "Schiene mit drei Spots", 2, (-0.77, 0.77), 1.974, [
            Part(0, 1.962, 0, 2, 0.058, 0.09, "graphite")] + [
            fittings.round_shell((x, 0, 0), color, profile, segments=24)
            for x in (-0.62, 0, 0.62) for color, profile in (
                ("graphite", ((1.795, 0.066), (1.932, 0.075))),
                ("light", ((1.791, 0.053), (1.802, 0.059))))]),
    ):
        geometry, suspension = ceiling_suspension(pack, slug, mounts, anchor)
        item = Item(slug, label, "Deckenleuchte mit Seilabhängung bis zur Decke des Luftraums.",
                    width, 1, 2, 180 + width * 75)
        pack.write(item, parts, mounting="ceiling", children=geometry,
                   fields="        Wattage 29\n        Lighting 1.02\n" + suspension,
                   records=lamp_records((0, 1.78, 0), 0.8, 6))


def grille(width, height, y, z, *, frame=True):
    parts = [Part(0, y, z, width, height, 0.047, "graphite")] if frame else []
    count = max(3, round(height / 0.045))
    for index in range(count):
        level = y + ((index + 0.5) / count - 0.5) * height * 0.94
        parts.append(Part(0, level, z + 0.028, width * 0.931, 0.014, 0.017, "steel"))
    return parts


def climate(pack):
    cooling = [Part(0, 0.93, 0, 1, 1.86, 0.73, "ivory"),
               Part(0, 0.048, 0, 1, 0.095, 0.74, "graphite"),
               Part(0, 1.60, 0.38, 0.39, 0.112, 0.024, "screen"),
               Part(0.156, 1.60, 0.397, 0.021, 0.021, 0.012, "mint")]
    cooling += grille(0.86, 1.05, 0.70, 0.372) + grille(0.86, 0.12, 1.77, 0.372)
    heater = [Part(0, 0.305, 0.263, 2, 0.43, 0.33, "ivory")]
    heater += grille(1.91, 0.335, 0.304, 0.438)
    for slug, label, base, mode, parts, width, height, wattage, area, mounting in (
        ("cooling-cabinet", "Aula-Klimaschrank", "AC Unit", "Cooling", cooling, 1, 1.86, 1050, 140, "floor"),
        ("convector", "Unterfenster-Konvektor", "Radiator", "Heating", heater, 2, 0.53, 620, 95, "wall"),
    ):
        fields = (
            "        TemperatureController True\n        TemperatureOutput False\n"
            f'        TemperatureModifyUsage True\n        TempControlType "{mode}"\n'
            f"        HeatCoolArea {area}\n        EqualizeTemperature True\n        Wattage {wattage}\n"
            '        TempAccessPoint "AulaClimatePort"\n'
        )
        port = (0, 0.43, 0.34) if mounting == "wall" else (0, 1.65, 0.27)
        pack.write(Item(slug, label, "Regelt die Raumtemperatur über das Temperatursystem des Spiels.",
                        width, 1, height, 720 if base == "Radiator" else 1950, base),
                   parts, mounting=mounting, fields=fields,
                   anchors=transforms_record([model_transform("AulaClimatePort", port)]))
    # The game's TemperatureGroup links matching controllers and outputs in its room network.
    for slug, label, base, mode, parts, point, mounting, height, area in (
        ("wall-grille", "Lüftungsauslass Wand", "Ventilation", "Cooling",
         grille(0.92, 0.24, 1.64, 0.136), (0, 1.64, 0.17), "wall", 1.78, 105),
        ("floor-grille", "Lüftungsauslass Boden", "Ventilation", "Cooling",
         [Part(0, 0.011, 0, 1, 0.022, 0.29, "graphite")] +
         [Part((idx - 10) * 0.044, 0.023, 0, 0.018, 0.011, 0.258, "steel") for idx in range(21)],
         (0, 0.03, 0), "floor-overlay", 0.036, 65),
        ("heat-outlet", "Heizregister Wand", "Radiator", "Heating",
         grille(0.92, 0.32, 0.31, 0.141), (0, 0.35, 0.18), "wall", 0.49, 80),
    ):
        wall_flag = mounting == "wall"
        fields = (
            "        TemperatureController False\n        TemperatureOutput True\n"
            f'        TempControlType "{mode}"\n        TempAccessPoint "AulaClimatePort"\n'
            f"        HeatCoolArea {area}\n        Wattage 0\n        EqualizeTemperature False\n"
            f"        WallFurn {wall_flag}\n        PokesThroughWall False\n"
        )
        records = transforms_record([model_transform("AulaClimatePort", point)])
        pack.write(Item(slug, label, "Auslass für das Temperaturnetz des Gebäudes. Benötigt eine passende Zentrale.",
                        1, 1, height, 240, base), parts, mounting=mounting,
                   fields=fields if not wall_flag else fields.replace("        WallFurn True\n", ""),
                   anchors=records)

    for slug, label, base, mode, width, wattage in (
        ("air-handler", "Lüftungszentrale", "AC Unit", "Cooling", 2, 1850),
        ("heating-station", "Heizzentrale", "Central Heating", "Heating", 2, 1600),
    ):
        parts = [Part(0, 0.63, 0, width - 0.02, 1.14, 0.90, "ivory"),
                 Part(0, 0.064, 0, width, 0.128, 0.94, "graphite"),
                 Part(0, 1.22, 0, width, 0.12, 0.93, "steel"),
                 Part(0.70, 0.92, 0.464, 0.29, 0.27, 0.024, "graphite"),
                 Part(0.70, 0.97, 0.481, 0.21, 0.117, 0.013, "screen"),
                 Part(0.70, 0.87, 0.484, 0.077, 0.023, 0.014, "mint")]
        parts += grille(1.43, 0.60, 0.52, 0.462)
        for side in (-1, 1):
            parts.append(fittings.round_shell((side * 0.51, 1.275, -0.07), "steel",
                                                ((0, 0.17), (0.18, 0.17), (0.22, 0.195)), segments=18))
        records = transforms_record([model_transform("AulaClimatePort", (0, 1.47, 0.03))])
        fields = (
            "        TemperatureController True\n        TemperatureOutput False\n"
            f'        TempControlType "{mode}"\n        TempAccessPoint "AulaClimatePort"\n'
            f"        Wattage {wattage}\n        HeatCoolArea 270\n"
            "        TemperatureModifyUsage True\n        EqualizeTemperature False\n"
        )
        pack.write(Item(slug, label, "Versorgt die passenden Auslässe im nativen Gebäudenetz.",
                        width, 1, 1.51, 2750, base), parts, fields=fields, anchors=records)


class ContinuousPane(Part):
    """Continuous glass with no end faces between adjacent modules."""

    def faces(self):
        for vertices, normal in super().faces():
            if normal[0] == 0:
                yield vertices, normal


class HorizontalGlass(Part):
    """Two viewing faces without a dark cut edge on each adjoining bay."""

    def faces(self):
        for vertices, normal in super().faces():
            if normal[1] != 0:
                yield vertices, normal


class AtriumPane(Part):
    """Keep only the two viewing faces so adjacent panes share no end caps."""

    def faces(self):
        for vertices, normal in super().faces():
            if normal[2] != 0:
                yield vertices, normal


def glass_wall_fields(light, components):
    return (
        f"        LightAddition {light:.3f}\n"
        "        OnlyInterior False\n        IsTransparent True\n        IsConnector False\n"
        "        DynamicWidth True\n        MaxDynamicWidth -1\n        MergeNeighbors True\n"
        f"        ScalableObjectsEdgeToEdge [ {components} ]\n"
    )


@dataclass(frozen=True)
class MiteredCorner:
    color: str = "blue"

    def faces(self):
        # The two viewing surfaces meet along the same 45-degree mitre line.
        for sign in (-1, 1):
            d = sign * 0.009
            along_x = ((-d, 0, d), (0.5, 0, d), (0.5, 2, d), (-d, 2, d))
            along_z = ((-d, 0, -0.5), (-d, 0, d), (-d, 2, d), (-d, 2, -0.5))
            yield along_x if sign > 0 else along_x[::-1], (0, 0, sign)
            yield along_z if sign > 0 else along_z[::-1], (-sign, 0, 0)


def atrium_partitions(pack):
    # The wall-free option has no native wall vertex, even at a room junction.
    for key, label, width in (("corner", "90°", 1), ("1", "1 m", 1), ("2", "2 m", 2)):
        corner = key == "corner"
        if corner:
            glass = [MiteredCorner()]
            footprint = [(0.498, 0.025), (-0.025, 0.025), (-0.025, -0.498),
                         (0.025, -0.498), (0.025, -0.025), (0.498, -0.025)]
            nav = " ".join(f"[ {x}; {z} ]" for x, z in footprint)
        else:
            glass = [AtriumPane(0, 1, 0, width, 2, 0.018, "blue")]
            nav = outline(-width / 2 + 0.002, width / 2 - 0.002, -0.025, 0.025)
        pack.write(Item("atrium-partition-" + key, "Freiglas " + label,
                        "Freistehende Glaswand für innen. Mit Freiglas im Bodenraster kombinieren. Keine Raumgrenze.",
                        width, 1, 2, width * 385), [], construction=True, glass=glass,
                   nav=nav, fields="        AtriumValid True\n        BlocksFloor True\n",
                   collision_parts=glass)


def full_glass_wall(pack, *, atrium=False):
    # The game resizes each storey horizontally. Keep the pane exactly one
    # storey high so any horizontal subdivision also works on the next floor.
    frame = []
    if atrium:
        item = Item("atrium-glass-wall", "Vollglaswand Atrium",
                    "Ohne Profile. Für eine Glasecke beide Wände bis zum selben Eckpunkt mit Vollglaswand Atrium verglasen.",
                    1, 1, 2, 475, "Large window")
        glass = [AtriumPane(0, 1, 0, 1, 2, 0.018, "blue")]
        components = '"Glazing"'
    else:
        rail = 0.020
        frame = [ContinuousPane(0, rail / 2, 0, 1, rail, 0.104, "steel"),
                 ContinuousPane(0, 2 - rail / 2, 0, 1, rail, 0.104, "graphite")]
        glass = [ContinuousPane(0, 1, 0, 1, 2 - 2 * rail, 0.018, "blue")]
        item = Item("full-glass-wall", "Vollglaswand – variable Breite",
                    "An einer Innen- oder Außenwand aufziehen. Raumhohes Glas ohne Pfosten, mit zwei schmalen Profilen.",
                    1, 1, 2, 475, "Large window")
        components = '"Body"; "Glazing"'
    fields = glass_wall_fields(glass[0].height / 2, components)
    pack.write(item, frame, segment="Window", fields=fields, glass=glass)


def glazings(pack):
    for slug, label, width, pane_count, sill, interior in (
        ("window-panoramic", "Panoramafenster 3 m", 3, 3, 0.19, False),
        ("window-double", "Panoramafenster 2 m", 2, 2, 0.19, False),
        ("window-slim", "Schmales Fenster 1 m", 1, 1, 0.19, False),
        ("glass-wall", "Glastrennwand 2 m", 2, 2, 0.032, True),
    ):
        profile = 0.035
        top = 1.973
        z_depth = 0.23
        frame = [Part(0, 1.985, 0, width, 0.030, z_depth, "graphite"),
                 Part(0, sill / 2, 0, width, sill, z_depth, "ivory" if sill > 0.12 else "steel")]
        for side in (-1, 1):
            frame.append(Part(side * (width - profile) / 2, 1, 0, profile, 2, z_depth, "graphite"))
        pane = width / pane_count
        for index in range(1, pane_count):
            frame.append(Part(-width / 2 + pane * index, (sill + top) / 2, 0,
                              profile, top - sill, z_depth * 0.75, "graphite"))
        glass = [Part((index - (pane_count - 1) / 2) * pane, (top + sill) / 2, 0,
                      pane - profile, top - sill, 0.016, "blue") for index in range(pane_count)]
        description = "Festes, verglastes Wandsegment für die Aula."
        fields = (
            f"        LightAddition {(top - sill) / 2 * width:.3f}\n        OnlyInterior {interior}\n"
            "        DynamicWidth False\n        MergeNeighbors False\n        IsConnector False\n"
        )
        pack.write(Item(slug, label, description, width, 1, 2, width * 425, "Large window"),
                   frame, segment="Window", fields=fields, glass=glass)
    # Native corner merging matches the asset name on both wall segments.
    pack.write(Item("window-corner", "Eckfenster ohne Pfosten",
                    "Beide Schenkel mit diesem Eckfenster bis zur gleichen 90°-Ecke ziehen. Nur horizontale Profile.",
                    1, 1, 2, 425, "Large window"),
               [ContinuousPane(0, 1.985, 0, 1, 0.030, 0.23, "graphite"),
                ContinuousPane(0, 0.05, 0, 1, 0.10, 0.23, "steel")],
               segment="Window", fields=glass_wall_fields(0.935, '"Body"; "Glazing"'),
               glass=[AtriumPane(0, 1.035, 0, 1, 1.87, 0.018, "blue")])
    atrium_partitions(pack)
    full_glass_wall(pack)
    full_glass_wall(pack, atrium=True)


def door(pack, *, security):
    width = 2 if security else 1
    item = Item("security-gate" if security else "stairwell-door",
                "Glas-Zugangsschleuse" if security else "Treppenhaustür",
                "Zweiflügelige Glasschiebetür mit Kontraststreifen. Sie verwendet die Zutrittsregeln des Spiels." if security
                else "Begehbare Tür aus dunklem Stahl mit verglastem Sichtfeld.",
                width, 1, 2, 1270 if security else 860, "Double glass door" if security else "Standard door")
    frame = [Part(0, 1.931, 0, width, 0.138, 0.24, "graphite"),
             Part(0, 0.006, 0, width - 0.144, 0.012, 0.184, "steel")]
    leaf_previews = []
    geometry = ""
    transforms = []
    base_hinges = ("DoorHinge", "DoorHinge (1)") if security else ("DoorHinge",)
    hinges = "".join(f'    DoorScript {{\n        TransformParent {quote(name)}\n'
                     "        RemoveComponent True\n    }\n" for name in base_hinges)
    for index, side in enumerate((-1, 1), 1):
        frame.append(Part(side * (width / 2 - 0.036), 0.931, 0, 0.072, 1.862, 0.234, "graphite"))
        if side > 0 and not security:
            continue
        hinge = f"AulaPivot{index}"
        pivot = side * (width / 2 - 0.072)
        leaf_width = (width - 0.144) / len(base_hinges)
        x = -side * leaf_width / 2
        rail = 0.034 if security else 0.055
        low, high = (0.117, 1.80) if security else (0.95, 1.57)
        clear_width = leaf_width - 2 * rail
        leaf = [Part(x, (0.012 + low) / 2, 0, leaf_width, low - 0.012, 0.080, "graphite"),
                Part(x, (high + 1.862) / 2, 0, leaf_width, 1.862 - high, 0.080, "graphite")]
        glass = [Part(x, (low + high) / 2, 0, clear_width, high - low, 0.018, "blue")]
        for edge in (-1, 1):
            leaf.append(Part(x + edge * (leaf_width - rail) / 2, (low + high) / 2, 0,
                             rail, high - low, 0.080, "graphite"))
        if security:
            leaf.extend([Part(x, 0.964, 0, clear_width, 0.042, 0.024, "silver"),
                         Part(x, 0.917, 0, clear_width, 0.014, 0.024, "teal"),
                         Part(x, 0.070, 0, leaf_width, 0.032, 0.083, "steel")])
        else:
            leaf.extend(Part(x + 0.30, 0.855, face * 0.062, 0.14, 0.030, 0.046, "silver")
                        for face in (-1, 1))
        transforms.append(model_transform(hinge, (pivot, 0, 0), (0, 90, 0)))
        hinges += (
            f'    DoorScript {{\n        TransformParent "{hinge}"\n        Speed 2.8\n'
            "        Owner self\n        IsSegment True\n        Scale True\n        waitTime 0.55\n    }\n"
        )
        geometry += pack.mesh(f"{item.slug}-leaf-{index}", sliding_mesh(leaf), f"Leaf{index}", hinge)
        geometry += pack.mesh(f"{item.slug}-glass-{index}", sliding_mesh(glass), f"LeafGlass{index}", hinge, "Glass")
        leaf_previews.extend(PlacedMesh(part, x=pivot) for part in leaf + glass)
    pack.write(item, frame, segment="Door",
               fields="        IsConnector True\n        DynamicWidth False\n",
               children=geometry, anchors=transforms_record(transforms),
               records=hinges, preview=frame + leaf_previews)


def security_front(pack):
    for width in (1, 2, 3):
        frame = [Part(0, 0.035, 0, width, 0.070, 0.230, "graphite"),
                 Part(0, 1.982, 0, width, 0.036, 0.230, "graphite"),
                 Part(0, 0.336, 0, width, 0.031, 0.032, "steel"),
                 Part(0, 0.861, 0, width, 0.018, 0.028, "silver")]
        for side in (-1, 1):
            frame.append(Part(side * (width / 2 - 0.012), 1.017, 0, 0.024, 1.894, 0.074, "steel"))
            for i in range(10 * width):
                frame.append(Part(-width / 2 + 0.05 + i * 0.10, 0.915, side * 0.013,
                                  0.058, 0.018, 0.004, "silver"))
        pack.write(Item(f"security-sidelight-{width}", f"Schleusenfenster {width} m",
                        "Festes Sicherheitsglas für die Innenwand neben dem Schnelllauftor. Kein Durchgang.",
                        width, 1, 2, 385 * width, "Large window"),
                   frame, segment="Window", glass=[Part(0, 1.017, 0, width - 0.048, 1.894, 0.021, "blue")],
                   fields=f"        LightAddition {0.92 * width:.3f}\n        OnlyInterior True\n"
                          "        DynamicWidth False\n        MergeNeighbors False\n        IsConnector False\n")

    lane = [Part(0, 0.035, 0, 0.228, 0.07, 2, "graphite"),
            Part(0, 0.855, 0, 0.090, 0.024, 1.46, "silver"),
            Part(0, 0.335, 0, 0.075, 0.030, 1.46, "steel")]
    for side in (-1, 1):
        lane += [Part(0, 0.49, side * 0.854, 0.206, 0.84, 0.276, "steel"),
                 Part(0, 0.938, side * 0.854, 0.224, 0.066, 0.292, "graphite"),
                 Part(0, 0.975, side * 0.854, 0.142, 0.009, 0.194, "screen"),
                 Part(0, 0.981, side * 0.854, 0.068, 0.005, 0.045, "mint"),
                 Part(0, 0.74, side * 0.994, 0.139, 0.026, 0.009, "mint"),
                 Part(0, 0.57, side * 0.994, 0.043, 0.085, 0.009, "black")]
    pack.write(Item("security-lane", "Schleuseninsel freistehend",
                    "Zwei Inseln parallel mit einem freien Rasterfeld dazwischen aufstellen. Offene Spur ohne Zutrittsprüfung.",
                    1, 2, 1, 795), lane,
               glass=[Part(0, 0.457, 0, 0.022, 0.783, 1.437, "blue")],
               nav=outline(-0.114, 0.114, -0.998, 0.998))


def speed_gate(pack):
    item = Item("security-speed-gate", "Sicherheitsschleuse Schnelllauftor",
                "Durchgang mit seitlich öffnenden Glasflügeln und Kartenleser. Verwendet die Raum- und Türregeln des Spiels.",
                2, 1, 2, 1550, "Double glass door")
    posts = []
    preview = []
    geometry = ""
    anchors = []
    hinges = ""
    for index, side in enumerate((-1, 1), 1):
        pedestal_x = side * 0.84
        posts += [
            Part(pedestal_x, 0.035, 0, 0.32, 0.070, 0.33, "graphite"),
            Part(pedestal_x, 0.48, 0, 0.28, 0.85, 0.29, "steel"),
            Part(pedestal_x, 0.947, 0, 0.31, 0.084, 0.32, "graphite"),
            Part(pedestal_x, 0.993, 0.044, 0.139, 0.016, 0.091, "screen"),
            Part(pedestal_x, 0.692, 0.159, 0.175, 0.017, 0.012, "mint"),
            Part(pedestal_x + side * 0.047, 0.589, 0.155, 0.105, 0.062, 0.013, "oak"),
        ]
        anchor = f"AulaSpeedGatePivot{index}"
        gate_x = side * 0.70
        anchors.append(model_transform(anchor, (gate_x, 0, 0), (0, 90, 0)))
        wing = [Part(-side * 0.346, 0.605, 0, 0.682, 0.55, 0.024, "blue")]
        rails = [Part(-side * 0.346, 0.336, 0, 0.682, 0.031, 0.035, "steel"),
                 Part(-side * 0.346, 0.861, 0, 0.682, 0.018, 0.028, "silver")]
        geometry += pack.mesh(f"{item.slug}-wing-{index}", [PlacedMesh(part, -tau / 4) for part in wing],
                              f"SpeedGateGlass{index}", anchor, "Glass")
        geometry += pack.mesh(f"{item.slug}-rail-{index}", [PlacedMesh(part, -tau / 4) for part in rails],
                              f"SpeedGateRails{index}", anchor)
        hinges += (
            f'    DoorScript {{\n        TransformParent "{anchor}"\n        Speed 2.8\n'
            '        Owner self\n        IsSegment True\n        Scale True\n        waitTime 0.6\n    }\n'
        )
        preview.extend(PlacedMesh(part, x=gate_x) for part in wing + rails)
    pack.write(item, posts, segment="Door", anchors=transforms_record(anchors), children=geometry,
               records=hinges, preview=posts + preview,
               fields="        IsConnector True\n        DynamicWidth False\n        OnlyInterior True\n")


def model_transform(name, position, rotation=(0, 0, 0), scale=(1, 1, 1)):
    position, rotation, scale = ("; ".join(str(value) for value in axis) for axis in (position, rotation, scale))
    return f'        {{ Name "{name}"; Position [ {position} ]; Rotation [ {rotation} ]; Scale [ {scale} ] }}\n'


def transforms_record(records):
    return "    Transforms [\n" + "".join(records) + "    ]\n"


def sliding_mesh(parts):
    # DoorScript scales local Z. Undo the anchor's quarter turn for a flush closed leaf.
    return [PlacedMesh(part, -tau / 4) for part in parts]


def elevator(pack, width, depth=1, shaft=False):
    base = {(1, 1): "Elevator", (2, 1): "Big Elevator", (2, 2): "Bigger Elevator"}[width, depth]
    size = {(1, 1): "Kompakt", (2, 1): "Breit", (2, 2): "XL 2 × 2 m"}[width, depth]
    key = f"{width}-xl" if depth == 2 else str(width)
    slug = "elevator-" + key + ("-shaft" if shaft else "")
    front = depth / 2
    floor_panel = [Part(0, 0.023, 0, width - 0.02, 0.046, depth - 0.02, "steel"),
                       Part(0, 1.98, 0, width - 0.02, 0.040, depth - 0.02, "graphite"),
                       Part(0, 1.00, -front + 0.028, width - 0.02, 2.00, 0.055, "graphite")]
    floor_panel.extend(Part(side * (width / 2 - 0.035), 1.0, 0, 0.07, 2, depth, "graphite") for side in (-1, 1))
    records = ""
    anchors = ""
    door_setup = ""
    children = ""
    fields = "        ElevatorDisplay [ ]\n"
    anchor_models = []
    if shaft:
        base += " Shaft"
        floor_panel.append(Part(0, 1, front - 0.028, width, 2, 0.055, "graphite"))
        preview = floor_panel
    else:
        opening = 0.65 if width == 1 else 1.30
        cheek = (width - opening) / 2
        for side in (-1, 1):
            x = side * (width / 2 - cheek / 2)
            floor_panel += [
                Part(x, 0.924, front - 0.051, cheek, 1.85, 0.151, "graphite"),
                Part(x, 0.929, front + 0.027, cheek - 0.028, 1.81, 0.036, "steel"),
                Part(side * opening / 2, 0.934, front + 0.027, 0.042, 1.826, 0.070, "silver"),
                Part(side * (opening / 2 + 0.035), 0.934, front + 0.054, 0.013, 1.81, 0.017, "graphite"),
            ]
        panel_x = opening / 2 + cheek / 2
        floor_panel += [
            Part(0, 1.91, front - 0.048, width, 0.18, 0.168, "graphite"),
            Part(0, 1.865, front + 0.023, width - 0.025, 0.070, 0.058, "steel"),
            Part(0, 1.838, front + 0.057, opening, 0.016, 0.013, "ivory"),
            Part(0, 1.936, front + 0.041, 0.273, 0.103, 0.020, "black"),
            Part(panel_x, 1.084, front + 0.052, min(0.095, cheek - 0.02), 0.236, 0.025, "black"),
            Part(panel_x, 1.124, front + 0.067, 0.032, 0.032, 0.011, "steel"),
            Part(panel_x, 1.063, front + 0.067, 0.032, 0.032, 0.011, "silver"),
            Part(panel_x, 1.024, front + 0.069, 0.022, 0.011, 0.006, "mint"),
            Part(0, 0.052, front + 0.008, opening, 0.014, 0.072, "silver"),
        ]
        for index in range(3):
            floor_panel.append(Part(0, 0.061, front - 0.018 + index * 0.015, opening - 0.024,
                                    0.003, 0.002, "graphite"))
        preview = list(floor_panel)
        segments = ((0, 0.028, 0.032, 0.006), (0.019, 0.015, 0.006, 0.022),
                    (0.019, -0.015, 0.006, 0.022), (0, -0.028, 0.032, 0.006),
                    (-0.019, -0.015, 0.006, 0.022), (-0.019, 0.015, 0.006, 0.022),
                    (0, 0, 0.032, 0.006))
        for digit in (0, 1):
            for segment, (x, y, w, h) in enumerate(segments):
                name = f"AulaLiftDigit{digit}Segment{segment}"
                model = f"{slug}-digit-{digit}-{segment}"
                geometry = [Part((digit - 0.5) * 0.059 + x, 1.936 + y, front + 0.054,
                                 w, h, 0.003, "blue")]
                child = pack.mesh(model, geometry, name)
                children += child.replace('Tag "Highlight"', 'Tag "IgnoreMesh"')
                if digit == 1 and segment < 6:
                    preview += geometry
                else:
                    records += f'    MeshRenderer {{\n        TransformParent "{name}"\n        enabled False\n    }}\n'
        hinges = []
        for i, side in enumerate((1,) if width == 1 else (-1, 1), 1):
            root = f"AulaLiftHinge{i}"
            hinges.append(quote(root))
            leaf_width = opening if width == 1 else opening / 2
            pivot = side * opening / 2
            door_z = front - 0.042
            anchor_models.append(model_transform(root, (pivot, 0, door_z), (0, 90, 0)))
            face_x = -side * leaf_width / 2
            leaf_preview = [
                Part(face_x, 0.936, 0, leaf_width - 0.007, 1.76, 0.045, "steel"),
                Part(face_x, 0.936, 0.022, leaf_width - 0.030, 1.729, 0.008, "silver"),
                Part(-side * leaf_width * 0.93, 0.938, 0.028, 0.010, 1.754, 0.007, "steel"),
                Part(face_x, 0.070, 0.029, leaf_width - 0.012, 0.021, 0.005, "graphite"),
            ]
            leaf = sliding_mesh(leaf_preview)
            children += pack.mesh(f"{slug}-leaf-{i}", leaf, f"CabinDoor{i}", root)
            preview.extend(PlacedMesh(part, x=pivot, z=door_z) for part in leaf_preview)
            door_setup += (
                f"    DoorScript {{\n        TransformParent {quote(root)}\n"
                "        Scale True\n        IsSegment False\n        FOwner self\n        Speed 2.4\n    }\n"
            )
        fields += f"        ElevatorDoors [ {'; '.join(hinges)} ]\n"
    label = ("Aufzugsschacht " if shaft else "Schiebetüraufzug ") + size
    description = (f"Geschlossenes Zwischenstück für den Aufzug {size}." if shaft
                   else "Funktionaler Aufzug mit seitlich öffnenden Türen. Nur Module gleicher Größe stapeln.")
    cost = (2350 + width * depth * 950) if not shaft else 510 + width * depth * 180
    if anchor_models:
        anchors = transforms_record(anchor_models)
    pack.write(Item(slug, label, description, width, depth, 2, cost, base),
               floor_panel, preserve=True, collider=False, anchors=anchors, early_records=door_setup,
               records=records, children=children, preview=preview, fields=fields, construction=True)


@dataclass(frozen=True)
class StairStringer:
    start: tuple[float, float, float]
    end: tuple[float, float, float]
    width: float = 0.075
    depth: float = 0.14
    color: str = "graphite"

    def faces(self):
        dx = self.end[0] - self.start[0]
        dz = self.end[2] - self.start[2]
        ux, _, uz = mesh.unit((dz, 0, -dx))
        rings = [
            [(x + sign * self.width / 2 * ux, y - lower * self.depth, z + sign * self.width / 2 * uz)
             for sign, lower in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
            for x, y, z in (self.start, self.end)
        ]
        first, last = rings
        quads = [tuple(first), tuple(reversed(last))]
        for index in range(4):
            following = (index + 1) % 4
            quads.append((first[index], last[index], last[following], first[following]))
        for points in quads:
            a, b, c = points[:3]
            edges = (tuple(j - i for i, j in zip(a, b)), tuple(j - i for i, j in zip(a, c)))
            yield points, mesh.unit(mesh.cross(*edges))


def stair_boundary(turn, outside, inside, end, dx, dz):
    # Keep the inner cell and the two wall faces clear on both floors.
    points = [(outside, -outside), (outside, end), (inside, end),
              (inside, -inside), (-end, -inside), (-end, -outside)]
    if turn < 0:
        points.reverse()
    return " ".join(f"[ {turn * x + dx:.4f}; {z + dz:.4f} ]" for x, z in points)


def stair_colliders(turn, dx, dz, margin):
    # The base prefab has three root boxes. The loader reuses the first box on a transform,
    # so attach each replacement to a different anchor after removing the inherited boxes.
    boxes = "    BoxCollider { RemoveComponent True }\n" * 3
    anchors = []
    clear = 1 - margin
    center = (1 + margin) / 2
    for name, x, z, width, depth, height in (
        ("Lower", center, 0.5, clear, 1, 1),
        ("Landing", center, -0.5, clear, 1, 1),
        ("Upper", -clear / 2, -center, 1 + margin, clear, 2),
    ):
        anchor = "AulaStairBox" + name
        anchors.append(model_transform(anchor, (round(turn * x + dx, 4), 0, round(z + dz, 4))))
        boxes += (f'    BoxCollider {{\n        TransformParent "{anchor}"\n'
                  f"        center [ 0; {height / 2}; 0 ]\n"
                  f"        size [ {width - 0.004:.4f}; {height}; {depth - 0.004:.4f} ]\n    }}\n")
    return anchors, boxes


def stairs(pack, turn=0, *, core=False):
    if turn:
        wall_margin = 0.14
        run_width = 1 - wall_margin
        center = 1 - run_width / 2
        treads = [(center * turn, (i + 1) / 6, 1 - (i + 0.5) / 6, run_width, 1 / 6) for i in range(6)]
        treads.append((center * turn, 1, -0.5, run_width, 1))
        treads.append((turn * wall_margin / 2, 1, -center, wall_margin, run_width))
        treads.extend([(-turn * (i + 0.5) / 6, 1 + (i + 1) / 6, -center, 1 / 6, run_width) for i in range(6)])
        length, width = 2, 2
        side = "Right" if turn == 1 else "Left"
        base = f"{side} Quarter Turn Stairs"
        slug = "stair-quarter" if turn == 1 else "stair-quarter-mirrored"
        label = "Vierteltreppe rechts" if turn == 1 else "Vierteltreppe links"
        offsets = [(center * turn, 0, 1), (center * turn, 1, 0), (0.36 * turn, 1, -center),
                   (-0.75 * turn, 2, -center), (-1 * turn, 2, -center)]
        hole_position = (0.11 * turn, 2, -0.11)
        hole_rotation = (0, 90 if turn == 1 else 180, 0)
        hole_scale = (1.6, 1, 1.6)
    else:
        treads = [(0, (i + 1) / 12 * 2, 1.44 - (i + 0.5) * 0.24, 1, 0.24) for i in range(12)]
        length, width, base = 3, 1, "Stairs"
        slug, label = "stair-straight", "Gerade Treppe Eiche"
        offsets = [(0, 0, 1.7), (0, 2, -1.7)]
        hole_position, hole_rotation, hole_scale = (0, 2, -0.02), (0, 0, 0), (0.8, 1, 2.88)
    parts = []
    for side in (-1, 1):
        inset = side * 0.32
        if turn:
            rail_x = center * turn + inset
            rail_z = -center + inset
            parts.extend([
                StairStringer((rail_x, 0.14, 0.98), (rail_x, 0.95, 0.015)),
                StairStringer((-turn * 0.015, 1.12, rail_z), (-turn * 0.97, 1.95, rail_z)),
                Part(rail_x, 0.85, -0.491, 0.075, 0.17, 0.981, "graphite"),
                Part(0.13 * turn, 0.85, rail_z, 0.26, 0.17, 0.072, "graphite"),
            ])
        else:
            parts.append(StairStringer((inset, 0.14, 1.424), (inset, 1.94, -1.424)))
    for x, y, z, tread_width, tread_depth in treads:
        parts.append(Part(x, y - 0.107, z, tread_width, 0.115, tread_depth, "graphite"))
        parts.append(Part(x, y - 0.025, z, tread_width, 0.050, tread_depth, "oak"))
        if turn and x * turn < 0:
            parts.append(Part(x + turn * (tread_width / 2 - 0.014), y + 0.002, z,
                              0.018, 0.004, tread_depth * 0.88, "light"))
        else:
            parts.append(Part(x, y + 0.002, z + tread_depth / 2 - 0.014,
                              tread_width * 0.88, 0.004, 0.018, "light"))

    dx, dz = 0, 0
    anchors, boxes = [], ""
    if core:
        # Keep the old origin for saved quarter stairs. A new stair snaps to the
        # landing cell, so room lookup never samples the corner of the core room.
        dx, dz = -0.5 * turn, 0.5
        slug += "-core"
        label = "Kerntreppe rechts" if turn == 1 else "Kerntreppe links"
        parts = [PlacedMesh(part, x=dx, z=dz) for part in parts]
        offsets = [(round(x + dx, 4), y, round(z + dz, 4)) for x, y, z in offsets]
        hx, hy, hz = hole_position
        hole_position = (hx + dx, hy, hz + dz)
    if turn:
        anchors, boxes = stair_colliders(turn, dx, dz, wall_margin)

    # Base mesh stripping can leave null transform references in cloned stairs.
    waypoints = [f"AulaStairWaypoint{i}" for i in range(len(offsets))]
    records = transforms_record(
        [model_transform(name, position) for name, position in zip(waypoints, offsets, strict=True)] +
        [model_transform("AulaStairOpening", hole_position, hole_rotation, hole_scale)] + anchors
    )
    fields = ("        OffsetPoints [ " + "; ".join(waypoints) + " ]\n"
              '        CustomHoleTransform "AulaStairOpening"\n')
    description = "Begehbare Treppe mit Etagenanbindung und passender Deckenöffnung."
    if turn:
        description = ("Für einen 1 × 1 m großen Kern. Das Podest diagonal gegenüber dem Kern platzieren."
                       if core else "Klassische Ecktreppe. Für einen Raum in der Innenecke die Kerntreppe wählen.")
        build = stair_boundary(turn, 0.999, wall_margin, 0.999, dx, dz)
        nav = stair_boundary(turn, 0.90, wall_margin + 0.04, 0.70, dx, dz)
        fields += (f"        OnXEdge {not core}\n        OnYEdge {not core}\n"
                   "        GenerateBoundaryOnStart False\n"
                   f"        BuildBoundary [ {build} ]\n        MeshBoundary [ {build} ]\n"
                   f"        NavBoundary [ {nav} ]\n")
    pack.write(Item(slug, label, description,
                    width, length, 2, 1380 if turn else 970, base),
               parts, preserve=True, collider=False, anchors=records, records=boxes, fields=fields, construction=True)


def railings_and_stairwell(pack):
    for turn in (0, -1, 1):
        for run in (1,) if turn else (1, 2):
            # All horizontal tops and glass panels end on the same connection plane.
            rail = [Part(0, 0.909, 0.40, run, 0.055, 0.059, "graphite"),
                    Part(0, 0.077, 0.40, run, 0.046, 0.058, "steel")]
            glass = [Part(0, 0.481, 0.40, run, 0.77, 0.019, "blue")]
            if turn:
                span = 0.8705
                rail.extend([Part(turn * 0.40, 0.909, (span - 1) / 2, 0.059, 0.055, span, "graphite"),
                             Part(turn * 0.40, 0.077, (span - 1) / 2, 0.058, 0.046, span, "steel")])
                span_glass = 0.8905
                glass.append(Part(turn * 0.40, 0.481, (span_glass - 1) / 2, 0.019, 0.77, span_glass, "blue"))
            slug = {0: f"railing-{run}", -1: "railing-corner", 1: "railing-corner-mirrored"}[turn]
            title = {0: f"Glasgeländer gerade {run} m", -1: "Glasgeländer Ecke links", 1: "Glasgeländer Ecke rechts"}[turn]
            navigation = rectangle(run - 0.004, 0.365, 0.436)
            if turn:
                # One continuous contour follows both legs without closing the inside corner.
                corner = [(-0.498, 0.365), (0.365, 0.365), (0.365, -0.498), (0.435, -0.498),
                          (0.435, 0.365), (0.498, 0.365), (0.498, 0.436), (-0.498, 0.436)]
                if turn < 0:
                    corner = [(-x, z) for x, z in reversed(corner)]
                navigation = " ".join(f"[ {x:.4f}; {z:.4f} ]" for x, z in corner)
            pack.write(Item(slug, title, "Glasbrüstung für den Rand eines Podests oder einer Galerie.",
                            run, 1, 0.95, 250 * run), rail, glass=glass, nav=navigation,
                       fields="        AtriumValid True\n        BlocksFloor True\n")
    landing = [Part(0, 0.010, 0, 2, 0.019, 1, "graphite"), Part(0, 0.021, 0, 2, 0.010, 1, "ivory"),
               Part(0, 0.026, 0.466, 2, 0.008, 0.041, "oak")]
    pack.write(Item("landing-tile", "Treppenpodest Abschluss", "Bündige, begehbare Auflage für bereits gebaute Podeste.",
                    2, 1, 0.033, 215), landing, mounting="floor-overlay")
    handrail = [Part(0, 0.94, 0.22, 2, 0.063, 0.083, "oak")]
    handrail += [Part(side * 0.73, 0.896, 0.155, 0.049, 0.056, 0.11, "steel") for side in (-1, 1)]
    pack.write(Item("handrail", "Wandhandlauf Eiche", "Bündiger 2-m-Handlauf für Flure und Treppenpodeste.",
                    2, 1, 1, 180), handrail, mounting="wall")
    digit_segments = (
        (0, 0.115, 0.15, 0.024), (0.08, 0.059, 0.024, 0.108), (0.08, -0.059, 0.024, 0.108),
        (0, -0.115, 0.15, 0.024), (-0.08, -0.059, 0.024, 0.108), (-0.08, 0.059, 0.024, 0.108),
        (0, 0, 0.15, 0.024),
    )
    numbers = ("012345", "12", "01643", "01236", "5612", "05623", "054326", "012", "0123456", "012356")
    for value, segments in enumerate(numbers):
        parts = [Part(0, 1.435, 0.125, 0.39, 0.40, 0.046, "graphite")]
        for index in map(int, segments):
            x, y, w, h = digit_segments[index]
            parts.append(Part(x, 1.435 + y, 0.153, w, h, 0.012, "ivory"))
        if value == 0:
            parts.append(Part(0, 1.29, 0.154, 0.11, 0.013, 0.012, "blue"))
        pack.write(Item(f"floor-sign-{value}", f"Etagenzeichen {value} {'(EG)' if value == 0 else ''}".strip(),
                        "Wandschild für das Treppenhaus und den Aufzugsvorraum.",
                        1, 1, 1.65, 65), parts, mounting="wall")
    door(pack, security=False)


def decorations(pack):
    bench = [Part(0, 0.41, 0, 2, 0.094, 0.56, "oak"),
             Part(0, 0.460, 0, 1.98, 0.019, 0.53, "oak"),
             Part(0, 0.34, 0, 1.86, 0.071, 0.42, "graphite")]
    bench.extend(Part(side * 0.78, 0.163, 0, 0.073, 0.326, 0.51, "steel") for side in (-1, 1))
    pack.write(Item("gallery-bench", "Galeriebank Eiche", "Bündige Sitzbank für Wartebereiche und Galerien.",
                    2, 1, 0.48, 390, "Couch"), bench,
               records=lounge_points((-0.41, 0.42), (0.41, 0.42)))
    sculpture = [fittings.round_shell((0, 0, 0), "ivory", ((0.006, 0.33), (0.20, 0.33)), segments=32)]
    for index in range(3):
        x = 0.23 * (index - 1)
        height = 0.92 + index * 0.18
        sculpture.append(RoundedMesh((x, 0.20, 0), ((0, 0.078, 0.088), (height * 0.65, 0.105, 0.101),
                                                       (height, 0.055, 0.05)),
                                     "oak" if index == 1 else "steel", segments=18))
    pack.write(Item("sculpture-trio", "Skulptur Trio", "Drei abgerundete Stelen auf einem Steinsockel.",
                    1, 1, 1.49, 720), sculpture)
    for slug, label, colors in (
        ("wall-art-teal", "Wandkunst Lagune", ("ivory", "teal", "blue")),
        ("wall-art-oak", "Wandkunst Dünen", ("black", "oak", "light")),
    ):
        base = [Part(0, 1.35, 0.121, 1.64, 0.86, 0.046, "graphite"),
                Part(0, 1.35, 0.147, 1.59, 0.81, 0.016, colors[0])]
        for index in range(5):
            x = (index - 2) * 0.30
            y = 1.36 + 0.13 * sin(index * 0.9)
            base.append(RoundedMesh((x, y, 0.166), ((0, 0.17, 0.17), (0.012, 0.15, 0.15)),
                                    colors[1 + index % 2], True, 28))
        pack.write(Item(slug, label, "Gerahmtes Relief für Galerien und das Foyer.",
                        2, 1, 1.79, 295), base, mounting="wall")
    planter = [fittings.round_shell((0, 0, 0), "ivory", ((0.006, 0.29), (0.10, 0.31), (0.48, 0.36),
                                                               (0.51, 0.36)), segments=32),
               fittings.round_shell((0, 0, 0), "oak-dark", ((0.497, 0.33), (0.505, 0.33)), segments=32)]
    planter.append(fittings.round_shell((0, 0, 0), "steel", ((0, 0.30), (0.045, 0.307)), segments=32))
    planter += greenery(0, 0.50, 0, 0.37, 0.59, 55)
    pack.write(Item("planter-stone", "Pflanzkübel Mineralstein", "Runder Pflanzkübel mit einer dichtblättrigen Pflanze.",
                    1, 1, 1.19, 365), planter)


def gallery_collection(pack):
    for slug, label, base, colors in (
        ("painting-wave", "Wandbild Wasserlinien", (35, 54, 60), ((103, 172, 170), (192, 204, 179), (65, 123, 129))),
        ("painting-land", "Wandbild Hügellandschaft", (214, 201, 168), ((151, 110, 75), (94, 115, 93), (178, 153, 114))),
        ("painting-forms", "Wandbild Formen", (218, 210, 192), ((96, 123, 111), (162, 108, 76), (52, 73, 79))),
    ):
        artwork = Image.new("RGB", (1024, 512), base)
        draw = ImageDraw.Draw(artwork)
        for index, color in enumerate(colors):
            if slug == "painting-forms":
                x = 130 + index * 255
                y = 110 - index % 2 * 51
                draw.ellipse((x, y, x + 215, y + 230), fill=color)
                draw.rectangle((x + 45, y + 223, x + 215, 475), fill=color)
                continue
            wave = []
            for x in range(0, 1026, 8):
                y = 180 + index * 85 + (42 - index * 4) * sin(x / 190 + index * 0.92)
                wave.append((x, round(y)))
            draw.polygon(wave + [(1024, 512), (0, 512)], fill=color)
        frame = [Part(0, 1.29, 0.126, 1.94, 0.99, 0.078, "oak"),
                 Part(0, 1.29, 0.168, 1.88, 0.94, 0.014, "ivory")]
        child = pack.image_panel(f"{slug}-art", "AulaArtFace", (1.84, 0.92), (0, 1.29, 0.179), image=artwork)
        pack.write(Item(slug, label, "Gerahmter Kunstdruck für Empfang oder Galerie.", 2, 1, 1.79, 440),
                   frame, mounting="wall", children=child)

    arch = [Part(0, 0.108, 0, 0.86, 0.216, 0.76, "ivory")]
    for index in range(24):
        angle = pi * index / 23
        arch.append(RoundedMesh((cos(angle) * 0.25, 0.58 + sin(angle) * 0.46, 0),
                                ((-0.037, 0.066, 0.071), (0.037, 0.066, 0.071)), "oak", True, 12))
    arch.extend(Part(side * 0.25, 0.385, 0, 0.094, 0.36, 0.12, "oak") for side in (-1, 1))
    pack.write(Item("sculpture-arch", "Skulptur Bogen", "Runder Bogen aus Eiche auf einem steinernen Sockel.",
                    1, 1, 1.14, 640), arch)
    for slug, title, size, number in (
        ("plant-fern", "Farn im Terrakottatopf", 0.26, 22),
        ("plant-canopy", "Galeriepflanze im Steintopf", 0.34, 86),
        ("plant-green-wall", "Pflanzenwand Eiche", 0.24, 46),
    ):
        if slug == "plant-green-wall":
            parts = [Part(0, 1.0, 0.167, 2, 1.86, 0.103, "oak"),
                     Part(0, 1.0, 0.223, 1.92, 1.74, 0.073, "graphite")]
            for index in range(15):
                x = (index % 5 - 2) * 0.337
                y = 0.24 + index // 5 * 0.50
                parts += greenery(x, y, 0.337, size, 0.47, number + index)
            mounting, width, height = "wall", 2, 1.93
        else:
            pot = "coral" if number == 22 else "ivory"
            parts = [fittings.round_shell((0, 0, 0), pot, ((0.011, size * 0.67), (0.49, size)),
                                            segments=30),
                     fittings.round_shell((0, 0, 0), "oak-dark", ((0.471, size * 0.96), (0.488, size * 0.96)),
                                            segments=30)]
            parts.append(fittings.round_shell((0, 0, 0), "steel", ((0, size * 0.68), (0.054, size * 0.71)),
                                                segments=30))
            parts += greenery(0, 0.477, 0, size * 1.31, 0.60 if number == 22 else 1.13, number)
            mounting, width, height = "floor", 1, 1.16 if number == 22 else 1.67
        pack.write(Item(slug, title, "Grünpflanze für Aula, Empfang und Galerien.", width, 1, height, 405),
                   parts, mounting=mounting)


def wall_logo(pack):
    parts = [Part(0, 1.34, 0.145, 2, 0.79, 0.074, "graphite"),
             Part(0, 1.34, 0.19, 1.85, 0.65, 0.021, "black")]
    for index in range(3):
        x = 0.26 * (index - 1)
        for direction in (-1, 1):
            parts.append(PlacedMesh(Part(0, 1.34 + direction * 0.095, 0, 0.20, 0.096, 0.026, "light"),
                                    direction * 0.08, x=x + direction * 0.038, z=0.213))
    pack.write(Item("wall-logo", "Wandlogo Leuchtzeichen", "Dreiteiliges, beleuchtetes Emblem für die Empfangswand.",
                    2, 1, 1.76, 550), parts, mounting="wall", fields="        Lighting 0.18\n        Wattage 10\n",
               records=lamp_records((0, 1.58, 0.25), 0.24, 2.2))


def water_texture(width):
    # Periodic streamlets and small travelling ripples over dark slate.
    w, h = width * 256, 512
    rng = Random(42)
    tile = Image.new("RGB", (w, h))
    pixels = tile.load()
    streaks = [rng.random() ** 3 for _ in range(w)]
    ripple_phases = [rng.random() * tau for _ in range(w // 32)]
    for y in range(h):
        phase = tau * y / h
        ripple = 1.8 * sin(phase * 5) + 0.6 * sin(phase * 14)
        for x in range(w):
            sample = x + sin(x * 0.071 + phase * 3) * 2.4 + ripple * sin(x * 0.135)
            i = int(sample) % w
            fine = streaks[i] * 0.58 + streaks[(i + 1) % w] * 0.42
            band = sin(x * 0.048 + sin(phase * 3 + x * 0.031) * 0.53)
            drift = ripple_phases[x // 32]
            swell = sin(phase * (8 + x // 32 % 7) + drift + 1.4 * sin(x * 0.112 + phase * 4))
            reflected = (0.5 + 0.5 * sin(phase * 37 + drift + 3 * swell + x * 0.11)) ** 15
            value = (0.14 + 0.055 * band + fine * (0.52 + 0.26 * swell) +
                     reflected * (0.05 + 0.21 * fine))
            pixels[x, y] = tuple(min(255, int(base + span * value))
                                 for base, span in ((19, 185), (58, 167), (70, 165)))
    image = Image.new("RGB", (w, h * 2))
    image.paste(tile)
    image.paste(tile, (0, h))
    return image


def waterfall_collection(pack):
    # The wall builder adds half of Room.WallOffset at each end. Keep
    # grid parity and utility loads based on the opening, not the clear span.
    for grid, inset in ((2, False), (4, False), (2, True), (4, True)):
        width = grid - 0.20 if inset else grid
        key = f"niche-{grid}" if inset else str(grid)
        series = "Nische " if inset else ""
        span = width - 0.126
        face = pack.image_panel(f"cascade-{key}", "AulaWaterSheet", (span, 2), (0, 1, 0.263),
                                image=water_texture(grid))
        for level, label in (("single", "Kompakt"), ("base", "Becken"), ("middle", "Mittelstück"), ("top", "Auslass")):
            basin = level in ("single", "base")
            outlet = level in ("single", "top")
            parts = [Part(0, 1, 0.192, width, 2, 0.132, "graphite")]
            for side in (-1, 1):
                parts += [Part(side * (width / 2 - 0.031), 1, 0.241, 0.062, 2, 0.191, "steel"),
                          Part(side * (width / 2 - 0.045), 1, 0.338, 0.013, 2, 0.006, "light")]
            fields = "        AtriumValid True\n"
            description = "Im Luftraum zwischen Becken und Auslass derselben Breite setzen."
            if basin:
                parts += [Part(0, 0.091, 0.563, width, 0.182, 0.874, "graphite"),
                          Part(0, 0.187, 0.600, width - 0.090, 0.015, 0.665, "teal"),
                          Part(0, 0.217, 0.956, width, 0.070, 0.088, "ivory"),
                          Part(0, 0.160, 0.995, width, 0.008, 0.008, "light")]
                for side in (-1, 1):
                    parts.append(Part(side * (width / 2 - 0.033), 0.217, 0.587, 0.066, 0.070, 0.650, "ivory"))
                rng = Random(214)
                for i in range(grid * 18):
                    x = (i + 0.5) * (width - 0.20) / (grid * 18) - width / 2 + 0.10
                    parts.append(Part(x, 0.198, 0.322 + rng.uniform(-0.02, 0.02), 0.052,
                                      rng.uniform(0.01, 0.037), rng.uniform(0.053, 0.10),
                                      rng.choice(("blue", "silver", "ivory"))))
                for i in range(grid * 5 - 1):
                    x = (i + 1) * width / (grid * 5) - width / 2 if inset else i * 0.20 - width / 2 + 0.20
                    parts.append(RoundedMesh((x, 0.175, rng.uniform(0.708, 0.818)),
                                             ((0, 0.093, 0.074), (0.041, 0.084, 0.063),
                                              (rng.uniform(0.049, 0.087), 0.042, 0.039)),
                                             rng.choice(("steel", "graphite", "silver")), segments=10))
                fields += f"        Water {grid}\n        Wattage {grid * 36}\n        Environment 1.06\n"
                description = ("Wasserwand mit Becken und Auslass für eine Etage." if outlet else
                               "Unteres Becken mit Umwälzpumpe. Mittelstücke und Auslass darüber an derselben Wand setzen.")
            if outlet:
                parts += [Part(0, 1.945, 0.288, width, 0.110, 0.324, "graphite"),
                          Part(0, 1.891, 0.342, span, 0.027, 0.137, "silver"),
                          Part(0, 1.872, 0.315, span, 0.012, 0.084, "light")]
                if not basin:
                    description = "Oberer Auslass der Wasserwand. Bündig über Becken oder Mittelstück setzen."
            preview = parts + [Part(0, 1, 0.264, span, 2, 0.006, "screen")]
            for i in range(grid * 7):
                x = (i + 0.5) * span / (grid * 7) - span / 2
                preview.append(Part(x, 1, 0.270, 0.012, 1.73 if outlet and basin else 2, 0.004, "blue"))
            if inset:
                clear = f"{width:.2f}".replace(".", ",")
                description = f"Für {grid} Rasterfelder zwischen zwei Wänden. Außenbreite {clear} m. " + description
            pack.write(Item(f"waterfall-{key}-{level}", f"Wasserwand {series}{label} {grid} m",
                            description, grid, 1, 2, grid * (840 if basin else 365)),
                       parts, mounting="wall", fields=fields, wall_end=1 if basin else None,
                       children=face, preview=preview, collision_parts=parts, wall_width=width)


def surface_samples():
    surface = surfaces.Surface
    specifications = (
        surface("aula-terrazzo", "Aula Terrazzo", "Floor", (196, 189, 173), 5, 64),
        surface("aula-graphite", "Aula Graphitfliesen", "Floor", (59, 64, 65), 4, 37),
        surface("aula-oak", "Aula Eichenlamellen", "Interior", (152, 106, 66), 6, 33),
        surface("aula-mineral", "Aula Mineralputz", "Interior", (216, 208, 190), 4, 25),
        surface("aula-limestone", "Aula Kalkstein", "Floor", (185, 171, 146), 3, 43),
        surface("aula-smoked-oak", "Aula Räuchereiche", "Floor", (123, 87, 60), 4, 39),
        surface("aula-microcement", "Aula Mikrozement", "Floor", (125, 131, 135), 3, 34),
        surface("aula-felt", "Aula Akustikfilz", "Interior", (63, 91, 87), 4, 12),
        surface("aula-warm-panels", "Aula Steinpaneele", "Interior", (162, 152, 135), 3, 34),
        surface("aula-glass", "Aula Glasboden", "Floor", (125, 172, 181), 1, 155),
    )
    rng = Random(3234)
    for specification in specifications:
        size = 256
        pixels = []
        bump = []
        for y in range(size):
            for x in range(size):
                variation = rng.randrange(-specification.grain, specification.grain + 1)
                if specification.asset == "aula-glass":
                    edge = min(x, y, size - 1 - x, size - 1 - y)
                    variation += (-92, -57, 35, -18)[edge] if edge < 4 else round(9 * cos((x + y) * tau / size))
                if specification.asset == "aula-graphite":
                    variation -= 16 if x % 128 < 2 or y % 128 < 2 else 0
                if specification.asset == "aula-oak":
                    variation -= 62 if x % 32 < 4 else 0
                    variation += int(8 * sin(x * tau / 8 + 0.3 * sin(y * tau / 256)))
                if specification.asset in ("aula-limestone", "aula-warm-panels", "aula-microcement"):
                    variation += round(2.5 * sin((x + y) * tau / size) + 2 * cos(y * tau * 3 / size))
                if specification.asset == "aula-limestone" and (x % 128 < 2 or (y + (x // 128) * 64) % 128 < 2):
                    variation -= 11
                if specification.asset == "aula-warm-panels" and x % 128 < 2:
                    variation -= 15
                if specification.asset == "aula-smoked-oak":
                    variation += round(5 * sin(y * tau / 8 + 0.34 * sin(x * tau / size)))
                    if y % 32 == 0 or (x + (y // 32) * 48) % size == 0:
                        variation -= 20
                if specification.asset == "aula-felt" and x % 64 < 2:
                    variation -= 13
                pixels.append(surfaces.tint(specification.color, variation))
                spring = (x % 32) if specification.asset == "aula-oak" else 8
                bump.append((105 if spring == 3 else 151 if spring == 4 else 128, 128, 255))
        base = Image.new("RGB", (size, size))
        base.putdata(pixels)
        normal = Image.new("RGB", (size, size))
        normal.putdata(bump)
        if specification.asset == "aula-terrazzo":
            draw = ImageDraw.Draw(base)
            colors = ((154, 147, 132), (228, 223, 208), (129, 128, 122), (173, 156, 137))
            for _ in range(735):
                x, y = rng.randrange(size), rng.randrange(size)
                radius = rng.randint(1, 3)
                color = rng.choice(colors)
                for dx in (-size, 0, size):
                    for dy in (-size, 0, size):
                        ox, oy = x + dx, y + dy
                        if -radius < ox < size + radius and -radius < oy < size + radius:
                            draw.polygon(((ox - radius, oy), (ox, oy - radius), (ox + radius, oy + radius),
                                          (ox, oy + radius)), fill=color)
        finish = Image.new("RGBA", (size, size), (255, specification.gloss, specification.metal, 255))
        yield specification, base, normal, finish


def build(root):
    pack = Pack(root / "Furniture" / "realrack-aula")
    mesh.save_texture(pack.path / "aula-finishes.png", PALETTE)
    (pack.path / "materials.tyd").write_text(f'''Materials
{{
    {FINISH}
    {{
        Type Unity
        Textures {{ _MainTex "aula-finishes.png" }}
        Colors {{ _Color FFFFFFFF }}
        Floats {{ _Glossiness 0.24; _Metallic 0.08 }}
    }}
}}
''', encoding="utf-8")
    (pack.path / "meta.tyd").write_text(f'''Name "{BRAND}"
Description "Modulares Atrium für Software Inc. mit Empfang, Sicherheit, Lounge, Aufzügen, Treppen und Wasserwänden."
Author "{BRAND}"
''', encoding="utf-8")
    reception(pack)
    door(pack, security=True)
    speed_gate(pack)
    security_front(pack)
    tabletop_items(pack)
    lounge(pack)
    decorations(pack)
    gallery_collection(pack)
    directory_signs(pack)
    lighting(pack)
    climate(pack)
    glazings(pack)
    for width, depth in ((1, 1), (2, 1), (2, 2)):
        elevator(pack, width, depth)
        elevator(pack, width, depth, shaft=True)
    for turn in (0, 1, -1):
        stairs(pack, turn)
        if turn:
            stairs(pack, turn, core=True)
    railings_and_stairwell(pack)
    wall_logo(pack)
    waterfall_collection(pack)
    definitions = pack.path / "materials.tyd"
    if pack.texture_materials:
        shared = definitions.read_text(encoding="utf-8").rstrip()
        definitions.write_text(shared[:-1] + "".join(pack.texture_materials) + "}\n", encoding="utf-8")
    material_path = root / "Materials" / "realrack-aula"
    material_path.mkdir(parents=True, exist_ok=True)
    surfaces.write_materials(surface_samples(), destination=material_path, title=BRAND, author=BRAND,
                                description="Helle und dunkle Böden, Holz, Akustikfilz und Steinoberflächen für das Atrium.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    build(parser.parse_args().output)
