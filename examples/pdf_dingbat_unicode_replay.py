"""Factorial controls for the authored width and Unicode mapping, independently."""
import io,json,itertools,hashlib
from collections import defaultdict
import pypdf,fitz
from examples.pdf_dingbat_gap_replay import synthetic_pdf,CODES,FONT
from examples.pdf_extracted_text_review import review,sha

def run():
    counts=defaultdict(lambda:dict(cases=0,geometry_wrong=0,pypdf_wrong=0,mupdf_wrong=0,dual_wrong=0,pixels_changed=0))
    cases=[]
    for code,size,gap in itertools.product(CODES,(10,18),(0,6,12)):
        baseline,_,_,_=synthetic_pdf(code,size,gap,False)
        with fitz.open(stream=baseline,filetype="pdf") as doc:
            ref=hashlib.sha256(doc[0].get_pixmap().samples).hexdigest()
        for declared,unicode_map,literal_space in (*[(*x,False) for x in itertools.product((False,True),repeat=2)],(True,True,True)):
            raw,glyph,width,x=synthetic_pdf(code,size,gap,declared,unicode_map,literal_space)
            want=glyph+(" " if gap else "")+"Violet"
            approved=json.dumps({"pdf_sha256":sha(raw),"pages":[{"page":1,"space_width":None,"expected":want}]},sort_keys=True,ensure_ascii=False).encode()
            r=review(raw,approved,sha(approved))
            with fitz.open(stream=raw,filetype="pdf") as doc:
                trace=doc[0].get_texttrace()
                word_chars=[c for c in trace[1]["chars"] if c[0]!=32] if len(trace)==2 else []
                geometry=(len(trace)==2 and len(trace[0]["chars"])==1 and len(word_chars)==6
                          and trace[0]["chars"][0][1]==FONT.has_glyph(ord(glyph))
                          and abs(trace[0]["chars"][0][2][0]-36)<.0001
                          and abs(trace[0]["chars"][0][3][2]-(36+width*size/1000))<.0001
                          and word_chars[0][0]==ord("V")
                          and abs(word_chars[0][2][0]-x)<.0001)
                pix=hashlib.sha256(doc[0].get_pixmap().samples).hexdigest()
                mu=doc[0].get_text(sort=False)
            key=f"width-{int(declared)}/unicode-{int(unicode_map)}"+("/literal-space" if literal_space else "")
            c=counts[key];c["cases"]+=1;c["geometry_wrong"]+=not geometry;c["pixels_changed"]+=pix!=ref
            c["pypdf_wrong"]+=not r["pages"][0]["pypdf_matches"];c["mupdf_wrong"]+=not r["pages"][0]["mupdf_matches"];c["dual_wrong"]+=not r["matched"]
            if code==70 and size==10 and gap==6:
                cases.append({"case":key,"wanted":want,"pypdf":pypdf.PdfReader(io.BytesIO(raw)).pages[0].extract_text(),"mupdf":mu,"same_geometry":geometry,"same_pixels":pix==ref})
    return {"pypdf":pypdf.__version__,"mupdf":fitz.VersionBind,"counts":dict(counts),"selected":cases}
if __name__=="__main__":print(json.dumps(run(),indent=2,sort_keys=True,ensure_ascii=False))
