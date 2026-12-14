"""Prepare a local OSRM car-routing graph for Xiva from the OSM extract."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".routing"
SOURCE_NAME = "uzbekistan-261120.osm.pbf"
SOURCE_SHA256 = "60b5c598fac7b856009b938d618049037ee3c83d9fe93f5eebfea69ff3d70e22"
BUNDLED_PBF = ROOT / "routing" / "khiva-261120.osm.pbf"
BUNDLED_SHA256 = "f30de4c0a977f674b03bc7dbc1886065531d9af6f9f8873906f9ca4f43ff6623"
OSRM_IMAGE = "ghcr.io/project-osrm/osrm-backend:v6.0.0"
DATASET = CACHE / "khiva-261120-osrm-6.0.0"
# A buffer around the service area preserves detours and adjacent car roads.
BOUNDS = "60.30,41.32,60.45,41.45"


def verified(path, sha256):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == sha256


def docker(*arguments):
    subprocess.run(["docker", "run", "--rm", *arguments], cwd=ROOT, check=True)


def ready():
    return all((DATASET / filename).is_file() for filename in ("khiva.osrm.partition", "khiva.osrm.cell_metrics"))


def prepare(pbf=None):
    if ready():
        return
    CACHE.mkdir(exist_ok=True)
    source = pbf or BUNDLED_PBF
    if not verified(source, SOURCE_SHA256 if pbf else BUNDLED_SHA256):
        raise ValueError(f"The OSM input failed the SHA-256 check: {source.name}")

    with tempfile.TemporaryDirectory(dir=CACHE, prefix="prepare-") as working:
        output = Path(working) / "dataset"
        output.mkdir()
        volume = f"type=bind,source={output},target=/data"
        if pbf is None:
            shutil.copyfile(source, output / "khiva.osm.pbf")
        else:
            docker(
                "--mount", f"type=bind,source={source.resolve()},target=/source.osm.pbf,readonly",
                "--mount", volume, "python:3.12-slim-bookworm", "sh", "-ec",
                "apt-get update -qq && apt-get install -y -qq --no-install-recommends osmium-tool "
                f"&& osmium extract --bbox {BOUNDS} --strategy smart --option types=restriction "
                "--output /data/khiva.osm.pbf /source.osm.pbf",
            )
        for command, *arguments in (
            ("osrm-extract", "-p", "/opt/car.lua", "/data/khiva.osm.pbf"),
            ("osrm-partition", "/data/khiva.osrm"),
            ("osrm-customize", "/data/khiva.osrm"),
        ):
            docker("--mount", volume, OSRM_IMAGE, command, "--threads", "2", *arguments)
        try:
            output.rename(DATASET)
        except OSError:
            if not ready():
                raise
    print(f"Routing graph ready in {DATASET.relative_to(ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pbf", type=Path, help=f"Use the original Geofabrik {SOURCE_NAME} instead of the bundled Xiva extract.")
    prepare(parser.parse_args().pbf)
