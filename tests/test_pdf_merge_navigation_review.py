import hashlib
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.pdf_merge_navigation_review import review,read_plan
from examples.pdf_merge_fixture import make_source


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(importlib.util.find_spec("pymupdf") and importlib.util.find_spec("pypdf"),
                     "native PDF readers required")
class MergeNavigationTests(unittest.TestCase):
    def test_actual_collision_controls_and_repeated_source(self):
        import pymupdf
        from pypdf import PdfWriter
        with TemporaryDirectory() as tmp:
            root=Path(tmp); sources=root/"批准 文件";sources.mkdir()
            for style in ("action","dest"):
                paths={}
                for tag,unique in (("collision",False),("namespaced",True)):
                    for label,target in (("A",1),("B",2)):
                        name=f"{label}-section.1" if unique else "section.1"
                        path=sources/f"{tag}-{label}.pdf"
                        path.write_bytes(make_source(label,target,name,style))
                        paths[tag,label]=path
                def merge(names,path):
                    w=PdfWriter()
                    for n in names:w.append(paths[n])
                    with path.open("wb") as f:w.write(f)
                def plan(names):
                    return [{"id":f"doc-{i}","path":paths[n].name,"sha256":sha(paths[n])}
                            for i,n in enumerate(names)]
                collision=root/"collision.pdf";distinct=root/"distinct.pdf";repeat=root/"repeat.pdf"
                names=[("collision","A"),("collision","B")]
                controls=[("namespaced","A"),("namespaced","B")]
                merge(names,collision);merge(controls,distinct);merge([names[0],names[0]],repeat)
                changed=review(plan(names),sources,collision)
                okay=review(plan(controls),sources,distinct)
                repeated=review(plan([names[0],names[0]]),sources,repeat)
                self.assertTrue(changed["rendered_pages_match"])
                self.assertFalse(changed["matches"])
                expected_bookmarks=([{"bookmark_ordinal":2,"expected_target":6,"received_target":2}]
                                    if style=="action" else [])
                self.assertEqual(changed["bookmark_differences"],expected_bookmarks)
                self.assertEqual([(v["source_page"],v["expected_target"],v["received_target"]) for v in changed["link_differences"]],[(4,6,2)])
                self.assertTrue(okay["matches"])
                self.assertTrue(repeated["rendered_pages_match"])
                self.assertFalse(repeated["matches"])
                if style=="action":
                    self.assertEqual(repeated["bookmark_differences"][0]["expected_target"],5)
                else:
                    self.assertTrue(repeated["bookmarks_match"])
                self.assertEqual(repeated["link_differences"][0]["received_target"],2)
                with pymupdf.open(collision) as a,pymupdf.open(distinct) as b:
                    self.assertEqual([p.get_pixmap().samples for p in a],[p.get_pixmap().samples for p in b])
                manifest=root/"plan.json";manifest.write_text(json.dumps(plan(names)),encoding="utf8")
                pin=sha(manifest);before={x:sha(x) for x in [*paths.values(),manifest,collision,distinct,repeat]}
                def cli(target,required,expected):
                    p=subprocess.run([sys.executable,"-B","-m","examples.pdf_merge_navigation_review",
                                      str(manifest),str(sources),str(target),"--require-manifest-sha256",required],
                                     capture_output=True,text=True,timeout=30)
                    self.assertEqual(p.returncode,expected,p.stderr)
                    return json.loads(p.stdout) if p.stdout else None
                self.assertEqual(cli(collision,pin,1),changed)
                cli(collision,"0"*64,2)
                self.assertEqual(before,{x:sha(x) for x in before})

    def test_compact_contract_without_sources(self):
        from pypdf import PdfWriter
        with TemporaryDirectory() as tmp:
            root=Path(tmp);sources=root/"approved";sources.mkdir()
            a=sources/"a.pdf";b=sources/"b.pdf"
            a.write_bytes(make_source("A",1,"section.1","action"))
            b.write_bytes(make_source("B",2,"section.1","action"))
            good=root/"good.pdf";bad=root/"bad.pdf"
            def merge(data,path):
                w=PdfWriter()
                for raw in data:w.append(BytesIO(raw))
                with path.open("wb") as f:w.write(f)
            merge([a.read_bytes(),b.read_bytes()],bad)
            merge([make_source("A",1,"a-section.1","action"),
                   make_source("B",2,"b-section.1","action")],good)
            plan=root/"plan.json";contract=root/"contract.json"
            plan.write_text(json.dumps([{"id":"A","path":a.name,"sha256":sha(a)},
                                        {"id":"B","path":b.name,"sha256":sha(b)}]))
            expected_good=review(read_plan(plan,sha(plan)),sources,good)
            expected_bad=review(read_plan(plan,sha(plan)),sources,bad)
            pin=sha(plan)
            def cli(mode,args,expected):
                proc=subprocess.run([sys.executable,"-B","-m","examples.pdf_merge_navigation_contract",
                                     mode,*map(str,args)],capture_output=True,text=True,timeout=30)
                self.assertEqual(proc.returncode,expected,proc.stderr)
                return json.loads(proc.stdout) if proc.stdout else None
            created=cli("capture",[plan,sources,"--require-manifest-sha256",pin,"--out",contract],0)
            self.assertEqual(sha(contract),created["contract_sha256"])
            witness=contract.read_bytes()
            self.assertNotIn(b"A heading",witness)
            self.assertLess(len(witness),a.stat().st_size+b.stat().st_size)
            cli("capture",[plan,sources,"--require-manifest-sha256",pin,"--out",contract],2)
            archive=root/"archive";sources.rename(archive)
            self.assertFalse(sources.exists())
            plan.rename(root/"archived-plan.json")
            for candidate,expected,exit_code in [(good,expected_good,0),(bad,expected_bad,1)]:
                result=cli("verify",[contract,candidate,"--require-contract-sha256",sha(contract)],exit_code)
                self.assertEqual(result.pop("contract_sha256"),created["contract_sha256"])
                self.assertEqual(result,expected)
            cli("verify",[contract,good,"--require-contract-sha256","0"*64],2)
            from examples.pdf_merge_navigation_contract import validate
            original=json.loads(witness)
            for invalid in [{**original,"renderer":"wrong"},
                            {**original,"expected":{**original["expected"],"links":[[1,[0,0,2,2],999]]}}]:
                with self.assertRaises(ValueError):validate(invalid)
            self.assertEqual(contract.read_bytes(),witness)

    def test_navigation_only_excludes_uri_without_weakening_full_review(self):
        from pypdf import PdfWriter
        from pypdf.annotations import Link
        with TemporaryDirectory() as tmp:
            root=Path(tmp);sources=root/"approved";sources.mkdir()
            paths=[]
            for label,target in (("A",1),("B",2)):
                src=sources/f"{label}.pdf"
                w=PdfWriter(clone_from=BytesIO(make_source(label,target,f"{label}-section.1","action")))
                w.add_annotation(0,Link(rect=(5,5,10,10),url="https://fixture.invalid/example"))
                with src.open("wb") as f:w.write(f)
                paths.append(src)
            plan=[{"id":str(i),"path":p.name,"sha256":sha(p)} for i,p in enumerate(paths)]
            merged=root/"merged.pdf";w=PdfWriter()
            for p in paths:w.append(p)
            with merged.open("wb") as f:w.write(f)
            with self.assertRaises(ValueError):review(plan,sources,merged)
            r=review(plan,sources,merged,navigation_only=True)
            self.assertTrue(r["matches"]);self.assertIsNone(r["rendered_pages_match"])
            self.assertEqual(r["excluded_source_uri_links"],2);self.assertEqual(r["excluded_candidate_uri_links"],2)
            manifest=root/"plan.json";manifest.write_text(json.dumps(plan),encoding="utf8")
            p=subprocess.run([sys.executable,"-B","-m","examples.pdf_merge_navigation_review",
                              str(manifest),str(sources),str(merged),"--require-manifest-sha256",sha(manifest),
                              "--local-navigation-only"],capture_output=True,timeout=30)
            self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout),r)
            # Repeat one source: local targets collide even though excluded URI count agrees.
            bad=root/"bad.pdf";w=PdfWriter()
            for _ in range(2):w.append(paths[0])
            with bad.open("wb") as f:w.write(f)
            repeat=[plan[0],{**plan[0],"id":"second"}]
            r=review(repeat,sources,bad,navigation_only=True)
            self.assertFalse(r["matches"]);self.assertEqual(r["excluded_source_uri_links"],2)
            self.assertEqual(len(r["link_differences"]),1)
            self.assertIsNone(r["different_rendered_pages"])

    def test_navigation_only_contract_is_explicit_and_source_free(self):
        from pypdf import PdfWriter
        from pypdf.annotations import Link
        from examples.pdf_merge_navigation_contract import validate
        with TemporaryDirectory() as tmp:
            root=Path(tmp);sources=root/"approved";sources.mkdir()
            src=sources/"source.pdf"
            w=PdfWriter(clone_from=BytesIO(make_source("A",1,"section.1","action")))
            w.add_annotation(0,Link(rect=(5,5,10,10),url="https://fixture.invalid/example"))
            with src.open("wb") as f:w.write(f)
            merged=root/"merged.pdf";w=PdfWriter();w.append(src);w.append(src)
            with merged.open("wb") as f:w.write(f)
            plan=[{"id":str(i),"path":src.name,"sha256":sha(src)} for i in range(2)]
            manifest=root/"plan.json";manifest.write_text(json.dumps(plan),encoding="utf8")
            direct=review(plan,sources,merged,navigation_only=True)
            self.assertFalse(direct["matches"])
            contract=root/"nav.json";pin=sha(manifest)
            prefix=[sys.executable,"-B","-m","examples.pdf_merge_navigation_contract"]
            cap=prefix+["capture",str(manifest),str(sources),"--require-manifest-sha256",pin,"--out",str(contract)]
            a=subprocess.run(cap,capture_output=True,timeout=30);self.assertEqual(a.returncode,2)
            a=subprocess.run(cap+["--local-navigation-only"],capture_output=True,timeout=30)
            self.assertEqual(a.returncode,0,a.stderr);self.assertEqual(json.loads(a.stdout)["pages"],6)
            witness=contract.read_bytes()
            self.assertNotIn(b"fixture.invalid",witness);self.assertNotIn(b"A heading",witness)
            value=json.loads(witness);self.assertEqual(value["expected"]["rendered"],[])
            with self.assertRaises(ValueError):validate(value)
            for patch in ({"rendered":[[1,1,"a"*64]]},{"excluded_uri_count":-1},{"owners":["a"]*513}):
                with self.assertRaises(ValueError):validate({**value,"expected":{**value["expected"],**patch}},navigation_only=True)
            sources.rename(root/"archived");manifest.rename(root/"archived-plan.json")
            verify=prefix+["verify",str(contract),str(merged),"--require-contract-sha256",sha(contract)]
            a=subprocess.run(verify,capture_output=True,timeout=30);self.assertEqual(a.returncode,2)
            a=subprocess.run(verify+["--local-navigation-only"],capture_output=True,timeout=30)
            self.assertEqual(a.returncode,1,a.stderr);result=json.loads(a.stdout)
            self.assertEqual(result.pop("contract_sha256"),sha(contract));self.assertEqual(result,direct)
            a=subprocess.run(verify[:-1]+["0"*64,"--local-navigation-only"],capture_output=True,timeout=30)
            self.assertEqual(a.returncode,2);self.assertEqual(contract.read_bytes(),witness)

    def test_manifest_invalid(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"manifest.json"
            good={"id":"a","path":"a.pdf","sha256":"a"*64}
            for rows in [[good,good],[{**good,"path":"../a.pdf"}],
                         [{**good,"path":"C:/a.pdf"}],[{**good,"sha256":"bad"}]]:
                p.write_text(json.dumps(rows))
                with self.assertRaises(ValueError):read_plan(p,sha(p))
