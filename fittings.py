"""Helpers for generating Atrium fittings."""

from dataclasses import dataclass, replace
from math import cos, sin, tau

from geometry import Part, cross, unit


MATERIAL = "RealRackControlFinish"


@dataclass(frozen=True)
class Furniture:
    asset: str
    object_name: str
    title: str
    summary: str
    description: str
    base: str
    width: float
    height: float
    depth: float
    price: int
    year: int


@dataclass(frozen=True)
class RoundedMesh:
    center: tuple[float, float, float]
    profile: tuple[tuple[float, float, float], ...]
    color: str
    along_z: bool = False
    segments: int = 24

    def faces(self):
        cx, cy, cz = self.center

        def ring(position, radius_x, radius_z, index):
            angle = tau * index / self.segments
            x = radius_x * cos(angle)
            side = radius_z * sin(angle)
            if self.along_z:
                return cx + x, cy - side, cz + position
            return cx + x, cy + position, cz + side

        first, last = self.profile[0], self.profile[-1]
        for index in range(self.segments):
            after = index + 1
            yield (ring(first[0], 0, 0, index), ring(*first, index), ring(*first, after)), (
                (0, 0, -1) if self.along_z else (0, -1, 0)
            )
            yield (ring(last[0], 0, 0, index), ring(*last, after), ring(*last, index)), (
                (0, 0, 1) if self.along_z else (0, 1, 0)
            )
            for lower, upper in zip(self.profile, self.profile[1:]):
                points = (ring(*lower, index), ring(*upper, index), ring(*upper, after), ring(*lower, after))
                a, b, c, _ = points
                first_edge = tuple(end - start for start, end in zip(a, b))
                second_edge = tuple(end - start for start, end in zip(a, c))
                yield points, unit(cross(first_edge, second_edge))


@dataclass(frozen=True)
class RotatedPart:
    part: Part
    angle: float
    offset_z: float

    @property
    def color(self):
        return self.part.color

    def faces(self):
        cosine, sine = cos(self.angle), sin(self.angle)
        for points, (nx, ny, nz) in self.part.faces():
            vertices = tuple((x * cosine + z * sine, y, -x * sine + z * cosine + self.offset_z)
                             for x, y, z in points)
            yield vertices, (nx * cosine + nz * sine, ny, -nx * sine + nz * cosine)


def round_shell(center, color, profile, along_z=False, segments=24):
    rings = tuple((position, radius, radius) for position, radius in profile)
    return RoundedMesh(center, rings, color, along_z, segments)


DESK = Furniture("command-desk", "RealRackCommandDesk", "Leitstellentisch", "Für IT-Station und Bürostuhl",
                 "Arbeitsplatz mit Kabelführung für eine IT-Station und einen Bürostuhl.",
                 "Desk", 2.0, 0.64, 1.0, 820, 1995)


SURVEILLANCE = Furniture("surveillance-console", "RealRackSurveillanceConsole", "Überwachungspult", "Für bis zu vier Kameras",
                        "Ein Wachmitarbeiter kann an diesem Pult bis zu vier Kameras desselben Gebäudes überwachen.",
                        "Surveillance Desk", 2.0, 1.49, 2.0, 4600, 2002)


CAMERAS = (
    Furniture("bullet-camera", "RealRackBulletCamera", "Wandkamera", "Kamera für die Leitstelle",
              "Kamera mit auskragendem Gehäuse. Ein Überwachungspult im selben Gebäude nimmt das Kamerabild auf.",
              "Security camera", 0.24, 0.26, 0.47, 480, 1996),
    Furniture("dome-camera", "RealRackDomeCamera", "Domekamera", "Kompakte Wandkamera",
              "Kompakte Kamera für Korridore und Türen. Ein Überwachungspult im selben Gebäude nimmt das Kamerabild auf.",
              "Security camera", 0.30, 0.29, 0.33, 580, 2004),
    Furniture("ceiling-camera", "RealRackCeilingCamera", "Deckenkamera", "Flache Domekamera an der Decke",
              "Kamera für die Deckenmontage. Beim Bau auf den gewünschten Blickbereich ausrichten. "
              "Ein Überwachungspult im selben Gebäude nimmt das Kamerabild auf.",
              "Security camera", 0.34, 0.24, 0.34, 660, 2006),
)


CEILING_CAMERA = CAMERAS[-1]


def desk_model(width, depth):
    parts = [
        Part(0, 0.60, -0.014, width, 0.08, depth - 0.028, "graphite"),
        Part(0, 0.604, depth / 2 - 0.013, width, 0.049, 0.026, "silver"),
        Part(0, 0.49, -depth * 0.36, width * 0.86, 0.14, 0.082, "black"),
        Part(0, 0.51, -depth * 0.413, width * 0.77, 0.019, 0.022, "blue"),
    ]
    for side in (-1, 1):
        x = side * width * 0.415
        parts.extend((Part(x, 0.296, -depth * 0.12, 0.108, 0.58, depth * 0.51, "steel"),
                      Part(x, 0.033, 0, 0.165, 0.066, depth * 0.85, "shadow")))
    return parts


def chair_model():
    base_z = -0.082
    parts = [
        round_shell((0, 0, base_z), "steel", ((0.036, 0.053), (0.094, 0.053), (0.126, 0.037)), segments=18),
        round_shell((0, 0, base_z), "shadow", ((0.122, 0.034), (0.283, 0.034), (0.306, 0.055)), segments=18),
        round_shell((0, 0, base_z), "silver", ((0.262, 0.022), (0.326, 0.022)), segments=18),
        Part(0, 0.326, -0.074, 0.32, 0.053, 0.30, "black"),
        RoundedMesh((0, 0, -0.059), ((0.349, 0.205, 0.183), (0.363, 0.227, 0.211),
                                     (0.393, 0.229, 0.211), (0.411, 0.204, 0.189)), "graphite", segments=28),
        Part(0, 0.487, -0.260, 0.100, 0.226, 0.054, "steel"),
        RoundedMesh((0, 0.755, 0), ((-0.318, 0.177, 0.243), (-0.300, 0.218, 0.260),
                                    (-0.277, 0.218, 0.260), (-0.258, 0.196, 0.245)), "steel", True, 28),
        RoundedMesh((0, 0.757, 0), ((-0.256, 0.185, 0.222), (-0.241, 0.178, 0.218)),
                    "shadow", True, 28),
        Part(0, 0.574, -0.237, 0.224, 0.016, 0.011, "mint"),
        Part(0, 0.976, -0.249, 0.177, 0.019, 0.018, "graphite"),
    ]
    for row in range(13):
        offset = (row - 6) / 7
        parts.append(Part(0, 0.755 + offset * 0.194, -0.234,
                          0.34 * (1 - offset * offset) ** 0.5, 0.005, 0.007, "graphite"))
    for side in (-1, 1):
        parts.extend((
            Part(side * 0.216, 0.465, -0.091, 0.031, 0.143, 0.042, "steel"),
            Part(side * 0.218, 0.545, -0.047, 0.054, 0.031, 0.187, "black"),
            Part(side * 0.218, 0.555, -0.041, 0.043, 0.018, 0.175, "graphite"),
        ))
    for index in range(5):
        angle = tau * index / 5
        parts.extend((
            RotatedPart(Part(0, 0.075, 0.121, 0.042, 0.032, 0.189, "steel"), angle, base_z),
            RotatedPart(Part(0, 0.052, 0.207, 0.039, 0.048, 0.043, "graphite"), angle, base_z),
            RotatedPart(Part(0, 0.024, 0.215, 0.054, 0.047, 0.049, "black"), angle, base_z),
        ))
    return parts


def surveillance_model():
    parts = [Part(0, 0.008, 0, SURVEILLANCE.width, 0.016, SURVEILLANCE.depth, "shadow")]
    parts.extend(desk_model(SURVEILLANCE.width, DESK.depth))
    parts.extend((
        Part(0, 1.04, -0.215, 1.48, 0.86, 0.17, "graphite"),
        Part(0, 1.472, -0.155, 1.56, 0.036, 0.34, "steel"),
        Part(0, 0.684, 0.14, 0.54, 0.077, 0.24, "black"),
        Part(0, 0.725, 0.14, 0.30, 0.018, 0.041, "blue"),
        # The fixed operator seat matches the inherited use point.
        Part(0, 0.031, 0.64, 0.65, 0.062, 0.61, "shadow"),
        Part(0, 0.218, 0.64, 0.083, 0.43, 0.083, "silver"),
        Part(0, 0.425, 0.64, 0.48, 0.093, 0.43, "graphite"),
        Part(0, 0.635, 0.855, 0.47, 0.405, 0.080, "steel"),
    ))
    for side in (-1, 1):
        parts.append(Part(side * 0.233, 0.518, 0.671, 0.051, 0.176, 0.27, "black"))
    screen_panels = []
    for index, (x, y) in enumerate(((-0.355, 1.245), (0.355, 1.245), (-0.355, 0.897), (0.355, 0.897)), 1):
        parts.append(Part(x, y, -0.116, 0.666, 0.321, 0.043, "black"))
        parts.append(Part(x + 0.267, y - 0.147, -0.087, 0.020, 0.011, 0.009, "mint"))
        screen_panels.append((x, y, -0.090))
    return parts, screen_panels


def camera_model(asset):
    if asset == CAMERAS[0]:
        parts = [
            round_shell((0, 1.73, 0), "graphite", ((0.080, 0.104), (0.105, 0.104), (0.121, 0.083)), True),
            round_shell((0, 1.73, 0), "silver", ((0.121, 0.032), (0.143, 0.042), (0.224, 0.038)), True),
            Part(0, 1.762, 0.235, 0.067, 0.114, 0.070, "steel"),
            RoundedMesh((0, 1.809, 0), ((0.205, 0.061, 0.047), (0.234, 0.101, 0.069),
                                        (0.466, 0.101, 0.069), (0.493, 0.092, 0.064)), "light", True),
            RoundedMesh((0, 1.809, 0), ((0.495, 0.087, 0.061), (0.507, 0.087, 0.061),
                                        (0.522, 0.073, 0.054)), "black", True),
            Part(0, 1.873, 0.470, 0.165, 0.018, 0.140, "silver"),
        ]
        lens_y, lens_z, lens_radius = 1.809, 0.524, 0.036
    else:
        is_ceiling = asset == CEILING_CAMERA
        z = 0 if is_ceiling else 0.268
        y = 1.966 if is_ceiling else 1.863
        if is_ceiling:
            parts = [round_shell((0, y, z), "graphite", ((0.016, 0.160), (0.033, 0.167)), segments=32)]
        else:
            parts = [
                Part(0, 1.795, 0.099, 0.245, 0.164, 0.039, "graphite"),
                Part(0, 1.86, 0.190, 0.210, 0.048, 0.184, "silver"),
                Part(0, 1.83, 0.254, 0.136, 0.085, 0.096, "steel"),
            ]
        radius = 0.162 if is_ceiling else 0.144
        parts.extend((
            round_shell((0, y, z), "light", ((-0.037, radius * 0.83), (-0.023, radius),
                                                     (0.009, radius), (0.018, radius * 0.88)), segments=32),
            round_shell((0, y, z), "steel", ((-0.054, radius * 0.82), (-0.038, radius * 0.89)), segments=32),
            round_shell((0, y, z), "black", ((-0.158, radius * 0.18), (-0.145, radius * 0.49),
                                             (-0.114, radius * 0.70), (-0.082, radius * 0.79),
                                             (-0.053, radius * 0.83)), segments=32),
            round_shell((0, y, z), "graphite", ((-0.115, radius * 0.66), (-0.103, radius * 0.75)), segments=32),
        ))
        lens_y, lens_z, lens_radius = y - 0.106, z + radius * 0.77, 0.032
        for index in range(4):
            angle = tau * (index + 0.5) / 4
            offset_x, offset_z = radius * 0.88 * cos(angle), radius * 0.88 * sin(angle)
            parts.append(round_shell((offset_x, y, z + offset_z), "steel",
                                     ((-0.031, 0.010), (-0.022, 0.010)), segments=8))
    parts.extend((
        round_shell((0, lens_y, lens_z), "steel", ((0, lens_radius * 1.24), (0.016, lens_radius * 1.18)), True),
        round_shell((0, lens_y, lens_z), "black", ((0.017, lens_radius), (0.024, lens_radius)), True),
        round_shell((0, lens_y, lens_z), "screen", ((0.025, lens_radius * 0.75), (0.030, lens_radius * 0.52),
                                                     (0.032, lens_radius * 0.24)), True),
        Part(lens_radius * 0.17, lens_y + lens_radius * 0.24, lens_z + 0.032,
             lens_radius * 0.25, lens_radius * 0.13, 0.002, "blue"),
        Part(lens_radius * 1.47, lens_y - lens_radius * 0.32, lens_z + 0.011, 0.009, 0.006, 0.004, "mint"),
    ))
    return parts


def rectangle(width, z_min, z_max):
    return " ".join(f"[ {x:.3f}; {z:.3f} ]"
                    for x, z in ((-width / 2, z_min), (width / 2, z_min), (width / 2, z_max), (-width / 2, z_max)))


def model_record(asset, name="Body", position=(0, 0, 0), scale=(1, 1, 1), parent="", material=MATERIAL):
    position = "; ".join(f"{coordinate:.4f}" for coordinate in position)
    scale = "; ".join(f"{dimension:.4f}" for dimension in scale)
    parent_field = f'            TransformParent "{parent}"\n' if parent else ""
    return f'''        {{
            ComponentName "{name}"
            File "{asset}.obj"
{parent_field}            Position [ {position} ]
            Rotation [ 0; 0; 0 ]
            Scale [ {scale} ]
            Material "{material}"
            Tag "Highlight"
            Shadows True
        }}
'''


def fixture_bounds(parts):
    vertices = [point for part in parts for points, _ in part.faces() for point in points]
    limits = tuple((min(values), max(values)) for values in zip(*vertices))
    center = tuple((minimum + maximum) / 2 for minimum, maximum in limits)
    size = tuple(maximum - minimum + 0.030 for minimum, maximum in limits)
    return center, size
