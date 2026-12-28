import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
try:
    import pypdf
    import pymupdf
    native=pypdf.__version__=="7.4.2" and pymupdf.__version__=="1.26.6"
except ImportError:
    native=False

def encode_filters(raw,w,h,c,bits,kinds):
    stride=(w*c*bits+7)//8;step=(c*bits+7)//8
    rows=[raw[y*stride:(y+1)*stride] for y in range(h)]
    out=bytearray()
    for y,row in enumerate(rows):
        kind=kinds[y%len(kinds)];out.append(kind)
        for i,actual in enumerate(row):
            left=row[i-step] if i>=step else 0
            above=rows[y-1][i] if y else 0
            diag=rows[y-1][i-step] if y and i>=step else 0
            estimate=left+above-diag
            paeth=min((abs(estimate-x),j,x) for j,x in enumerate((left,above,diag)))[2]
            p=(0,left,above,(left+above)//2,paeth)[kind]
            out.append((actual-p)%256)
    return bytes(out)

@unittest.skipUnless(native,"requires specified PDF decoders")
class PNGPredictor(unittest.TestCase):
    def test_arithmetic_and_native(self):
        from examples.pdf_sample_predictor_replay import fixture,pdf
        from examples.pdf_image_sample_extract import decode,extract
        from PIL import Image
        count=0
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for bits in (1,2,4,8):
                for c in (1,3):
                    for w in (1,7,13,32):
                        h=7;raw,_,expected=fixture(w,h,bits,c)
                        for kind in ([0],[1],[2],[3],[4],[0,1,2,3,4]):
                            encoded=encode_filters(raw,w,h,c,bits,kind)
                            self.assertEqual(decode(encoded,w,h,c,bits,15),expected)
                            count+=1
                        if w==13:
                            original=pdf(w,h,bits,c,encoded,15)
                            source=root/f"{bits}-{c}.pdf";source.write_bytes(original);out=root/f"{bits}-{c}.png"
                            result=extract(source,4,hashlib.sha256(original).hexdigest(),out)
                            self.assertTrue(result["exported"])
                            with Image.open(out) as img:self.assertEqual(img.tobytes(),expected)
            self.assertEqual(count,192)
    def test_bad_row_refuses_without_output(self):
        from examples.pdf_sample_predictor_replay import fixture,pdf
        from examples.pdf_image_sample_extract import decode,extract
        raw,_,expected=fixture(7,3,2,1)
        valid=encode_filters(raw,7,3,1,2,[0,1,2])
        bad=bytes([5])+valid[1:]
        with self.assertRaises(ValueError):decode(bad,7,3,1,2,15)
        with self.assertRaises(ValueError):decode(valid[:-1],7,3,1,2,15)
        with TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"bad.pdf";output=root/"no.png"
            payload=pdf(7,3,2,1,bad,15);source.write_bytes(payload)
            with self.assertRaises(ValueError):extract(source,4,hashlib.sha256(payload).hexdigest(),output)
            self.assertFalse(output.exists())
