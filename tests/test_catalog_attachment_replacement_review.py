import hashlib
import importlib.util
import io
import unittest
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from examples.catalog_attachment_replacement_review import review

HAVE=all(importlib.util.find_spec(x) for x in ("pymupdf","pypdf"))


def source():
    import pymupdf
    with pymupdf.open() as d:
        p=d.new_page();p.insert_text((20,30),"fictional document")
        d.embfile_add("record",b"old",filename="note.txt",ufilename="note.txt",desc="before")
        d.embfile_add("other",b"second",filename="other.txt",ufilename="other.txt",desc="unchanged")
        return d.tobytes()


def update(raw,kind,arg,*,collateral=False):
    import pymupdf
    with pymupdf.open(stream=raw,filetype="pdf") as d:
        err=None
        try:
            if kind=="delete-add":
                d.embfile_del("record");d.embfile_add("record",arg,filename="note.txt",ufilename="note.txt",desc="after")
                if collateral:d.embfile_del("other")
            elif arg is None:d.embfile_upd("record",desc="after")
            else:d.embfile_upd("record",arg,desc="after")
        except AttributeError:err="AttributeError"
        return d.tobytes(),err


def verify(raw,out,payload):
    return review(raw,out,payload,hashlib.sha256(raw).hexdigest(),hashlib.sha256(payload).hexdigest(),"record","after")


@unittest.skipUnless(HAVE,"requires native readers")
class CatalogAttachmentReplacementTests(unittest.TestCase):
    def test_native_update_and_empty_replacement(self):
        raw=source()
        for arg,want in ((b"new",b"new"),(bytearray(b"new"),b"new"),(io.BytesIO(b"new"),b"new"),(io.BytesIO(),b"")):
            out,err=update(raw,"native",arg)
            self.assertEqual(err,"AttributeError")
            self.assertFalse(verify(raw,out,want)["matched"])
        for arg in (b"",bytearray()):
            out,err=update(raw,"native",arg)
            self.assertIsNone(err)
            self.assertFalse(verify(raw,out,b"")["matched"])
            self.assertTrue(verify(raw,out,b"old")["matched"])
        out,err=update(raw,"native",None)
        self.assertIsNone(err);self.assertTrue(verify(raw,out,b"old")["matched"])
        for payload in (b"new",b""):
            out,err=update(raw,"delete-add",payload)
            self.assertIsNone(err);self.assertTrue(verify(raw,out,payload)["matched"])
            self.assertFalse(verify(raw,out,b"wrong")["matched"])
        out,_=update(raw,"delete-add",b"new",collateral=True)
        r=verify(raw,out,b"new")
        self.assertTrue(r["target_matches"]);self.assertFalse(r["matched"])
        self.assertEqual(r["missing_entries"],1)

    def test_cli_explicit_empty_replacement(self):
        raw=source();out,_=update(raw,"delete-add",b"")
        with TemporaryDirectory() as td:
            src,dst,payload=[Path(td)/x for x in ("source.pdf","candidate.pdf","replacement.bin")]
            for p,data in ((src,raw),(dst,out),(payload,b"")):p.write_bytes(data)
            cmd=[sys.executable,"-B","-m","examples.catalog_attachment_replacement_review",str(src),str(dst),str(payload),
                 "--source-sha256",hashlib.sha256(raw).hexdigest(),"--replacement-sha256",hashlib.sha256(b"").hexdigest(),"--name","record","--description","after"]
            result=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            stale,_=update(raw,"native",b"");dst.write_bytes(stale)
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
            self.assertEqual(src.read_bytes(),raw);self.assertEqual(dst.read_bytes(),stale);self.assertEqual(payload.read_bytes(),b"")

if __name__=="__main__":unittest.main()
