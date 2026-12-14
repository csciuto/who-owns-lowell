#!/usr/bin/env python3
"""Measure OpenStreetMap parking and cemeteries against MassGIS parcels in Lowell.

Needs: pip install osmium shapely pyproj
Run:   python3 parking_osm.py            (requests a fresh extract)
       python3 parking_osm.py lowell.osm.pbf   (re-use a downloaded extract)

1. Asks OpenStreetMap US's Slice service for an extract of everything mapped
   in a box around Lowell, as an .osm.pbf file.
2. Keeps areas tagged amenity=parking (lots and garages), dropping on-street
   and underground parking, and sorts them into surface lots and structures.
3. Downloads the city's and UMass's parcels from MassGIS in Massachusetts State
   Plane (EPSG:26986, meters) and measures how much parking falls inside them.
4. Keeps areas tagged landuse=cemetery or amenity=grave_yard, clips them to
   Lowell's city limits (MassGIS), and finds the parcel owners underneath.
   Large cemeteries within 500 m of the line are listed with 0 acres in Lowell.
"""
import json
import sys
import time
import urllib.parse
import urllib.request

import reproduce as r

SLICE = "https://slice.openstreetmap.us"
BBOX = (-71.385, 42.595, -71.255, 42.675)  # west, south, east, north
SQM_PER_ACRE = r.SQM_PER_ACRE
SKIP_PARKING = {"underground", "street_side", "lane", "on_street"}


def classify(tags):
    """'structure', 'surface' or None for an OSM area's tags."""
    if tags.get("amenity") != "parking" and tags.get("building") not in ("parking",):
        return None
    if tags.get("parking") in SKIP_PARKING:
        return None
    if tags.get("parking") == "multi-storey" or tags.get("building") not in (None, "no"):
        return "structure"
    return "surface"


def request_slice(bbox=BBOX, out="lowell.osm.pbf"):
    w, s, e, n = bbox
    body = {"RegionType": "geojson", "Name": "lowell",
            "RegionData": {"type": "Polygon",
                           "coordinates": [[[w, s], [w, n], [e, n], [e, s], [w, s]]]}}
    req = urllib.request.Request(SLICE + "/api/", data=json.dumps(body).encode(), method="POST")
    uuid = urllib.request.urlopen(req, timeout=90).read().decode().strip()
    while True:
        status = json.load(urllib.request.urlopen(f"{SLICE}/api/{uuid}", timeout=60))
        if status.get("Complete"):
            break
        time.sleep(5)
    urllib.request.urlretrieve(f"{SLICE}/files/{uuid}.osm.pbf", out)
    return out, status["Timestamp"], uuid


def is_cemetery(tags):
    return tags.get("landuse") == "cemetery" or tags.get("amenity") == "grave_yard"


def parking_areas(pbf):
    return osm_areas(pbf, classify)


def cemetery_areas(pbf):
    return osm_areas(pbf, lambda t: "cemetery" if is_cemetery(t) else None)


def osm_areas(pbf, kind_of):
    import numpy as np
    import osmium
    import shapely.wkb
    from pyproj import Transformer
    from shapely import transform as shp_transform
    fwd = Transformer.from_crs(4326, 26986, always_xy=True)
    fab = osmium.geom.WKBFactory()
    found = []

    class Handler(osmium.SimpleHandler):
        def area(self, a):
            tags = dict(a.tags)
            kind = kind_of(tags)
            if not kind:
                return
            try:
                g = shapely.wkb.loads(fab.create_multipolygon(a), hex=True)
            except Exception:  # broken geometry in OSM; skip it
                return
            g = shp_transform(g, lambda xy: np.column_stack(fwd.transform(xy[:, 0], xy[:, 1])))
            found.append({"kind": kind, "geom": g.buffer(0), "name": tags.get("name"),
                          "osm": ("way" if a.from_way() else "relation", a.orig_id())})

    Handler().apply_file(pbf, locations=True, idx="flex_mem")
    return found


def esri_polygon(geom):
    from shapely.geometry import LinearRing, Polygon
    from shapely.ops import unary_union
    outers, holes = [], []
    for ring in geom["rings"]:
        (holes if LinearRing(ring).is_ccw else outers).append(Polygon(ring))
    shapes = outers
    for h in holes:
        for i, p in enumerate(shapes):
            if p.contains(h.representative_point()):
                shapes[i] = p.difference(h)
                break
    return unary_union(shapes).buffer(0)


def parcels(where):
    """{LOC_ID: (shape, address)} in EPSG:26986, one per parcel."""
    out, offset = {}, 0
    while True:
        q = {"where": f"{r.LOWELL} AND {where}", "outFields": "LOC_ID,SITE_ADDR",
             "returnGeometry": "true", "outSR": "26986", "orderByFields": "OBJECTID",
             "resultOffset": offset, "resultRecordCount": 2000, "f": "json"}
        data = r.fetch(r.LAYER + "?" + urllib.parse.urlencode(q))
        for f in data["features"]:
            a = f["attributes"]
            if a["LOC_ID"] not in out and f.get("geometry"):
                out[a["LOC_ID"]] = (esri_polygon(f["geometry"]), " ".join((a["SITE_ADDR"] or "").split()))
        if not data.get("exceededTransferLimit"):
            return out
        offset += len(data["features"])


MUNI = ("https://services1.arcgis.com/hGdibHYSPO59RG1h/arcgis/rest/services/"
        "Massachusetts_Municipalities_Hosted/FeatureServer/0/query")


def lowell_boundary():
    """Lowell's city limits from MassGIS, in EPSG:26986."""
    q = {"where": "TOWN_ID=160", "outFields": "TOWN", "returnGeometry": "true",
         "outSR": "26986", "f": "json"}
    return esri_polygon(r.fetch(MUNI + "?" + urllib.parse.urlencode(q))["features"][0]["geometry"])


def owners_under(geom):
    """{owner: acres} of MassGIS parcels underneath a shape (EPSG:26986)."""
    from shapely.geometry import mapping
    x0, y0, x1, y1 = geom.bounds
    q = {"where": r.LOWELL, "geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope",
         "inSR": "26986", "spatialRel": "esriSpatialRelIntersects", "outFields": "LOC_ID,OWNER1",
         "returnGeometry": "true", "outSR": "26986", "f": "json"}
    seen, out = set(), {}
    for f in r.fetch(r.LAYER + "?" + urllib.parse.urlencode(q))["features"]:
        a = f["attributes"]
        if a["LOC_ID"] in seen or not f.get("geometry"):
            continue
        seen.add(a["LOC_ID"])
        acres = esri_polygon(f["geometry"]).intersection(geom).area / SQM_PER_ACRE
        if acres > 0.05:
            owner = (a["OWNER1"] or "(no owner record)").strip()
            out[owner] = out.get(owner, 0) + acres
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def cemeteries_in_lowell(pbf, boundary=None):
    boundary = boundary or lowell_boundary()
    out = []
    for c in cemetery_areas(pbf):
        inside = c["geom"].intersection(boundary)
        acres = inside.area / SQM_PER_ACRE
        if acres >= 0.25:
            out.append({"name": c["name"], "osm": c["osm"], "acres": round(acres, 1),
                        "outside_acres": round((c["geom"].area - inside.area) / SQM_PER_ACRE, 1),
                        "owners": {k: round(v, 1) for k, v in owners_under(inside).items()}})
        elif c["geom"].distance(boundary) < 500 and c["geom"].area / SQM_PER_ACRE > 10:
            out.append({"name": c["name"], "osm": c["osm"], "acres": 0.0,
                        "outside_acres": round(c["geom"].area / SQM_PER_ACRE, 1), "owners": {}})
    return sorted(out, key=lambda c: -c["acres"])


def measure(areas, owner_parcels):
    """Acres of structure and surface parking inside an owner's land.

    Structures win where a garage outline overlaps a lot outline, so no
    ground is counted twice.
    """
    from shapely.ops import unary_union
    structure = unary_union([a["geom"] for a in areas if a["kind"] == "structure"])
    surface = unary_union([a["geom"] for a in areas if a["kind"] == "surface"]).difference(structure)
    land = unary_union([g for g, _ in owner_parcels.values()])
    acres = lambda g: g.area / SQM_PER_ACRE
    by_parcel = sorted(({"loc": loc, "addr": addr, "parcel": round(acres(g), 1),
                         "surface": round(acres(g.intersection(surface)), 2),
                         "structure": round(acres(g.intersection(structure)), 2)}
                        for loc, (g, addr) in owner_parcels.items()),
                       key=lambda p: -(p["surface"] + p["structure"]))
    by_lot = []
    for a in areas:
        piece = a["geom"] if a["kind"] == "structure" else a["geom"].difference(structure)
        inside = land.intersection(piece)
        if inside.area / SQM_PER_ACRE >= 0.05:
            under = max(owner_parcels.items(), key=lambda kv: kv[1][0].intersection(inside).area)
            by_lot.append({"name": a["name"], "osm": a["osm"], "kind": a["kind"],
                           "acres": round(acres(inside), 2), "near": under[1][1],
                           "parcels": sum(1 for g, _ in owner_parcels.values() if g.intersection(inside).area > 25)})
    by_lot.sort(key=lambda l: -l["acres"])
    return {"land": acres(land), "structure": acres(land.intersection(structure)),
            "surface": acres(land.intersection(surface)), "by_parcel": by_parcel, "by_lot": by_lot}


def main():
    if len(sys.argv) > 1 and sys.argv[1].endswith(".pbf"):
        pbf, stamp, uuid = sys.argv[1], None, None
    else:
        pbf, stamp, uuid = request_slice()
    areas = parking_areas(pbf)
    out = {"osm_timestamp": stamp, "slice": uuid, "owners": {}, "structures": []}
    owners = {"City of Lowell": parcels(r.CITY), "UMass Lowell": parcels(r.UML)}
    for name, ps in owners.items():
        m = measure(areas, ps)
        top = [p for p in m.pop("by_parcel") if p["surface"] + p["structure"] >= 0.25][:8]
        lots = m.pop("by_lot")
        out["owners"][name] = {**{k: round(v, 1) for k, v in m.items()}, "top": top, "lots": lots}
        for a in areas:
            if a["kind"] != "structure":
                continue
            for loc, (g, addr) in ps.items():
                inside = a["geom"].intersection(g).area / SQM_PER_ACRE
                if inside > 0.05:
                    out["structures"].append({"owner": name, "name": a["name"], "osm": a["osm"],
                                              "loc": loc, "addr": addr, "acres": round(inside, 2)})
    out["cemeteries"] = cemeteries_in_lowell(pbf)
    json.dump(out, sys.stdout, indent=1)
    return out


if __name__ == "__main__":
    main()
