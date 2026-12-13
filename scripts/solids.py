"""Small editable solids. Right-handed world, camera-independent geometry."""
import math
from project import sub, dot, cross, unit, xyz, number
from shotdig import require, nonempty
X,Y,Z=(1,0,0),(0,1,0),(0,0,1)

def mul(v,k):
    return tuple(x*k for x in v)

def add(*vectors):
    return tuple(map(sum,zip(*vectors)))

def frame(axis,right=None):
    u=unit(axis)
    v=right if right is not None else (X if abs(u[0])<.9 else Z)
    w=unit(cross(v,u))
    return cross(u,w),u,w

def color(s):
    require(isinstance(s,str) and len(s)==7 and s[0]=='#','expected #RRGGBB')
    rgb=tuple(bytes.fromhex(s[1:]))
    require(len(rgb)==3,'bad color')
    return rgb

def assemble(data):
    marks={k:xyz(v) for k,v in data['marks'].items()}
    hands={}
    items=[]
    for name,h in data.get('hands',{}).items():
        side=h['side']
        require(side in ('L','R'),'hand side must be anatomical L/R')
        wrist,base=marks[h['wrist']],marks[h['knuckle']]
        d=unit(sub(base,wrist))
        transverse=mul(unit(cross(d,xyz(h['palm']))),1 if side=='R' else -1)
        normal=mul(unit(cross(transverse,d)),1 if side=='R' else -1)
        width=number(h['width'])
        require(width>0,'positive palm width required')
        col=h['color']
        mid=add(wrist,mul(sub(base,wrist),.56))
        items.append(dict(id=name+'.palm',shape='oval',at=mid,axis=d,right=transverse,
                          radius=[width*.53,math.dist(wrist,base)*.6,width*.23],color=col))
        # Anatomical side check uses digit roots so fingers may still curl across the palm.
        roots={}
        for digit,t,b in [('thumb',.53,-.46),('index',.33,0),('middle',.11,.025),('ring',-.12,0),('little',-.36,-.075)]:
            start=add(base,mul(transverse,t*width),mul(d,b*width))
            if digit in h.get('roots',{}):
                start=marks[h['roots'][digit]]
            roots[digit]=start
            key=name+'.'+digit
            require(key not in marks,'reserved joint key '+key)
            marks[key]=start
            path=h.get('fingers',{}).get(digit)
            if path is None:
                path=[add(start,mul(d,width*(.38 if digit=='thumb' else (.65 if digit=='little' else .87))),
                          mul(transverse,width*(.21 if digit=='thumb' else 0)))]
            require(isinstance(path,list) and path,'finger path needs joints')
            for i,dest in enumerate(path):
                to=marks[dest] if isinstance(dest,str) else xyz(dest)
                items.append(dict(id=key+'.'+str(i),shape='rod',a=start,b=to,r=width*.106,color=col))
                start=to
        require(set(h.get('fingers',{}))<=set(roots) and set(h.get('roots',{}))<=set(roots),'unknown digit')
        require(dot(sub(roots['thumb'],base),transverse)>0 and dot(sub(roots['little'],base),transverse)<0,
                'thumb/little roots reversed relative to anatomical side, wrist and palm')
        hands[name]=dict(side=side,normal=normal,thumb=roots['thumb'],little=roots['little'],mid=mid)
    items.extend(data.get('solids',[]))
    tris=[]
    ids=set()
    def point(v):return marks[v] if isinstance(v,str) else xyz(v)
    for item in items:
        name,shape=item['id'],item['shape']
        require(nonempty(name) and name not in ids,'solid IDs must be distinct')
        ids.add(name)
        rgb=color(item['color'])
        def face(a,b,c):
            n=cross(sub(b,a),sub(c,a))
            if math.hypot(*n)>1e-10:
                tris.append((name,a,b,c,rgb))
        if shape=='triangle':
            face(*(point(v) for v in item['points']))
            continue
        if shape=='rod':
            a,b=point(item['a']),point(item['b'])
            center=mul(add(a,b),.5)
            half=math.dist(a,b)/2
            r=number(item['r'])
            rr=number(item.get('end',r))
            require(min(r,rr)>0,'rod radii must be positive')
            x,y,z=frame(sub(b,a))
            rings=[(-half,0,0),(-half,r,r),(half,rr,rr),(half,0,0)]
        else:
            center=point(item['at'])
            x,y,z=frame(xyz(item.get('axis',Y)),xyz(item['right']) if 'right' in item else None)
            require(shape in ('box','oval'),'unknown solid '+shape)
            rx,ry,rz=xyz(item['radius'])
            require(min(rx,ry,rz)>0,'use positive half extents')
            if shape=='box':
                vs=[add(center,mul(x,i*rx),mul(y,j*ry),mul(z,k*rz)) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
                for i,j,k,l in [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]:
                    face(vs[i],vs[j],vs[k])
                    face(vs[i],vs[k],vs[l])
                continue
            rings=[(ry*math.sin(t),rx*math.cos(t),rz*math.cos(t)) for t in
                   (math.pi*(i/10-.5) for i in range(11))]
        prev=None
        for dy,rx,rz in rings:
            ring=[add(center,mul(x,rx*math.cos(t)),mul(y,dy),mul(z,rz*math.sin(t)))
                  for t in (math.tau*i/16 for i in range(16))]
            if prev is not None:
                for j in range(16):
                    face(prev[j-1],prev[j],ring[j])
                    face(prev[j-1],ring[j],ring[j-1])
            prev=ring
    for name,keys in data.get('triangles',{}).items():
        require(name not in ids,'triangle ID collides with a solid')
        a,b,c=[marks[k] for k in keys]
        tris.append((name,a,b,c,(145,159,179)))
    require(tris,'no geometry to render')
    return marks,tris,hands
