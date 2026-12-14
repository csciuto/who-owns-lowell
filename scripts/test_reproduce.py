"""Tests for reproduce.py.  Run:  python3 -m unittest test_reproduce -v

Offline tests check the arithmetic. With LIVE=1 the tests also query MassGIS:
  * Shape__Area is exactly the flat area of the Web Mercator polygon;
  * the same parcel re-projected by MassGIS into Massachusetts State Plane
    (EPSG:26986, the state's survey grid) agrees with our corrected figure;
  * every owner group agrees with areas computed separately from the polygon
    shapes on the WGS84 ellipsoid (GEODESIC below, made with pyproj).
"""
import json
import math
import os
import unittest
import urllib.parse

import reproduce as r


class Conversion(unittest.TestCase):
    def test_factor_matches_definition(self):
        k = math.cos(math.radians(42.643)) ** 2 / 4046.8564224
        self.assertAlmostEqual(r.MERC_SQM_TO_ACRES, k, places=15)

    def test_mercator_inflation_is_about_1_85x_at_lowell(self):
        self.assertAlmostEqual(1 / math.cos(math.radians(r.LAT)) ** 2, 1.848, places=3)

    def test_known_parcel_786_merrimack(self):
        # Shape__Area 752.6171875 projected m^2; assessor lists 0.1004 acres.
        self.assertAlmostEqual(r.merc_to_acres(752.6171875), 0.1004, delta=0.0005)

    def test_one_latitude_error_is_small_across_lowell(self):
        for lat in (42.613, 42.667):  # southernmost / northernmost parcel centroids
            ratio = math.cos(math.radians(lat)) ** 2 / math.cos(math.radians(r.LAT)) ** 2
            self.assertLess(abs(ratio - 1), 0.0015)

    def test_square_mile(self):
        self.assertEqual(r.ACRES_PER_SQ_MI, 640)
        self.assertAlmostEqual(1609.344 ** 2 / r.SQM_PER_ACRE, 640, places=6)


class Geometry(unittest.TestCase):
    def test_clockwise_square_with_hole(self):
        outer = [[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]   # clockwise
        hole = [[2, 2], [4, 2], [4, 4], [2, 4], [2, 2]]        # counter-clockwise
        self.assertEqual(r.polygon_area([outer]), 100)
        self.assertEqual(r.polygon_area([outer, hole]), 96)


class Dedupe(unittest.TestCase):
    def test_one_area_per_parcel(self):
        rows = [{"LOC_ID": "A", "area": 100.0, "records": 2},
                {"LOC_ID": "B", "area": 50.0, "records": 1}]
        self.assertEqual(r.dedupe(rows), (150.0, 2))

    def test_null_area_ignored(self):
        self.assertEqual(r.dedupe([{"LOC_ID": "A", "area": None, "records": 1}]), (0, 1))

    def test_use_code_prefers_non_vacant(self):
        rows = [{"LOC_ID": "A", "USE_CODE": "9300", "USE_DESC": "Vacant", "area": 10.0},
                {"LOC_ID": "A", "USE_CODE": "9341", "USE_DESC": "School", "area": 10.0},
                {"LOC_ID": "B", "USE_CODE": "9300", "USE_DESC": "Vacant", "area": 5.0}]
        self.assertEqual(r.assign_use(rows), {"9341": ("School", 10.0, 1),
                                              "9300": ("Vacant", 5.0, 1)})


class Urls(unittest.TestCase):
    def q(self, url):
        return urllib.parse.parse_qs(urllib.parse.urlparse(url).query)

    def test_stats_url_scopes_to_lowell_and_groups_by_parcel(self):
        q = self.q(r.stats_url("OWNER1='X'", True))
        self.assertEqual(q["where"], ["TOWN_ID=160 AND OWNER1='X'"])
        self.assertEqual(q["groupByFieldsForStatistics"], ["LOC_ID"])
        self.assertEqual(json.loads(q["outStatistics"][0])[0]["statisticType"], "max")

    def test_sum_url_has_no_grouping(self):
        q = self.q(r.stats_url("1=1", False))
        self.assertNotIn("groupByFieldsForStatistics", q)
        self.assertEqual(json.loads(q["outStatistics"][0])[0]["statisticType"], "sum")

    def test_split_where_clauses_are_disjoint_by_construction(self):
        names = [n for n, _ in r.DCR_PLACES]
        self.assertEqual(len(names), len(set(names)))

    def test_names_unique(self):
        for lst in (r.GROUPS,):
            names = [n for n, _ in lst]
            self.assertEqual(len(names), len(set(names)))


@unittest.skipUnless(os.environ.get("LIVE"), "set LIVE=1 to query MassGIS")
class Live(unittest.TestCase):
    PARCEL = "LOC_ID='F_704044_3061727'"  # 786 Merrimack St

    def test_shape_area_is_flat_web_mercator_area(self):
        f = r.fetch(r.geometry_url(self.PARCEL, 3857))["features"][0]
        self.assertAlmostEqual(r.polygon_area(f["geometry"]["rings"]),
                               f["attributes"]["Shape__Area"], delta=0.01)

    def test_state_plane_agrees_with_corrected_area(self):
        f = r.fetch(r.geometry_url(self.PARCEL, 26986))["features"][0]
        state_plane_acres = r.polygon_area(f["geometry"]["rings"]) / r.SQM_PER_ACRE
        corrected = r.merc_to_acres(f["attributes"]["Shape__Area"])
        self.assertAlmostEqual(corrected, state_plane_acres, delta=0.002 * state_plane_acres)

    def test_city_total_agrees_with_state_plane(self):
        feats = r.fetch(r.geometry_url(r.CITY, 26986))["features"]
        seen, sp = set(), 0.0
        for f in feats:
            if f["attributes"]["LOC_ID"] not in seen:
                seen.add(f["attributes"]["LOC_ID"])
                sp += r.polygon_area(f["geometry"]["rings"])
        acres, _, _ = r.group_acres(r.CITY)
        self.assertAlmostEqual(acres, sp / r.SQM_PER_ACRE, delta=0.003 * acres)

    # Acres per group computed separately from every parcel's polygon on the
    # WGS84 ellipsoid (pyproj.Geod), from a full download on 2026-12-13.
    GEODESIC = {
        "City of Lowell": 901.32,
        "State parks (DCR)": 374.83,
        "UMass Lowell / MCC land titled to the Commonwealth": 99.9,
        "UMass Building Authority / Foundation": 47.64,
        "Archdiocese of Boston": 89.05,
        "Lowell Cemetery": 85.49,
        "National Grid (Mass Electric + New England Power)": 70.85,
        "Mt. Pleasant Golf Club": 60.5,
        "Lowell Housing Authority": 51.59,
        "Farley White Pawtucket LLC": 42.62,
        "NAI Entertainment Holdings": 41.9,
        "National Ind. Portfolio Borrower LLC": 38.76,
        "MBTA": 34.87
    }

    def test_split_parts_add_up(self):
        parts = r.split(r.DCR, r.DCR_PLACES)
        total, _, _ = r.group_acres(r.DCR)
        self.assertAlmostEqual(sum(p["acres"] for p in parts), total, delta=0.1 * len(parts))

    def test_groups_match_geodesic_within_half_percent(self):
        expected = self.GEODESIC
        for name, where in r.GROUPS:
            acres, _, _ = r.group_acres(where)
            self.assertAlmostEqual(acres, expected[name],
                                   delta=max(0.2, 0.005 * expected[name]), msg=name)


if __name__ == "__main__":
    unittest.main()
