"""Extraction locale des bornes et limites administratives de Belgique."""
import subprocess
import tempfile
from pathlib import Path

import osmium
from shapely import Point, STRtree, from_wkb, prepare


class Belgique(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.factory = osmium.geom.WKBFactory()
        self.regions = {}
        self.communes = []
        self.sites = []

    def node(self, n):
        if n.tags.get("amenity") == "charging_station":
            self.sites.append(dict(type="node", id=n.id, tags=dict(n.tags), lon=n.location.lon, lat=n.location.lat))

    def way(self, w):
        if w.tags.get("amenity") == "charging_station":
            coords = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
            if coords:
                x, y = zip(*coords)
                self.sites.append(dict(type="way", id=w.id, tags=dict(w.tags),
                                       lon=(min(x)+max(x))/2, lat=(min(y)+max(y))/2))

    def area(self, a):
        if a.from_way() or a.tags.get("boundary") != "administrative":
            return
        level = a.tags.get("admin_level")
        if level not in ("4", "8"):
            return
        geom = from_wkb(self.factory.create_multipolygon(a))
        if level == "4":
            prepare(geom)
            self.regions[a.tags.get("ISO3166-2")] = geom
        else:
            self.communes.append((geom, dict(a.tags)))

    def features(self, regions, convert):
        print("Limites régionales disponibles", list(self.regions), "communes", len(self.communes))
        if not regions.keys() <= self.regions.keys() or len(self.communes) < 500:
            raise ValueError("Limites administratives incomplètes")
        tree = STRtree([g for g, _ in self.communes])
        for site in self.sites:
            point = Point(site["lon"], site["lat"])
            for code, region in regions.items():
                if self.regions[code].covers(point):
                    matches = tree.query(point, predicate="intersects")
                    tags = self.communes[matches[0]][1] if len(matches) else {}
                    lang = "name:nl" if code == "BE-VLG" else "name:fr"
                    yield convert(site, region, tags.get(lang) or tags.get("name", ""))
                    break


def collect(regions, convert):
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "belgium.osm.pbf"
        subset = Path(tmp) / "subset.osm.pbf"
        subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "300", "-o", raw,
                        "https://download.geofabrik.de/europe/belgium-latest.osm.pbf"], check=True)
        subprocess.run(["osmium", "tags-filter", raw, "nw/amenity=charging_station",
                        "r/admin_level=4,8", "-o", subset], check=True)
        reader = Belgique()
        reader.apply_file(str(subset), locations=True, idx="flex_mem")
        return list(reader.features(regions, convert))
