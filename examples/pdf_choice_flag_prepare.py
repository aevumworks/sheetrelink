"""Construct an explicit typed /Ff for a caller-approved new standalone choice widget."""
def prepare(annotation,*,expected_name,expected_flags):
    from pypdf.generic import NumberObject
    if (type(expected_name) is not str or not expected_name or len(expected_name)>256
            or type(expected_flags) is not int or not 0<=expected_flags<=0xffffffff):
        raise ValueError("explicit approved name and integer flags required")
    if (type(annotation) is not dict or annotation.get("/Subtype")!="/Widget"
            or annotation.get("/FT")!="/Ch" or "/Parent" in annotation or "/Kids" in annotation
            or annotation.get("/T")!=expected_name or "/Ff" not in annotation):
        raise ValueError("new directly named standalone choice widget required")
    flag=annotation["/Ff"]
    if type(flag) not in (int,NumberObject) or int(flag)!=expected_flags:
        raise ValueError("flag must be the approved integer, not a coerced value")
    result=annotation.copy()
    result["/Ff"]=NumberObject(expected_flags)
    return result
