"""Functional build filters for Atrium furniture."""

GROUPS = {
    'Klima': ('air-', 'convector', 'cooling-', 'heat-', 'heating-', 'floor-grille', 'wall-grille', 'facade-louver', 'precision-cooler'),
    'Sicherheit': ('access-', 'security-', 'bullet-camera', 'dome-camera', 'ceiling-camera', 'plant-fire-alarm', 'reception-security'),
    'Empfang': ('counter-', 'reception-desk', 'reception-chair'),
    'Lounge': ('sofa-', 'gallery-bench', 'lounge-'),
    'Licht': ('ceiling-led', 'ceiling-panel-', 'ceiling-spot-', 'wall-led', 'step-led', 'table-lamp', 'exit-light'),
    'Pflanzen': ('plant-canopy', 'plant-fern', 'plant-green-wall', 'plant-table', 'planter-', 'indoor-tree', 'tall-plant'),
    'Kunst': ('painting-', 'sculpture-', 'atrium-sculpture', 'wall-art-', 'wall-logo'),
    'Wegweiser': ('directory-', 'floor-sign-', 'visitor-sign', 'server-room-sign'),
    'Wasserwände': ('waterfall-',),
    'Galerie': ('handrail', 'landing-tile', 'railing-'),
    'Fenster': ('atrium-partition-',),
    'Treppen': ('stair-',),
}


def function_group(slug, brand="Atrium"):
    if slug.startswith("elevator-"):
        return brand + (" Schächte" if slug.endswith("-shaft") else " Aufzüge")
    matches = [group for group, prefixes in GROUPS.items() if slug.startswith(prefixes)]
    if len(matches) != 1:
        raise ValueError(f"Expected one {brand} filter for {slug}, got {matches}")
    return f"{brand} {matches[0]}"
