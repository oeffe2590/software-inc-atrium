"""Helpers for generating Atrium finishes."""

FINISH_OPTIONS = {
    "graphite": ("Rahmen", "272C31", "ECE9DF", "1D3844", "3D4D42"),
    "steel": ("Profile", "B88B56", "677985", "77B9B8", "AD9D7A"),
    "silver": ("Beschläge", "E7C994", "363D47", "D6EFEB", "EEE5D2"),
    "ivory": ("Fläche", "D5C7B5", "CEDADE", "C4DBDC", "E6DABD"),
    "oak": ("Holz", "764A36", "CCAE82", "986A49", "B6986B"),
    "teal": ("Akzent", "943F36", "536C87", "278787", "809868"),
    "light": ("Lichtleiste", "FFE2AB", "E7F5FF", "ABFFF7", "FFF2CB"),
    "blue": ("Akzent", "E4A965", "396594", "6BE0CA", "98B77A"),
    "mint": ("Akzent", "E4A965", "396594", "6BE0CA", "98B77A"),
    "copper": ("Metall", "C89B62", "74869C", "83D4D3", "D6BA88"),
    "asphalt": ("Belag", "383738", "576570", "27414A", "434E47"),
    "paint": ("Markierung", "FAE5C0", "FAFEFF", "D4FBFB", "FDF5CE"),
    "ev-paint": ("Markierung", "E8BF90", "91D9FD", "78FCEB", "BDE595"),
    "black": ("Details", "42362D", "38404A", "112937", "262D27"),
    "coral": ("Gefäß", "99594B", "B7D1DB", "548786", "C69B64"),
    "screen": ("Rückwand", "314047", "708F9C", "194753", "40554A"),
}


def finish_fields(slug, channels, palette):
    names = {color: FINISH_OPTIONS[color][0] for color in channels}
    if "vent" in palette:
        names.update(graphite="Gehäuse", light="Verkleidung", silver="Metall")
    if slug.startswith("stair-"):
        names.update(graphite="Tragwerk", oak="Stufen", light="Stufenkanten")
    elif slug.startswith("railing-"):
        names.update(graphite="Handlauf", steel="Sockel")
    elif slug.startswith(("sofa-", "lounge-chair")):
        names.update(graphite="Gestell", teal="Polster")
    elif slug.startswith(("counter-", "reception-")):
        names.update(oak="Lamellen", ivory="Platte")
    elif slug.startswith(("plant-", "planter-", "indoor-tree", "tall-plant")) and "steel" in channels:
        names.update(graphite="Gefäß", ivory="Gefäß", steel="Fuß")
    elif slug == "full-glass-wall":
        names.update(graphite="Deckenprofil", steel="Bodenprofil")
    elif slug in ("glass-wall", "window-corner"):
        names.update(steel="Bodenprofil")
    elif slug in ("compact-bay", "compact-ev-bay", "lane-arrow"):
        names.update(steel="Pfeilspitze" if slug == "lane-arrow" else "Akzent")
    elif slug.endswith("-marking"):
        names.update(asphalt="Belag", steel="Rand")
    lines = []
    for index, key in enumerate(("Primary", "Secondary", "Tertiary")):
        enabled = index < len(channels)
        lines.append(f"        Color{key}Enabled {enabled}\n")
        if enabled:
            color = channels[index]
            default = bytes(palette[color]).hex().upper()
            lines.append(f'        {key}ColorName "{names[color]}"\n        Color{key}Default "{default}"\n')
    if not channels:
        return "".join(lines) + "        AltStyles [ ]\n"
    lines.append("        AltStyles [\n")
    for scheme in range(1, 5):
        values = "; ".join(f'"{FINISH_OPTIONS[color][scheme]}"' for color in channels)
        lines.append(f"            [ {values} ]\n")
    lines.append("        ]\n")
    return "".join(lines)


def save_finish(path, channels, palette, save_texture, prefix):
    suffix = "-".join(channels)
    material = prefix + "Tint" + "".join(color.title().replace("-", "") for color in channels)
    base, extra = {}, {}
    for color, rgb in palette.items():
        channel = "oak" if color == "oak-dark" and "oak" in channels else color
        amount = 175 if color == "oak-dark" else 255
        editable = channel in channels
        base[color] = tuple(amount if slot == channels.index(channel) else 0 for slot in range(3)) if editable else rgb
        # The Standard shader reads smoothness, emission and the tint mask from RGB.
        extra[color] = (105 if color in ("steel", "silver") else 58, 0, 255 if editable else 0)
    for name, swatches in (("tint", base), ("mask", extra)):
        save_texture(path / f"{name}-{suffix}.png", swatches)
    definition = (f'    {material} {{\n        Type Standard\n        Texture "tint-{suffix}.png"\n'
                  f'        ExtraMap "mask-{suffix}.png"\n    }}\n')
    return material, definition
