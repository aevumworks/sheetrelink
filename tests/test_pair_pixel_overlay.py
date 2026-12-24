from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import json

import numpy as np
from PIL import Image
from sheetrelink.demo import write_set

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from pair_pixel_overlay import COLORS


class PairPixelOverlayTests(unittest.TestCase):
    def test_receipted_pair_manual_translation_and_stale_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            old, new = d/"old.pdf", d/"new.pdf"
            write_set(old,[1])
            write_set(new,[1], revision=True, offsets=[(3,2)])
            receipt=d/"receipt"
            subprocess.run([sys.executable,str(ROOT/"examples/pair_receipt.py"),"run",
                            str(old),str(new),str(receipt)],check=True,capture_output=True)
            before_bytes=(old.read_bytes(),new.read_bytes())
            def run(name,*flags):
                return subprocess.run([sys.executable,str(ROOT/"examples/pair_pixel_overlay.py"),
                                       str(old),str(new),str(receipt),"--before-page","1",
                                       "--out",str(d/name),*flags],capture_output=True,text=True)
            raw=run("raw")
            self.assertEqual(raw.returncode,0,raw.stderr)
            data=json.loads(raw.stdout)
            self.assertEqual(data["manual_shift_pixels"],{"dy":0,"dx":0})
            self.assertEqual(data["candidate_registration"]["alignment"]["dy"],4)
            self.assertEqual(data["candidate_registration"]["alignment"]["dx"],-6)
            aligned=run("aligned","--dy","4","--dx","-6")
            self.assertEqual(aligned.returncode,0,aligned.stderr)
            data=json.loads(aligned.stdout)
            counts=data["color_counts"]
            self.assertGreater(counts["old_only"]+counts["new_only"],0)
            self.assertLess(counts["old_only"]+counts["new_only"],
                            json.loads(raw.stdout)["color_counts"]["old_only"]+json.loads(raw.stdout)["color_counts"]["new_only"])
            with Image.open(d/"aligned/overlay.png") as image:
                pixels=np.asarray(image)
                for key,color in COLORS.items():
                    self.assertEqual(np.count_nonzero(np.all(pixels==color,axis=2)),counts[key])
            self.assertEqual(sum(counts.values()),864000)
            self.assertEqual(counts["not_compared"],9096)
            self.assertEqual(before_bytes,(old.read_bytes(),new.read_bytes()))
            with (receipt/"pairs.json").open("a") as f:
                f.write("\n")
            self.assertEqual(run("stale").returncode,2)
            self.assertFalse((d/"stale").exists())
