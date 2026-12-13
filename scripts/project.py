"""Project a director's world-space landmarks and optional opaque triangles. Python 3.10+."""
import argparse
import hashlib
import json
import math
from pathlib import Path

EPS = 1e-9

def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("Expected a finite number")
    return float(x)

def viewport(cam):
    """Principal point and vertical scale, relative to the full film gate."""
    if 'gate' not in cam:
        return .5,.5,1.
    x,y,r,b=map(number,cam['gate'])
    if not 0<=x<r<=12 or not 0<=y<b<=12:
        raise ValueError('gate must fit a 12 by 12 frame')
    return (x+r)/24,(y+b)/24,(b-y)/12

def xyz(v):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        raise ValueError("Expected [x,y,z]")
    return tuple(map(number, v))

def sub(a, b):
    return tuple(x-y for x,y in zip(a,b))

def dot(a, b):
    return sum(x*y for x,y in zip(a,b))

def cross(a, b):
    x,y,z = a
    i,j,k = b
    return y*k-z*j, z*i-x*k, x*j-y*i

def unit(a):
    n = math.hypot(*a)
    if n <= EPS:
        raise ValueError("Degenerate direction, triangle or camera up vector")
    return tuple(x/n for x in a)

def surface_hits(origin, direction, limit, faces):
    """Two-sided ray tests, nearest first. Ignore self-hits at the ray origin."""
    hits = []
    for name, a, e, f in faces:
        p = cross(direction, f)
        det = dot(e, p)
        if abs(det) <= EPS:
            continue
        t = sub(origin, a)
        u = dot(t, p)/det
        q = cross(t, e)
        v = dot(direction, q)/det
        d = dot(f, q)/det
        if u >= -EPS and v >= -EPS and u+v <= 1+EPS and EPS < d < limit-EPS:
            hits.append((d, name))
    return [name for _, name in sorted(hits)]

def mapping(m):
    if not isinstance(m, dict) or not m or any(not k.strip() for k in m):
        raise ValueError("A nonempty object with named entries is required")
    return m

def project(scene):
    pts = {k:xyz(p) for k,p in mapping(scene["marks"]).items()}
    light = unit(xyz(scene["light"])) if "light" in scene else None
    faces = []
    for name, tri in scene.get("triangles", {}).items():
        a,b,c = [pts[k] for k in tri]
        e,f = sub(b,a),sub(c,a)
        unit(cross(e,f))
        faces.append((name,a,e,f))
    out = {}
    for key,cam in mapping(scene["cameras"]).items():
        eye = xyz(cam["eye"])
        forward = unit(sub(xyz(cam["target"]),eye))
        right = unit(cross(forward,xyz(cam["up"])))
        up = cross(right,forward)
        ortho = "height" in cam
        if ortho == ("fov" in cam):
            raise ValueError("Give exactly one of height or vertical fov")
        if ortho:
            scale = number(cam["height"])/2
        else:
            fov = number(cam["fov"])
            if not 0 < fov < 180:
                raise ValueError("Expected vertical fov in (0,180)")
            scale = math.tan(math.radians(fov/2))
        if scale <= EPS:
            raise ValueError("Projection scale must be positive")
        cx,cy,zoom=viewport(cam)
        dx=(2*cx-1)*number(scene.get('aspect',1.))
        dy=1-2*cy
        near=number(cam["near"]) if "near" in cam else None
        if near is not None and (near<=EPS or ortho):
            raise ValueError("near requires a positive perspective clipping distance")
        marks,segments,planes = {},{},{}
        for name,p in pts.items():
            r = sub(p, eye)
            z = dot(r,forward)
            if near is not None and z < near:
                marks[name]=dict(x=None,y=None,depth=z,clipped=True,blockers=[],light_blockers=None)
                continue
            if z <= EPS:
                raise ValueError(f"{key}/{name} is on or behind the camera")
            half = scale if ortho else scale*z
            sight = tuple(-v for v in (forward if ortho else unit(r)))
            hits = surface_hits(p, sight, z if ortho else math.hypot(*r), faces)
            marks[name] = dict(x=dx+zoom*dot(r,right)/half, y=dy+zoom*dot(r,up)/half, depth=z,
                               blockers=hits, light_blockers=surface_hits(p,light,math.inf,faces) if light else None)
        for name,(a,b) in scene.get("segments",{}).items():
            ma,mb = marks[a],marks[b]
            d = sub(pts[b],pts[a])
            if ma["x"] is None or mb["x"] is None:
                segments[name]=dict(start=a,end=b,length=math.hypot(*d),projected=None,
                                    transverse=None,depth_change=mb['depth']-ma['depth'],clipped=True)
                continue
            mid = tuple((x+y)/2 for x,y in zip(pts[a],pts[b]))
            view = forward if ortho else unit(sub(mid, eye))
            segments[name] = dict(start=a, end=b, length=math.hypot(*d),
                projected=math.hypot(mb['x']-ma['x'],mb['y']-ma['y']),
                transverse=math.hypot(*cross(unit(d), view)), depth_change=mb['depth']-ma['depth'])
        for name,face in scene.get("planes",{}).items():
            k=face["point"]
            n=unit(xyz(face["normal"]))
            if marks[k]['x'] is None:
                planes[name]=dict(point=k,toward_eye=None,toward_light=dot(n,light) if light else None)
                continue
            sight=tuple(-v for v in forward) if ortho else unit(sub(eye,pts[k]))
            planes[name] = dict(point=k, toward_eye=dot(n,sight), toward_light=dot(n,light) if light else None)
        out[key] = dict(right=right,up=up,forward=forward,marks=marks,segments=segments,planes=planes)
    return out

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scene", type=Path)
    cli.add_argument("-o","--out",type=Path)
    args=cli.parse_args()
    try:
        data=args.scene.read_bytes()
        result=dict(schema="shotdig.projection/1", source_sha256=hashlib.sha256(data).hexdigest(),
                    cameras=project(json.loads(data.decode("utf-8-sig"))))
        text=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)
        if args.out:
            with args.out.open("x",encoding="utf-8") as f:
                f.write(text+"\n")
        else:
            print(text)
    except (KeyError, ValueError, TypeError, OSError, AttributeError, ArithmeticError) as exc:
        cli.error(str(exc))

if __name__ == "__main__":
    main()
