from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_DIRECTION

def generate(folder):
    folder=Path(folder).resolve()
    if not folder.is_dir():raise ValueError("output directory required")
    with TemporaryDirectory(prefix="fictional-bilingual-table-") as d:
        directory=Path(d)
        for rtl in (False,True):
            name="rtl" if rtl else "ltr";source=directory/(name+".docx")
            doc=Document();table=doc.add_table(rows=4,cols=3);table.style="Table Grid"
            if rtl:table.table_direction=WD_TABLE_DIRECTION.RTL
            for col,title in enumerate(("ID","Description","Amount")):table.cell(0,col).text=title
            for i,w in enumerate(("قيمة","مبلغ","نص"),1):
                table.cell(i,0).text=f"{i:04d}";table.cell(i,2).text="12.34"
                p=table.cell(i,1).paragraphs[0];p.add_run("VALUE ")
                run=p.add_run(w);run._element.get_or_add_rPr().append(OxmlElement("w:rtl"))
                run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"),"Noto Sans Arabic")
            doc.save(source)
            subprocess.run(["soffice","-env:UserInstallation="+(directory/"profile").as_uri(),"--headless",
                            "--convert-to","pdf","--outdir",str(directory),str(source)],check=True,capture_output=True,timeout=60)
            with (folder/(name+".pdf")).open("xb") as f:f.write(source.with_suffix(".pdf").read_bytes())
if __name__=="__main__":generate(sys.argv[1])
