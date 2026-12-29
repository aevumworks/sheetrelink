"""Three-page native update controls, including equal text but wrong alias topology."""
import hashlib,json,sys,tempfile,subprocess
from collections import Counter
from pathlib import Path
import pymupdf as fitz
import pypdf
from pdf_page_dictionary_edit import inspect


def run():
    counts=Counter();examples={};sha=lambda b:hashlib.sha256(b).hexdigest();dump=lambda x:json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    with tempfile.TemporaryDirectory() as td:
        src,out,p=map(lambda n:Path(td)/n,('approved.pdf','delivered.pdf','plan.json'))
        def cli(a,b,raw,pin,want):
            src.write_bytes(a);out.write_bytes(b);p.write_bytes(raw)
            r=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('pdf_page_dictionary_edit.py')),str(src),str(out),str(p),'--require-plan-sha256',pin],capture_output=True,text=True)
            assert r.returncode==want and src.read_bytes()==a and out.read_bytes()==b and p.read_bytes()==raw,(r.returncode,r.stderr)
            if want<2:
                report=json.loads(r.stdout);assert report['matched']==(want==0) and report['plan_sha256']==pin and report['delivered_sha256']==sha(b);return report
            assert not r.stdout
        for layout in ('all_shared','pair_shared'):
            with fitz.open() as d:
                for _ in range(3):d.new_page()
                one=d.get_new_xref();d.update_object(one,'<< /Choice (first) /Keep (same) >>')
                two=d.get_new_xref();d.update_object(two,'<< /Choice (first) /Keep (same) >>')
                for i,page in enumerate(d):d.xref_set_key(page.xref,'Example',f'{one if i<2 or layout=="all_shared" else two} 0 R')
                a=d.tobytes()
            for target in range(3):
                plan={'source_sha256':sha(a),'dictionary':'/Example','field':'/Choice','page_index':target,'new_value':'中<&😀'};raw=dump(plan);pin=sha(raw)
                for mode in ('nested','owner','local'):
                    with fitz.open(stream=a,filetype='pdf') as d:
                        page=d[target].xref;child=int(d.xref_get_key(page,'Example')[1].split()[0]);new=fitz.get_pdf_str(plan['new_value'])
                        if mode=='nested':d.xref_set_key(page,'Example/Choice',new)
                        elif mode=='owner':d.xref_set_key(child,'Choice',new)
                        else:
                            clone=d.get_new_xref();d.update_object(clone,d.xref_object(child));d.xref_set_key(page,'Example',f'{clone} 0 R');d.xref_set_key(clone,'Choice',new)
                        b=d.tobytes()
                    want=0 if mode=='local' or (mode=='owner' and layout=='pair_shared' and target==2) else 1
                    cli(a,b,raw,pin,want);counts[f'{layout}/{mode}/exit{want}']+=1
                    if layout=='all_shared' and target==1 and mode=='local':
                        # Content is identical to the accepted output, but an unrelated
                        # shared pair is detached without approval.
                        with fitz.open(stream=b,filetype='pdf') as d:
                            other=d[0].xref;old=int(d.xref_get_key(other,'Example')[1].split()[0]);clone=d.get_new_xref();d.update_object(clone,d.xref_object(old));d.xref_set_key(other,'Example',f'{clone} 0 R');wrong=d.tobytes()
                        assert inspect(b,'/Example')[0]==inspect(wrong,'/Example')[0]
                        report=cli(a,wrong,raw,pin,1);assert report['different_pages']==[] and report['different_alias_pages']==[0,2]
                        counts['same_text_wrong_alias']+=1;examples['same_text_wrong_alias']={'different_pages':report['different_pages'],'different_alias_pages':report['different_alias_pages']}
            # NOTE: each repeated fixture has its own separately approved source digest.
        cli(a,b,raw,'0'*64,2);counts['stale_plan_pin']=1
        cli(b,b,raw,pin,2);counts['stale_source']=1
        cli(a,b'bad PDF',raw,pin,2);counts['invalid_pdf']=1
        changed=dict(plan,page_index=True);wrong=dump(changed);cli(a,b,wrong,sha(wrong),2);counts['bool_page']=1
        repeated=raw[:-1]+b',"page_index":2}';cli(a,b,repeated,sha(repeated),2);counts['duplicate_plan_key']=1
    return {'pymupdf':fitz.__version__,'pypdf':pypdf.__version__,'native_pairs':19,'cli_decisions':sum(counts.values()),'counts':dict(counts),'examples':examples}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
