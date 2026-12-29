"""Helpers for generating Atrium surfaces."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Surface:
    asset: str
    title: str
    category: str
    color: tuple[int, int, int]
    grain: int
    gloss: int
    metal: int = 0


def tint(color, delta):
    return tuple(max(1, min(255, component + delta)) for component in color)


def write_materials(samples, destination, title,
                    description="Böden und Wandoberflächen für Tiefgarage, Technikräume und Sicherheitsschleusen.",
                    author="RealRack"):
    sections = []
    for surface, colors, normal, finish in samples:
        for label, texture in (("base", colors), ("bump", normal), ("extra", finish)):
            texture.save(destination / f"{surface.asset}-{label}.png")
        kind = '    FloorType "Concrete"\n' if surface.category == "Floor" else "    Skirting False\n"
        german_characters = str.maketrans({"ß": "ss", "ä": "ae", "ö": "oe", "ü": "ue",
                                          "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"})
        material_id = "RealRack" + surface.title.replace(" ", "").replace("-", "").translate(german_characters)
        sections.append(f'''{material_id}
{{
    Category {surface.category}
    Base "{surface.asset}-base.png"
    Bump "{surface.asset}-bump.png"
    Extra "{surface.asset}-extra.png"
    SecondaryColorEnabled False
{kind}}}
''')
    (destination / "materials.tyd").write_text("\n".join(sections), encoding="utf-8")
    (destination / "meta.tyd").write_text(f'''Name "{title}"
Description "{description}"
Author "{author}"
''', encoding="utf-8")
