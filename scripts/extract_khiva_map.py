"""Extract the small Xiva road layer from a Geofabrik Uzbekistan OSM PBF.

Install pyosmium (the `osmium` Python package) to regenerate the asset.
"""

import argparse
import json
from pathlib import Path

import osmium


SOUTH, WEST, NORTH, EAST = 41.353, 60.335, 41.406, 60.400
MAJOR = {"trunk", "primary", "secondary", "tertiary"}
LOCAL = {"residential", "unclassified", "living_street", "service", "pedestrian", "track", "footway"}
OUTPUT = Path(__file__).resolve().parents[1] / "mobile/assets/khiva_roads.json"


class Roads(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.roads = []

    def way(self, way):
        kind = way.tags.get("highway")
        if kind not in MAJOR | LOCAL:
            return
        vertices = [
            (round(node.lon, 6), round(node.lat, 6))
            for node in way.nodes if node.location.valid()
        ]
        if len(vertices) > 1 and any(
            WEST <= lng <= EAST and SOUTH <= lat <= NORTH for lng, lat in vertices
        ):
            self.roads.append({"id": way.id, "major": kind in MAJOR, "points": vertices})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path)
    parser.add_argument("--source", required=True, help="URL of the exact Geofabrik extract")
    args = parser.parse_args()
    roads = Roads()
    roads.apply_file(str(args.pbf), locations=True, idx="flex_mem")
    if not roads.roads:
        raise SystemExit("No Xiva road data found.")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps({
        "source": args.source,
        "attribution": "© OpenStreetMap contributors",
        "license": "https://opendatacommons.org/licenses/odbl/1-0/",
        "bounds": [WEST, SOUTH, EAST, NORTH],
        "roads": sorted(roads.roads, key=lambda road: road["id"]),
    }, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(roads.roads)} OSM road segments written to {OUTPUT.name}")


if __name__ == "__main__":
    main()
