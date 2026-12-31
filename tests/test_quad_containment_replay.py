import json
import unittest
from pathlib import Path
from examples.quad_containment_replay import contains_quad, affine_oracle

class QuadContainmentTests(unittest.TestCase):
    def test_rotated_boundary_and_four_corners(self):
        q=((0,0),(5,5),(0,10),(-5,5))
        for vertices in (q,q[::-1]):
            self.assertTrue(contains_quad(vertices,(-1,4,1,6)))
            self.assertFalse(contains_quad(vertices,(-5,5,-4,6)))
            self.assertTrue(contains_quad(vertices,(-2,3,2,7)))
    def test_reject_invalid(self):
        for q in (((0,0),(1,1),(2,2),(3,3)),((0,0),(4,4),(0,4),(4,0)),((0,0),(5,0),(1,1),(0,5))):
            with self.assertRaises(ValueError): contains_quad(q,(0,0,1,1))
        with self.assertRaises(ValueError): contains_quad(((0,0),(2,0),(2,2),(0,2)),(0,0,0,1))
    def test_independent_oracle(self):
        from itertools import product
        for a,b,c in (((0,0),(5,5),(-5,5)),((1,2),(-4,5),(4,7))):
            d=(b[0]+c[0]-a[0],b[1]+c[1]-a[1])
            for x,y,w,h in product(range(-5,7),range(-5,7),(1,2),(1,2)):
                r=(x,y,x+w,y+h)
                self.assertEqual(contains_quad((a,b,d,c),r),affine_oracle(a,b,c,r))
    def test_archived_native_evidence(self):
        for version in ("1.26.6","2.3"):
            report=json.loads((Path(__file__).resolve().parents[1]/"examples"/f"quad-containment-{version}.json").read_text())
            self.assertEqual((report["version"],report["count"],report["inside"],report["rect_mismatch"],report["quad_mismatch"]),(version,10816,962,282,0))
            for row in report["examples"]:
                self.assertEqual(contains_quad(row["quad"],row["rect"]),row["expected"])
                self.assertNotEqual(row["expected"],row["native"])
