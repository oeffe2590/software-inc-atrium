#!/usr/bin/env python3
"""Check style slots against the actual UVs and tint masks in the installed assets."""

import argparse
from collections import Counter
from functools import lru_cache
from pathlib import Path
import re

from PIL import Image


@lru_cache(maxsize=None)
def get_palette(root, definition):
    assert "Type Standard" in definition
    swatches = []
    for field in ("Texture", "ExtraMap"):
        name = re.search(rf'{field} "([^"]+)"', definition)[1]
        with Image.open(root / name) as image:
            assert image.size in ((512, 128), (256, 256)), name
            swatches.append(image.convert("RGB"))
    assert swatches[0].size == swatches[1].size
    return swatches


def used_channels(path, materials, text):
    used = set()
    for block in re.findall(r"^        \{\n(.*?)^        \}", text, re.S | re.M):
        material = re.search(r'Material "(RealRack\w*Tint\w*)"', block)
        if not material:
            continue
        base, mask = get_palette(path.parent, materials[material[1]])
        mesh = (path.parent / re.search(r'File "([^"]+)"', block)[1]).read_text()
        uv = re.findall(r"^vt ([\d.]+) ([\d.]+)$", mesh, re.M)
        indices = set(re.findall(r"^f \d+/(\d+)/", mesh, re.M))
        assert indices, path
        if path.stem in ("walkway-marking", "crossing-marking"):
            assert len(uv) == 4 and base.size == (256, 256)
            for color, extra in zip(getattr(base, "get_flattened_data", base.getdata)(), getattr(mask, "get_flattened_data", mask.getdata)(), strict=True):
                if extra[2]:
                    assert color.count(0) == 2, color
                    used.add(color.index(max(color)))
            continue
        assert base.size == (512, 128)
        for index in indices:
            u, v = map(float, uv[int(index) - 1])
            pixel = (int(u * base.width), int((1 - v) * base.height))
            editable = mask.getpixel(pixel)[2]
            assert editable in (0, 255), path
            if "LampScript {" in text and path.parent.name == "realrack-leitstelle":
                assert (mask.getpixel(pixel)[1] == 255) == (base.getpixel(pixel) == (173, 189, 202)), path
            if editable:
                slots = [slot for slot, value in enumerate(base.getpixel(pixel)) if value]
                assert len(slots) == 1, (path, pixel)
                used.update(slots)
    return used


def check(root, expected=126):
    materials = dict(re.findall(r"^    (RealRack\w*Tint\w*) \{(.*?)^    \}",
                                (root / "materials.tyd").read_text(), re.M | re.S))
    counts = Counter()
    clear_glass = set()
    uncolored = {"atrium-glass-wall", "atrium-partition-corner", "atrium-partition-1",
                 "atrium-partition-2"} if root.name == "realrack-aula" else set()
    for path in sorted(root.glob("*.tyd")):
        text = path.read_text()
        if not text.startswith(("Furniture\n", "RoomSegment\n")):
            continue
        defaults = []
        for slot, key in enumerate(("Primary", "Secondary", "Tertiary")):
            if f"Color{key}Enabled True" in text:
                assert len(defaults) == slot and re.search(rf'{key}ColorName "[^"]+"', text), path
                defaults.append(re.search(rf'Color{key}Default "([A-F0-9]{{6}})"', text)[1])
            else:
                assert f"Color{key}Enabled False" in text, path
        if path.stem in uncolored:
            assert not defaults and "AltStyles [ ]" in text, path
            assert re.findall(r' Material "([^"]+)"', text) == ["Glass"], path
            assert not used_channels(path, materials, text), path
            clear_glass.add(path.stem)
            continue
        styles = re.search(r"AltStyles \[\n(.*?)^        \]", text, re.S | re.M)[1]
        choices = [tuple(re.findall(r'"([A-F0-9]{6})"', row)) for row in styles.splitlines()]
        assert len(choices) == 4 and len(set(choices + [tuple(defaults)])) == 5, path
        assert len(defaults) >= 2 and all(len(row) == len(defaults) for row in choices), path
        slots = used_channels(path, materials, text)
        assert slots == set(range(len(defaults))), (path, slots, defaults)
        if path.stem.startswith("stair-"):
            assert len(defaults) == 3, path
        if path.stem.startswith("railing-"):
            assert len(defaults) == 2, path
        counts[len(defaults)] += 1
    assert clear_glass == uncolored
    assert sum(counts.values()) == expected, (root, counts)
    print(f"{root.name}  {sum(counts.values())} färbbare Objekte, je vier Farbvarianten. Objekte je Farbanzahl {dict(counts)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    check(args.root / "Furniture" / "realrack-aula")
    if args.all:
        for folder, count in (("realrack", 5), ("realrack-technik", 14), ("realrack-leitstelle", 33),
                              ("realrack-betrieb", 9), ("realrack-garage", 7), ("realrack-compact-garage", 2)):
            check(args.root / "Furniture" / folder, count)
        for folder, count in (("realrack-keller", 9), ("realrack-wege", 2)):
            root = args.root / "Materials" / folder
            specs = (root / "materials.tyd").read_text()
            variants = re.findall(r"^RealRack\w+Farbwahl\n\{(.*?)^\}", specs, re.S | re.M)
            assert len(variants) == count, root
            for variant in variants:
                assert "SecondaryColorEnabled True" in variant
                assert len(re.findall(r'"#[0-9A-F]{6}"', variant)) == 8
                with Image.open(root / re.search(r'Base "([^"]+)"', variant)[1]) as image:
                    red, green, blue = image.getextrema()
                    assert red[0] == green[0] == 0 and min(red[1], green[1]) > 120 and blue == (0, 0)
            print(f"{folder}  {count} zweifarbige Oberflächen")
