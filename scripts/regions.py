"""The body regions used to split the web fonts. Every object is in exactly one region."""

from __future__ import annotations

import re

ORDER = ("skull", "spine", "thorax", "upper-limb", "lower-limb", "organs")
SKULL = {"skull", "mandible", "frontal", "parietal", "occipital", "temporal", "sphenoid", "ethmoid", "nasal", "maxilla", "zygomatic",
         "lacrimal", "palatine", "vomer", "hyoid"}
THORAX = {"sternum", "rib"}
LOWER = re.compile(r"pelvis|femur|patella|tibia|fibula|talus|calcaneus|navicular|cuboid|cuneiform|metatarsal|toe_")
SPINE = re.compile(r"^(c[1-7](_atlas|_axis)?|t\d+|l[1-5]|vertebra|sacrum|coccyx)$")


def region_of(item: dict) -> str:
    name = item["id"].split(":", 1)[1]
    if item["category"] != "bone":
        return "organs"
    if name in SKULL:
        return "skull"
    if SPINE.match(name):
        return "spine"
    if name in THORAX or re.search(r"(^|_)rib_\d+$", name):
        return "thorax"
    return "lower-limb" if LOWER.search(name) else "upper-limb"


def region_table(items: list[dict]) -> dict[str, list[str]]:
    table: dict[str, list[str]] = {region: [] for region in ORDER}
    for item in items:
        table[region_of(item)].append(item["id"])
    return table
