import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
try:
    import pypdf
    import pymupdf
    native=pypdf.__version__=="7.4.2" and pymupdf.__version__=="1.26.6"
except ImportError:
    native=False

class PackedExpansionTests(unittest.TestCase):
    def test_lookup_expansion_preserves_padding_and_chunk_boundaries(self):
        import random
        from examples.pdf_image_sample_receipt import unpack
        rng=random.Random(48)
        for bits in (1,2,4,8):
            for width in (1,3,7,8,9,255,4095,4096,4097,16385):
                for channels in (1,3):
                    height=3
                    length=width*channels;stride=(length*bits+7)//8
                    raw=rng.randbytes(stride*height);mask=(1<<bits)-1
                    expected=bytes(((raw[y*stride+i*bits//8]>>(8-bits-i*bits%8))&mask)*255//mask
                                   for y in range(height) for i in range(length))
                    self.assertEqual(unpack(raw,width,height,bits,channels),expected)
                    with self.assertRaises(ValueError):
                        unpack(raw[:-1],width,height,bits,channels)


@unittest.skipUnless(native,"requires specified dual native decoders")
class Samples(unittest.TestCase):
    def test_native_matrix(self):
        from examples.pdf_sample_predictor_replay import trial
        expected=json.loads((Path(__file__).resolve().parents[1]/"examples/pdf-sample-predictor-observed.json").read_text())
        self.assertEqual(trial(),expected)
    def test_native_large_padded_gray(self):
        import random
        from PIL import Image
        from examples.pdf_sample_predictor_replay import pdf
        from examples.pdf_image_sample_receipt import review
        w,h=1023,512
        packed=random.Random(1).randbytes(((w+7)//8)*h)
        image=Image.frombytes("1",(w,h),packed).convert("L")
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"approved.png";q=Path(tmp)/"received.pdf"
            image.save(p);q.write_bytes(pdf(w,h,1,1,packed,1))
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            r=review(p,q,4,pin)
            self.assertTrue(r["matched"])
            self.assertEqual(r["sample_count"],w*h)
            # A changed final sample is not hidden by the equality shortcut.
            image.putpixel((w-1,h-1),255-image.getpixel((w-1,h-1)))
            image.save(p)
            r=review(p,q,4,hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual((r["pypdf_wrong_samples"],r["pymupdf_wrong_samples"]),(1,1))

    def test_cli_scope(self):
        from PIL import Image
        from examples.pdf_sample_predictor_replay import fixture,pdf
        w,h,bits,c=13,7,2,3
        raw,encoded,samples=fixture(w,h,bits,c)
        root=Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as tmp:
            d=Path(tmp);png=d/"approved.png";received=d/"received.pdf"
            Image.frombytes("RGB",(w,h),samples).save(png)
            pin=hashlib.sha256(png.read_bytes()).hexdigest()
            def invoke(expect,reference=4,approved=pin):
                cmd=[sys.executable,"-B","-m","examples.pdf_image_sample_receipt",str(png),str(received),
                     "--xref",str(reference),"--require-approved-sha256",approved]
                p=subprocess.run(cmd,cwd=root,capture_output=True,timeout=30)
                self.assertEqual(p.returncode,expect,p.stderr)
                return json.loads(p.stdout) if p.stdout else None
            received.write_bytes(pdf(w,h,bits,c,raw,1))
            self.assertTrue(invoke(0)["matched"])
            received.write_bytes(pdf(w,h,bits,c,encoded,2))
            result=invoke(1)
            self.assertFalse(result["pypdf_matches"]);self.assertTrue(result["pymupdf_matches"])
            invoke(2,reference=5);invoke(2,approved="0"*64)
            received.write_bytes(pdf(w,h,bits,c,b"extra"+raw,1))
            invoke(2)
            # Actual wrong source pixels differ in both decoders.
            changed=bytes([255-samples[0]])+samples[1:]
            Image.frombytes("RGB",(w,h),changed).save(png)
            received.write_bytes(pdf(w,h,bits,c,raw,1))
            result=invoke(1,approved=hashlib.sha256(png.read_bytes()).hexdigest())
            self.assertEqual(result["pypdf_wrong_samples"],1);self.assertEqual(result["pymupdf_wrong_samples"],1)
