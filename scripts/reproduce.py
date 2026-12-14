#!/usr/bin/env python3
"""Reproduce "Who owns Lowell" straight from MassGIS.

Standard library only. Run:  python3 reproduce.py
It asks MassGIS's public parcel layer (which the author does not control) for
each owner group's parcels, counts each lot once even when it carries several
tax records, converts Web Mercator square meters to acres, and prints the
results. `python3 reproduce.py --json` prints everything as JSON instead.
Parking and cemeteries are measured separately, from OpenStreetMap, by parking_osm.py.
"""
import json
import math
import sys
import time
import urllib.parse
import urllib.request

LAYER = ("https://services1.arcgis.com/hGdibHYSPO59RG1h/arcgis/rest/services/"
         "Massachusetts_Property_Tax_Parcels/FeatureServer/0/query")
LOWELL = "TOWN_ID=160"

# The layer is stored in Web Mercator (EPSG:3857). Its Shape__Area field is the
# area of the polygon as drawn on that flat map, which overstates ground area
# by 1/cos^2(latitude). Lowell's parcels sit between 42.61 and 42.67 N; 42.643
# is their area-weighted centre, and using one latitude for the whole city
# moves results < 0.15%.
LAT = 42.643
SQM_PER_ACRE = 4046.8564224
ACRES_PER_SQ_MI = 640
MERC_SQM_TO_ACRES = math.cos(math.radians(LAT)) ** 2 / SQM_PER_ACRE

DCR_CODES = "('9100','9200','920C','910R')"
STATE_ED_CODES = "('917C','9270','9170','927C')"
GROUPS = [
    ("City of Lowell", "OWNER1='CITY OF LOWELL'"),
    ("State parks (DCR)",
     f"((OWNER1 LIKE 'COMMONWEALTH OF%' AND USE_CODE IN {DCR_CODES})"
     " OR OWNER1 LIKE 'DEPARTMENT OF CONSERVATION AND REC%')"),
    ("UMass Lowell / MCC land titled to the Commonwealth",
     f"(OWNER1 LIKE 'COMMONWEALTH OF%' AND USE_CODE IN {STATE_ED_CODES})"),
    ("UMass Building Authority / Foundation",
     "(OWNER1 LIKE 'UNIV% OF MASS%' OR OWNER1 LIKE '%UMASS%')"),
    ("Archdiocese of Boston", "OWNER1 LIKE 'ROMAN CATHOLIC ARCH%'"),
    ("Lowell Cemetery", "OWNER1 LIKE 'LOWELL CEMETERY PROP%'"),
    ("National Grid (Mass Electric + New England Power)",
     "(OWNER1 LIKE 'MASS ELECTRIC%' OR OWNER1 LIKE 'MASSACHUSETTS ELECTRIC%'"
     " OR OWNER1 LIKE 'NEW ENGLAND POWER%')"),
    ("Mt. Pleasant Golf Club", "OWNER1='MT PLEASANT GOLF CLUB'"),
    ("Lowell Housing Authority", "OWNER1 LIKE 'LOWELL HOUSING AUTH%'"),
    ("Farley White Pawtucket LLC", "OWNER1='FARLEY WHITE PAWTUCKET LLC'"),
    ("NAI Entertainment Holdings", "OWNER1='NAI ENTERTAINMENT HOLDINGS LLC'"),
    ("National Ind. Portfolio Borrower LLC",
     "OWNER1='NATIONAL IND PORTFOLIO BORROWER LLC'"),
    ("MBTA", "OWNER1 LIKE 'MASS% BAY%'"),
]

UML = f"({dict(GROUPS)['UMass Lowell / MCC land titled to the Commonwealth']} OR {dict(GROUPS)['UMass Building Authority / Foundation']})"
DCR = dict(GROUPS)["State parks (DCR)"]
DCR_PLACES = [
    ("Trotting Park Rd and Gumpus Rd (state forest entrances)",
     "(SITE_ADDR LIKE '%TROTTING PARK%' OR SITE_ADDR LIKE '%GUMPUS%')"),
    ("Pawtucket Blvd (Merrimack riverfront)", "SITE_ADDR LIKE '%PAWTUCKET BLVD%'"),
    ("Varnum Ave", "SITE_ADDR LIKE '%VARNUM AVE%'"),
    ("Totman St", "SITE_ADDR LIKE '%TOTMAN ST%'"),
]

# City land is split by the assessor's use code. A lot with several city tax
# records under different codes (a school and a park on one lot) is assigned to
# its non-vacant code, so it is counted once.
VACANT_CODES = {"9300", "9360"}
CITY = "OWNER1='CITY OF LOWELL'"


def merc_to_acres(merc_sqm):
    return merc_sqm * MERC_SQM_TO_ACRES


def stats_url(where, by_parcel, group_by="LOC_ID", offset=0):
    stats = [{"statisticType": "max" if by_parcel else "sum",
              "onStatisticField": "Shape__Area",
              "outStatisticFieldName": "area"},
             {"statisticType": "count", "onStatisticField": "OBJECTID",
              "outStatisticFieldName": "records"}]
    params = {"where": f"{LOWELL} AND {where}",
              "outStatistics": json.dumps(stats, separators=(",", ":")),
              "f": "json"}
    if by_parcel:
        params.update(groupByFieldsForStatistics=group_by, orderByFields=group_by,
                      resultOffset=offset, resultRecordCount=2000)
    return LAYER + "?" + urllib.parse.urlencode(params)


def parcels_url(where):
    """Human-readable list of a group's parcels, biggest first (projected m^2)."""
    params = {"where": f"{LOWELL} AND {where}",
              "outFields": "SITE_ADDR,OWNER1,USE_DESC,LOT_SIZE,LOT_UNITS,LOC_ID,Shape__Area",
              "orderByFields": "Shape__Area DESC", "returnGeometry": "false",
              "f": "pjson"}
    return LAYER + "?" + urllib.parse.urlencode(params)


def geometry_url(where, wkid):
    """The same polygons, re-projected by MassGIS's server into another system."""
    params = {"where": f"{LOWELL} AND {where}", "outFields": "LOC_ID,Shape__Area",
              "returnGeometry": "true", "outSR": wkid, "f": "json"}
    return LAYER + "?" + urllib.parse.urlencode(params)


def fetch(url, tries=5):
    err = None
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                data = json.load(r)
            if "features" in data:
                return data
            err = data.get("error")
        except Exception as e:  # network hiccup; MassGIS is occasionally flaky
            err = e
        time.sleep(2 + 2 * attempt)
    raise RuntimeError(f"MassGIS query failed after {tries} tries: {err}")


def parcel_rows(where, group_by="LOC_ID"):
    """One row per parcel (or per parcel+field), paging past the 2000-row cap."""
    rows, offset = [], 0
    while True:
        data = fetch(stats_url(where, True, group_by, offset))
        page = [f["attributes"] for f in data["features"]]
        rows += page
        if not data.get("exceededTransferLimit") and len(page) < 2000:
            return rows
        offset += len(page)


def dedupe(rows):
    """Rows grouped by LOC_ID: each polygon's area counted once."""
    return sum(r["area"] or 0 for r in rows), len(rows)


def group_acres(where):
    rows = parcel_rows(where)
    merc, parcels = dedupe(rows)
    return merc_to_acres(merc), parcels, sum(r["records"] for r in rows)


def assign_use(rows):
    """rows: one per (LOC_ID, USE_CODE). Returns {code: (desc, merc_area, parcels)}."""
    by_parcel = {}
    for r in rows:
        by_parcel.setdefault(r["LOC_ID"], []).append(r)
    out = {}
    for recs in by_parcel.values():
        pick = sorted(recs, key=lambda r: (r["USE_CODE"] in VACANT_CODES, r["USE_CODE"]))[0]
        desc, area, n = out.get(pick["USE_CODE"], (pick["USE_DESC"], 0.0, 0))
        out[pick["USE_CODE"]] = (desc, area + (pick["area"] or 0), n + 1)
    return out


def by_use(where):
    rows = parcel_rows(where, group_by="LOC_ID,USE_CODE,USE_DESC")
    use = assign_use(rows)
    return sorted(({"code": c, "use": d, "acres": round(merc_to_acres(a), 1), "parcels": n}
                   for c, (d, a, n) in use.items()), key=lambda r: -r["acres"])


def city_by_use():
    return by_use(CITY)


def split(where, parts):
    """Acres of `where` in each named sub-filter, plus what's left over."""
    out, taken = [], []
    for name, sub in parts:
        acres, n, _ = group_acres(f"({where}) AND ({sub})")
        out.append({"name": name, "acres": round(acres, 1), "parcels": n, "where": sub})
        taken.append(f"NOT ({sub})")
    acres, n, _ = group_acres(f"({where}) AND " + " AND ".join(taken))
    out.append({"name": "Everything else", "acres": round(acres, 1), "parcels": n, "where": None})
    return out


def polygon_area(rings):
    """Area of an Esri polygon: outer rings clockwise (+), holes counter-clockwise (-)."""
    signed = lambda r: sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(r, r[1:])) / 2
    return abs(sum(-signed(r) for r in rings))


def main():
    out = {"groups": [], "city_by_use": city_by_use(),
           "uml_by_use": by_use(UML), "dcr_by_use": by_use(DCR), "dcr_places": split(DCR, DCR_PLACES)}
    for name, where in GROUPS:
        acres, parcels, records = group_acres(where)
        out["groups"].append({"owner": name, "acres": round(acres, 1),
                              "parcels": parcels, "records": records, "where": where})
    out["groups"].sort(key=lambda r: -r["acres"])
    merc, polys = dedupe(parcel_rows("1=1"))
    out["all_parcels"] = {"acres": round(merc_to_acres(merc), 1), "parcels": polys}

    if "--json" in sys.argv:
        json.dump(out, sys.stdout, indent=1)
        return out
    a = out["all_parcels"]
    print(f"All Lowell parcels: {a['acres']:,.0f} acres = "
          f"{a['acres'] / ACRES_PER_SQ_MI:.2f} sq mi in {a['parcels']:,} lots\n")
    for i, r in enumerate(out["groups"], 1):
        print(f"{i:2}. {r['acres']:7.1f} ac  {r['parcels']:4} parcels"
              f"  {r['records']:4} tax records  {r['owner']}")
    print("\nCity of Lowell by assessor use code:")
    for r in out["city_by_use"]:
        print(f"  {r['acres']:7.1f} ac  {r['parcels']:4} parcels  {r['code']} {r['use']}")
    for key, title in (("dcr_places", "DCR by location"), ("dcr_by_use", "DCR by code"), ("uml_by_use", "UMass Lowell by code")):
        print(f"\n{title}:")
        for r in out[key]:
            print(f"  {r['acres']:7.1f} ac  {r['parcels']:4} parcels  {r.get('code', '')} {r.get('use', r.get('name'))}")
    return out


if __name__ == "__main__":
    main()
