"""Offline geometry acceptance of ordinary synthetic parallelograms and rectangles."""
from itertools import product
import json

def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def contains_quad(vertices, rect):
    # vertices in perimeter order; closed boundary. Exact integer-grid arithmetic.
    if len(vertices)!=4 or len(rect)!=4 or any(len(p)!=2 for p in vertices) or any(type(v) is not int for p in vertices for v in p) or any(type(v) is not int for v in rect):
        raise ValueError("expected four integer vertices and integer rectangle")
    turns=[cross(vertices[i], vertices[(i+1)%4], vertices[(i+2)%4]) for i in range(4)]
    if not (all(x>0 for x in turns) or all(x<0 for x in turns)):
        raise ValueError("expected strictly convex ordered quadrilateral")
    x0,y0,x1,y1=rect
    if x0>=x1 or y0>=y1:
        raise ValueError("expected positive-area rectangle")
    sign=1 if turns[0]>0 else -1
    return all(sign*cross(vertices[i],vertices[(i+1)%4],p)>=0 for i in range(4) for p in product((x0,x1),(y0,y1)))

def affine_oracle(a,b,c,rect):
    # Independent inverse coordinates for parallelograms only.
    u=(b[0]-a[0],b[1]-a[1]); v=(c[0]-a[0],c[1]-a[1])
    d=u[0]*v[1]-u[1]*v[0]
    if d==0: raise ValueError("singular")
    sign=1 if d>0 else -1
    for x,y in product((rect[0],rect[2]),(rect[1],rect[3])):
        x-=a[0]; y-=a[1]
        if not (0<=sign*(x*v[1]-y*v[0])<=abs(d) and 0<=sign*(u[0]*y-u[1]*x)<=abs(d)): return False
    return True

def native_report():
    import pymupdf as p
    count=wrong=wrong_quad=inside=0
    examples=[]
    for u,v in [((6,0),(0,6)),((5,5),(-5,5)),((5,2),(-2,5)),((6,0),(2,6)),((0,6),(-6,0)),((-5,2),(2,5)),((4,-3),(3,5)),((3,5),(5,-2))]:
        for a in [(0,0),(3,-4)]:
            b=(a[0]+u[0],a[1]+u[1])
            c=(a[0]+v[0],a[1]+v[1])
            e=(b[0]+v[0],b[1]+v[1])
            q=p.Quad(a,b,c,e)
            for x,y,w,h in product(range(-5,8),range(-5,8),(1,3),(1,3)):
                r=(x,y,x+w,y+h)
                expected=contains_quad((a,b,e,c),r)
                assert expected==affine_oracle(a,b,c,r)
                actual=p.Rect(r) in q
                via_quad=p.Rect(r).quad in q
                count+=1; inside+=expected
                wrong+=actual!=expected
                wrong_quad+=via_quad!=expected
                if actual!=expected and len(examples)<4:
                    examples.append({"quad":[a,b,e,c],"rect":r,"expected":expected,"native":actual,"quad_route":via_quad})
    return {"version":p.VersionBind,"count":count,"inside":inside,"rect_mismatch":wrong,"quad_mismatch":wrong_quad,"examples":examples}
if __name__=="__main__": print(json.dumps(native_report(),sort_keys=True))
