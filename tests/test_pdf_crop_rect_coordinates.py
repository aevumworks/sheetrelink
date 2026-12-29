import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"examples"))
from pdf_crop_rect_coordinates import coordinate_receipt

class CropRectTest(unittest.TestCase):
    def test_origin_and_rotation(self):
        m=(10,100,410,700);c=(30,140,380,650);r=(60,160,110,260)
        for rot,bbox,size in [(0,[60,160,110,260],[350,510]),(90,[250,60,350,110],[510,350]),
                              (180,[240,250,290,350],[350,510]),(270,[160,240,260,290],[510,350])]:
            self.assertEqual(coordinate_receipt(m,c,r,rot),{"pdf_re":[90,390,50,100],"raster_bbox":bbox,"raster_size":size})
    def test_negative_origin_and_edge(self):
        m=(-50,-70,350,530)
        self.assertEqual(coordinate_receipt(m,m,(0,0,400,600),90),
                         {"pdf_re":[-50,-70,400,600],"raster_bbox":[0,0,600,400],"raster_size":[600,400]})
    def test_invalid(self):
        m=(0,0,400,600)
        for c,r,rot in [((-1,0,400,600),(0,0,1,1),0),(m,(-1,0,1,1),0),
                        (m,(0,0,1,1),45),(m,(0,0,1,1),True),(m,(0,0,1.5,1),0),
                        (m,(0,0,0,1),0)]:
            with self.subTest(c=c,r=r,rot=rot),self.assertRaises(ValueError):
                coordinate_receipt(m,c,r,rot)
