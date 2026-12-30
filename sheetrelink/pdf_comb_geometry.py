"""Review one direct full-length ASCII comb widget's isolated glyph geometry."""
import io,math,re

def review(data, name, expected, rect, cells, page):
    import pymupdf
    from pypdf import PdfReader,PdfWriter
    from pypdf.errors import PdfReadError
    from pypdf.generic import NumberObject,NameObject,ArrayObject,StreamObject
    if type(data) is not bytes or not 1<=len(data)<=32*1024*1024 or type(name) is not str or not 1<=len(name)<=256:
        raise ValueError("bounded PDF and field name required")
    if type(cells) is not int or not 2<=cells<=32 or type(expected) is not str or not re.fullmatch(r"[!-~]{"+str(cells)+r"}",expected):
        raise ValueError("fully occupied printable ASCII policy")
    if type(page) is not int or not 0<=page<1000 or len(rect)!=4 or not all(type(v) in (int,float) and math.isfinite(v) for v in rect):
        raise ValueError("approved page and rectangle")
    if not 4<rect[2]-rect[0]<=4096 or not 4<rect[3]-rect[1]<=512:
        raise ValueError("approved rectangle")
    field=name
    approved_rect=rect
    approved_page=page
    try:
        reader=PdfReader(io.BytesIO(data))
    except PdfReadError as exc:
        raise ValueError("PDF parser unavailable") from exc
    if reader.is_encrypted or len(reader.pages)>1000:raise ValueError("bounded accessible PDF")
    with pymupdf.open(stream=data,filetype="pdf") as doc:
        if doc.needs_pass or len(doc)!=len(reader.pages):raise ValueError("parser page count")
        choices=[];count=0
        for page in doc:
            for widget in page.widgets():
                count+=1
                if count>10000:raise ValueError("widget count")
                if widget.field_name==field:choices.append((page.number,widget.xref,widget.field_value,list(widget.rect),page.rotation))
        if len(choices)!=1:raise ValueError("unique widget required")
        page_no,xref,reported,rect,rotation=choices[0]
        if page_no!=approved_page or any(abs(a-b)>.1 for a,b in zip(rect,approved_rect)):
            raise ValueError("approved widget location differs")
        if not doc[page_no].rect.contains(pymupdf.Rect(rect)):
            raise ValueError("widget outside page")
    page=reader.pages[page_no]
    refs=[r for r in page.get("/Annots",[]) if getattr(r,"idnum",None)==xref]
    if len(refs)!=1 or rotation!=0 or any(not math.isfinite(v) for v in rect) or rect[2]<=rect[0] or rect[3]<=rect[1]:raise ValueError("simple unrotated widget geometry required")
    widget=refs[0].get_object()
    if any(k in widget for k in ("/Parent","/Kids")) or widget.get("/FT")!="/Tx" or widget.get("/Subtype")!="/Widget" or widget.get("/T")!=field:raise ValueError("direct standalone text widget required")
    flags=widget.raw_get("/Ff");n=widget.raw_get("/MaxLen")
    if type(flags) is not NumberObject or not 0<=int(flags)<=0xffffffff or not (int(flags)&(1<<24)) or int(flags)&((1<<12)|(1<<13)|(1<<20)) or type(n) is not NumberObject or int(n)!=cells:raise ValueError("explicit comb flags and max length required")
    if not isinstance(reported,str) or not re.fullmatch(r"[!-~]{"+str(cells)+r"}",reported) or widget.get("/V")!=reported:raise ValueError("full printable ASCII widget value required")
    if not isinstance(widget["/AP"]["/N"].get_object(),StreamObject):raise ValueError("single normal appearance stream required")
    approved=reported==expected
    # Clone only in memory and isolate the selected annotation from all page text and siblings.
    writer=PdfWriter(clone_from=reader);wp=writer.pages[page_no]
    matches=[ref for ref in wp.get("/Annots",[]) if ref.get_object().get("/T")==field]
    if len(matches)!=1:raise ValueError("isolated widget selection")
    wp[NameObject("/Annots")]=ArrayObject(matches)
    if "/Contents" in wp:del wp["/Contents"]
    out=io.BytesIO();writer.write(out)
    if out.tell()>32*1024*1024:raise ValueError("isolated PDF byte budget")
    with pymupdf.open(stream=out.getvalue(),filetype="pdf") as isolated:
        page=isolated[page_no];widgets=list(page.widgets())
        if len(widgets)!=1 or widgets[0].field_name!=field or list(widgets[0].rect)!=rect:raise ValueError("isolated widget geometry changed")
        chars=[ch for span in page.get_texttrace() for ch in span["chars"]]
    text="".join(chr(c[0]) for c in chars)
    width=(rect[2]-rect[0])/cells
    maximum_error=None;centered=False;inside=False
    if len(chars)==cells:
        errors=[];inside=True
        for i,char in enumerate(chars):
            box=char[3]
            if any(not math.isfinite(v) for v in box):raise ValueError("invalid glyph geometry")
            left=rect[0]+i*width;right=left+width
            errors.append(abs((box[0]+box[2])/2-(left+right)/2)/width)
            inside &= box[0]>=left-0.25 and box[2]<=right+0.25 and box[1]>=rect[1]-0.25 and box[3]<=rect[3]+0.25
        centered=max(errors)<=0.12;maximum_error=round(max(errors),6)
    glyph_identity=text==reported
    return {"scope":"isolated_direct_comb_widget_reported_glyph_geometry_not_visibility","matched":bool(approved and glyph_identity and centered and inside),"approved_value_matched":approved,"glyph_identity_matched":glyph_identity,"glyph_count":len(chars),"expected_cells":cells,"centers_within_twelve_percent":centered,"glyph_boxes_in_cells":bool(inside),"max_center_error_fraction":maximum_error,"visibility_verified":False}
