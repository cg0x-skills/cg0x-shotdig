"""SHOTDIG block-in. Render reusable greybox guides with the Python standard library."""
import sys
sys.dont_write_bytecode=True
import argparse, json, math, struct, zlib
from pathlib import Path
from shotdig import canonical,digest,require,load,emit,nonempty
from project import project,viewport,xyz,unit,dot,sub,cross,number,surface_hits
from solids import assemble,mul
from scaffold import sample

def sha(data):
    return digest(canonical(data))

def triangle_colors(mesh):
    out=[]
    for name,a,b,c,rgb in mesh:
        normal=unit(cross(sub(b,a),sub(c,a)))
        out.append((name,a,b,c,rgb,normal))
    return out

def png(w,h,raw):
    def chunk(tag,buf):
        return struct.pack('>I',len(buf))+tag+buf+struct.pack('>I',zlib.crc32(tag+buf))
    rows=b''.join(b'\0'+raw[i:i+3*w] for i in range(0,len(raw),3*w))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+
            chunk(b'IDAT',zlib.compress(rows,6))+chunk(b'IEND',b''))

def clipped_tris(tris,eye,forward,near,clipped):
    # Intersect polygons with the camera near plane before perspective division.
    for name,a,b,c,rgb,n in tris:
        poly=[]
        prev=c
        dp=dot(sub(c,eye),forward)-near
        for cur in (a,b,c):
            dc=dot(sub(cur,eye),forward)-near
            if (dp<0)!=(dc<0):
                t=dp/(dp-dc)
                poly.append(tuple(x+t*(y-x) for x,y in zip(prev,cur)))
            if dc>=0:
                poly.append(cur)
            else:
                clipped.add(name)
            prev,dp=cur,dc
        for i in range(2,len(poly)):
            yield name,poly[0],poly[i-1],poly[i],rgb,n

def paint(tris,light,cam,view,w,h,layers=None):
    eye=xyz(cam['eye'])
    perspective='fov' in cam
    scale=h/(2*math.tan(math.radians(cam['fov'])/2)) if perspective else h/cam['height']
    cx,cy,zoom=viewport(cam)
    scale*=zoom
    f,r,u=view['forward'],view['right'],view['up']
    pts={}
    raw=bytearray((240,239,231))*(w*h)
    tolerance=1e-10 if 'near' in cam else 0
    zbuf=[-math.inf]*(w*h)
    labels=[None]*(w*h)
    all_shapes=set()
    clipped=set()
    if 'near' in cam:
        all_shapes.update(t[0] for t in tris)
        tris=clipped_tris(tris,eye,f,cam['near'],clipped)
    for name,a,b,c,rgb,n in tris:
        all_shapes.add(name)
        tri=[]
        for p in (a,b,c):
            if p not in pts:
                v=sub(p,eye)
                d=dot(v,f)
                require(d>1e-8,'geometry reaches camera plane; move camera back or open the set')
                k=scale/d if perspective else scale
                pts[p]=(w*cx+k*dot(v,r),h*cy-k*dot(v,u),1/d if perspective else -d)
            tri.append(pts[p])
        if any(x<0 or y<0 or x>w or y>h for x,y,z in tri):
            clipped.add(name)
        (x0,y0,z0),(x1,y1,z1),(x2,y2,z2)=tri
        det=(x1-x0)*(y2-y0)-(y1-y0)*(x2-x0)
        if abs(det)<1e-8:
            continue
        lo=max(0,math.floor(min(x0,x1,x2)))
        hi=min(w,math.ceil(max(x0,x1,x2)))
        if lo>=hi:
            continue
        side=dot(n,sub(eye,a) if perspective else mul(f,-1))
        intensity=.58+.42*max(0,dot(n,light)*(1 if side>=0 else -1))
        col=bytes(round(v*intensity) for v in rgb)
        for j in range(max(0,math.floor(min(y0,y1,y2))),min(h,math.ceil(max(y0,y1,y2)))):
            yy=j+.5-y0
            for i in range(lo,hi):
                xx=i+.5-x0
                s=(xx*(y2-y0)-yy*(x2-x0))/det
                t=((x1-x0)*yy-(y1-y0)*xx)/det
                if min(s,t,1-s-t)<-1e-8:
                    continue
                z=z0+(z1-z0)*s+(z2-z0)*t
                idx=j*w+i
                if z>zbuf[idx]+tolerance:
                    raw[3*idx:3*idx+3]=col
                    zbuf[idx]=z
                    labels[idx]=name
    counts={k:0 for k in sorted(all_shapes)}
    bounds={}
    for i,name in enumerate(labels):
        if name is not None:
            counts[name]+=1
            if 'gate' in cam:
                y,x=divmod(i,w)
                if name not in bounds:
                    bounds[name]=[x,y,x+1,y+1]
                else:
                    b=bounds[name]
                    b[0]=min(b[0],x)
                    b[2]=max(b[2],x+1)
                    b[3]=y+1
    if 'gate' in cam:
        view['bounds_px']=bounds
    view['outside']=sorted(clipped)
    if layers is not None:
        layers.update(labels=labels,z=zbuf)
    return png(w,h,raw),counts

def analyze(data):
    pts,mesh,hands=assemble(data)
    lit=unit(xyz(data['light']))
    views=project({**data,'marks':pts})
    faces=[(n,a,sub(b,a),sub(c,a)) for n,a,b,c,rgb in mesh]
    # Include closed solids in the ray tests. A joint centre may be inside its own shape.
    shadow={k:sorted_hits(p,lit,math.inf,faces) for k,p in pts.items()}
    for key,view in views.items():
        cam=data['cameras'][key]
        ortho='height' in cam
        eye=xyz(cam['eye'])
        view['hands']={}
        for name,v in hands.items():
            if 'near' in cam and dot(sub(v['mid'],eye),view['forward'])<cam['near']:
                view['hands'][name]=dict(side=v['side'],palm_dot=None,thumb_minus_little_xy=None)
                continue
            sight=mul(view['forward'],-1) if ortho else unit(sub(eye,v['mid']))
            orient=dot(v['normal'],sight)
            thumb=view['marks'][name+'.thumb']
            pinky=view['marks'][name+'.little']
            view['hands'][name]=dict(side=v['side'],palm_dot=orient,
                    thumb_minus_little_xy=[thumb['x']-pinky['x'],thumb['y']-pinky['y']]
                    if thumb['x'] is not None and pinky['x'] is not None else None)
        for k,p in pts.items():
            m=view['marks'][k]
            if m['x'] is None:
                m.update(in_frame=False,light_blockers=shadow[k])
                continue
            sight=mul(view['forward'],-1) if ortho else unit(sub(eye,p))
            limit=m['depth'] if ortho else math.dist(p,eye)
            m['blockers']=sorted_hits(p,sight,limit,faces)
            m['light_blockers']=shadow[k]
            m['in_frame']=abs(m['x'])<=data['aspect'] and abs(m['y'])<=1
    return views,triangle_colors(mesh),lit

def sorted_hits(p,d,limit,faces):
    # A solid's near and far faces have the same ID. Preserve the first intersection.
    return list(dict.fromkeys(surface_hits(p,d,limit,faces)))

def check_link(link,view,lock,frame=None):
    fields={'schema','lock','view','scene','camera','note','guide','sha256'}
    if frame is not None:
        fields.add('frame_sha256')
        require(link.get('frame_sha256')==sha(frame), 'camera uses another canvas or layout')
    require(set(link)==fields and
        link['schema']=='shotdig.camera/1' and link['lock']==lock and link['view']==view and
        all(nonempty(link[k]) for k in ('note','camera','scene','guide')) and
        link['sha256']==sha({k:v for k,v in link.items() if k!='sha256'}),
        'camera link does not match this subject lock and view')

def binding(plan,scene_key,cam,guide):
    from develop import Studio,PLAN
    Studio().verify(plan,PLAN)
    view=plan['receipt']['shots'][0]['cards']['view']
    optical=unit(sub(xyz(cam['target']),xyz(cam['eye'])))
    # In the documented world convention, +Y is vertical. Only enforce exact-axis cards.
    if view['id'] in ('view.top','view.worm'):
        sign=1 if view['id']=='view.worm' else -1
        require(abs(optical[1]-sign)<1e-8, 'chosen card requires a vertical optical axis in Y-up coordinates')
    note=cam.get('note')
    require(nonempty(note),'state the expected visible changes in the selected camera note')
    link=dict(schema='shotdig.camera/1',lock=plan['characters']['sha256'],view=view,
              scene=scene_key,camera=guide['key'],note=note,guide=guide['sha256'])
    if 'frame' in plan:
        link['frame_sha256']=sha(plan['frame'])
    return {**link,'sha256':sha(link)}

def fitted(data,plan):
    if plan is None or 'frame' not in plan:
        return data
    from frame import aspect
    area=plan['frame']['box']
    cams={k:({**c,'gate':area} if area else c) for k,c in data['cameras'].items()}
    return {**data,'aspect':float(aspect(plan['frame']['canvas']['ratio'])),'cameras':cams}

def build(data,out,width=672,plan=None,pick=None,layers=None):
    data=fitted(data,plan)
    require(type(width) is int and 128<=width<=2400,'choose width 128 to 2400')
    require(.32<=number(data['aspect'])<=4,'aspect must be width / height')
    h=round(width/data['aspect'])
    require(h>=64 and h<=3000,'choose a height of 64 to 3000')
    require((plan is None and pick is None) or (plan is not None and pick in data['cameras']),
            'use both --plan and --camera with a valid camera name')
    scene_sha=sha(data)
    views,tris,light=analyze(data)
    guides={}
    payload={}
    for i,(k,view) in enumerate(views.items(),1):
        cam=data['cameras'][k]
        buf,areas=paint(tris,light,cam,view,width,h,layers)
        require(sum(areas.values())>0,'empty frame '+k)
        file=f'view-{i:02}.png'
        payload[file]=buf
        view['pixels']=areas
        guides[k]=dict(key=k,file=file,sha256=digest(buf),note=cam.get('note',''),outside=view['outside'])
    manifest=dict(schema='shotdig.block/1',scene=scene_sha,size=[width,h],guides=guides)
    if plan is not None:
        link=binding(plan,scene_sha,data['cameras'][pick],guides[pick])
    template=(Path(__file__).resolve().parents[1]/'assets/inspect.html').read_text('utf8')
    packed=dict(mesh=[[name,a,b,c,color] for name,a,b,c,color,n in tris],light=light,views=guides,aspect=data['aspect'])
    page=template.replace('/*SCENE*/',json.dumps(packed,ensure_ascii=False,separators=(',',':'),allow_nan=False)
                            .replace('<','\\u003c'))
    manifest.update(report=sha(views),viewer=digest(page.encode('utf8')))
    out.mkdir(parents=True,exist_ok=False)
    emit(data,out/'scene.json')
    emit(views,out/'projection.json')
    emit(manifest,out/'manifest.json')
    for name,buf in payload.items():
        (out/name).write_bytes(buf)
    if plan is not None:
        emit(link,out/'camera.json')
    (out/'inspect.html').write_bytes(page.encode('utf8'))
    return manifest

def verify(folder,plan=None):
    m=load(folder/'manifest.json')
    scene=load(folder/'scene.json')
    require(m['report']==sha(load(folder/'projection.json')) and
            m['viewer']==digest((folder/'inspect.html').read_bytes()),'projection or viewer changed')
    require(m['scene']==sha(scene) and set(scene['cameras'])==set(m['guides']),'scene changed')
    report=load(folder/'projection.json')
    for i,(k,cam) in enumerate(scene['cameras'].items(),1):
        file=f'view-{i:02}.png'
        require(m['guides'][k]==dict(key=k,file=file,note=cam.get('note',''),
                sha256=digest((folder/file).read_bytes()),outside=report[k]['outside']),'guide changed: '+k)
    if plan is not None:
        require(scene==fitted(scene,plan),'guide aspect or gate differs from plan')
        link=load(folder/'camera.json')
        k=link['camera']
        require(link==binding(plan,m['scene'],scene['cameras'][k],m['guides'][k]),'different camera lock')
        if 'camera' in plan['input']:
            require(plan['input']['camera']==link,'plan points to another guide')
    return m['scene']

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    subcmd=cli.add_subparsers(dest='task',required=True)
    demo=subcmd.add_parser('sample')
    demo.add_argument('template',choices=['figure','still','studio'])
    demo.add_argument('-o',type=Path,required=True)
    render=subcmd.add_parser('build')
    render.add_argument('scene',type=Path)
    render.add_argument('-o',type=Path,required=True)
    render.add_argument('--width',type=int,default=672)
    render.add_argument('--plan',type=Path)
    render.add_argument('--camera')
    check=subcmd.add_parser('verify')
    check.add_argument('folder',type=Path)
    check.add_argument('--plan',type=Path)
    a=cli.parse_args()
    if a.task=='sample':
        return emit(sample(a.template),a.o)
    plan=load(a.plan) if a.plan else None
    if a.task=='verify':
        print(verify(a.folder,plan))
        return
    m=build(load(a.scene),a.o,a.width,plan,a.camera)
    print(a.o/'inspect.html')
    for k,v in m['guides'].items():
        print(k,v['file'], '出框 '+', '.join(v['outside']) if v['outside'] else '')

if __name__=='__main__':
    try:
        main()
    except (ValueError,TypeError,ArithmeticError,KeyError,AttributeError,OSError,IndexError) as exc:
        sys.exit('block: '+str(exc))
