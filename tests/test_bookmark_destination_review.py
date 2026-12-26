import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.bookmark_destination_review import compare, inventory


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "optional native PDF readers")
class BookmarkDestinationTests(unittest.TestCase):
    def create(self, path, labels, targets, levels=(1,2,2)):
        import pymupdf
        with pymupdf.open() as doc:
            for label in labels:
                doc.new_page(width=144,height=144).insert_text((20,40),label)
            doc.set_toc([[level,title,target] for level,title,target in
                         zip(levels,("Index","Detail","Detail"),targets)])
            doc.save(path)

    def independent_targets(self,path):
        from pypdf import PdfReader
        reader=PdfReader(path)
        def visit(items):
            for item in items:
                if isinstance(item,list):
                    yield from visit(item)
                else:
                    yield reader.get_destination_page_number(item)+1
        return list(visit(reader.outline))

    def test_native_pixel_equivalence_and_duplicate_titles(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a,b,c=(root/f"{name}.pdf" for name in ("approved","swapped","missing"))
            for path,targets in ((a,(1,2,3)),(b,(1,3,2)),(c,(1,2))):
                self.create(path,("INDEX","A","B"),targets)
            snapshots={p:p.read_bytes() for p in (a,b,c)}
            with pymupdf.open(a) as original,pymupdf.open(b) as candidate:
                self.assertEqual([p.get_pixmap().samples for p in original],
                                 [p.get_pixmap().samples for p in candidate])
            left,_=inventory(a);right,_=inventory(b)
            self.assertEqual([(x["level"],x["title"]) for x in left],
                             [(x["level"],x["title"]) for x in right])
            self.assertEqual(self.independent_targets(a),[1,2,3])
            self.assertEqual(self.independent_targets(b),[1,3,2])
            self.assertTrue(compare(a,a)["matches"])
            self.assertEqual([x["status"] for x in compare(a,b)["entries"]],
                             ["matched","changed","changed"])
            self.assertEqual(compare(a,c)["entries"][-1]["status"],"missing")
            proc=subprocess.run([sys.executable,"-m","examples.bookmark_destination_review",str(a),str(b)],
                                capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),compare(a,b))
            self.assertEqual(snapshots,{p:p.read_bytes() for p in (a,b,c)})

    def test_external_action_is_unavailable_and_hierarchy_changes(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"a.pdf";b=root/"b.pdf";c=root/"c.pdf"
            self.create(a,("INDEX","A","B"),(1,2,3))
            self.create(b,("INDEX","A","B"),(1,2,3),(1,1,1))
            self.assertEqual([x["status"] for x in compare(a,b)["entries"]],
                             ["matched","changed","changed"])
            with pymupdf.open() as doc:
                for _ in range(3):doc.new_page()
                doc.set_toc([[1,"External",-1,{"kind":pymupdf.LINK_URI,
                                               "uri":"https://example.invalid/"}]])
                doc.save(c)
            proc=subprocess.run([sys.executable,"-m","examples.bookmark_destination_review",str(a),str(c)],
                                capture_output=True)
            self.assertEqual(proc.returncode,2,proc.stderr)
            self.assertNotIn(b"example.invalid",proc.stdout+proc.stderr)

    def test_independent_reorder_map(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"a.pdf";b=root/"b.pdf";c=root/"c.pdf"
            self.create(a,("INDEX","A","B"),(1,2,3))
            self.create(b,("B","INDEX","A"),(2,3,1))
            self.create(c,("B","INDEX","A"),(1,2,3))
            mapping=[2,3,1]
            with pymupdf.open(a) as original,pymupdf.open(b) as candidate:
                self.assertEqual([p.get_pixmap().samples for p in original],
                                 [candidate[i-1].get_pixmap().samples for i in mapping])
            self.assertTrue(compare(a,b,mapping)["matches"])
            self.assertFalse(compare(a,c,mapping)["matches"])
            path=root/"map.json";path.write_text(json.dumps(mapping),encoding="utf-8")
            proc=subprocess.run([sys.executable,"-m","examples.bookmark_destination_review",str(a),str(b),
                                 "--page-map",str(path)],capture_output=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),compare(a,b,mapping))
            for bad in ([2,2,1],[True,3,2],[1,2]):
                with self.assertRaises(ValueError):compare(a,b,bad)


if __name__=="__main__": unittest.main()
