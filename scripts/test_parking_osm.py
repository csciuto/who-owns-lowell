"""Tests for parking_osm.py.  Run:  python3 -m unittest test_parking_osm -v
Needs shapely. LIVE=1 also re-measures from a fresh OpenStreetMap extract."""
import os
import unittest

from shapely.geometry import box

import parking_osm as p
import reproduce as r


class Classify(unittest.TestCase):
    def test_surface_lot(self):
        self.assertEqual(p.classify({"amenity": "parking", "parking": "surface"}), "surface")
        self.assertEqual(p.classify({"amenity": "parking"}), "surface")

    def test_garages(self):
        self.assertEqual(p.classify({"amenity": "parking", "parking": "multi-storey"}), "structure")
        self.assertEqual(p.classify({"amenity": "parking", "building": "yes"}), "structure")
        self.assertEqual(p.classify({"building": "parking"}), "structure")

    def test_skipped(self):
        for kind in ("underground", "street_side", "lane", "on_street"):
            self.assertIsNone(p.classify({"amenity": "parking", "parking": kind}), kind)
        self.assertIsNone(p.classify({"amenity": "school"}))
        self.assertIsNone(p.classify({"building": "yes"}))


class Cemetery(unittest.TestCase):
    def test_tags(self):
        self.assertTrue(p.is_cemetery({"landuse": "cemetery"}))
        self.assertTrue(p.is_cemetery({"amenity": "grave_yard"}))
        self.assertFalse(p.is_cemetery({"landuse": "grass"}))


class Geometry(unittest.TestCase):
    def test_esri_ring_with_hole(self):
        outer = [[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]
        hole = [[2, 2], [4, 2], [4, 4], [2, 4], [2, 2]]
        self.assertAlmostEqual(p.esri_polygon({"rings": [outer, hole]}).area, 96)

    def test_measure_counts_overlap_once_and_clips_to_parcels(self):
        acre_side = r.SQM_PER_ACRE ** 0.5            # a square this wide is 1 acre
        parcel = {"A": (box(0, 0, 2 * acre_side, acre_side), "x")}          # 2 acres
        mk = lambda kind, g: {"kind": kind, "geom": g, "name": None, "osm": ("way", 1)}
        areas = [mk("surface", box(0, 0, acre_side, acre_side)),                          # 1 ac
                 mk("structure", box(acre_side / 2, 0, acre_side * 1.5, acre_side)),      # 1 ac, half over lot
                 mk("surface", box(5 * acre_side, 0, 6 * acre_side, acre_side))]          # outside
        m = p.measure(areas, parcel)
        self.assertAlmostEqual(m["land"], 2)
        self.assertAlmostEqual(m["structure"], 1)
        self.assertAlmostEqual(m["surface"], 0.5)
        self.assertEqual(m["by_parcel"][0]["surface"], 0.5)
        lots = {l["kind"]: l["acres"] for l in m["by_lot"]}
        self.assertEqual(lots, {"surface": 0.5, "structure": 1.0})


@unittest.skipUnless(os.environ.get("LIVE"), "set LIVE=1 to download a fresh extract")
class Live(unittest.TestCase):
    def test_umass_parking_is_a_large_share_of_its_land(self):
        pbf, _, _ = p.request_slice(out="test-lowell.osm.pbf")
        m = p.measure(p.parking_areas(pbf), p.parcels(r.UML))
        self.assertGreater(m["surface"] + m["structure"], 10)


if __name__ == "__main__":
    unittest.main()
