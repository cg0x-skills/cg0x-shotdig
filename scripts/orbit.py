"""Camera-only viewfinder. All posing, staging, lighting and performance precede this step."""
import sys
sys.dont_write_bytecode=True
import argparse, json, math, secrets, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from functools import lru_cache
from urllib.parse import urlsplit
import block
from solids import add,mul,assemble
from project import xyz,number,sub,unit,dot,cross,viewport
from shotdig import ROOT, canonical, digest, load, emit, require, nonempty
from orbit_demo import cases

STORE=Path('shotdig-camera')
NEAR=.01
GATE=[0,0,12,12]
VERSION='shotdig.orbit/1'
def freeze(scene,title,performance,plan=None,demo=False):
    require(nonempty(title) and nonempty(performance),'先记录已决定的动作、朝向、表情与情绪，静物记录摆法')
    if plan is not None:
        from develop import Studio,PLAN
        Studio().verify(plan,PLAN)
    stage=block.fitted({**scene,'cameras':{}},plan)
    stage.pop('cameras')
    stage.setdefault('aspect',21/9)
    if plan and 'frame' in plan:
        stage.pop('orbit_gate',None)
    require(.32<=number(stage['aspect'])<=4,'画幅比例须在 0.32 到 4 之间')
    pts,mesh,_=assemble(stage)
    require(pts,'需要世界坐标锚点')
    focus=stage.get('focus')
    if focus is None:
        focus=next((k for k in ['face','head','chest'] if k in pts),next(iter(pts)))
    require(focus in pts,'focus 必须是现有锚点')
    gate=((plan or {}).get('frame') or {}).get('box') or stage.get('orbit_gate') or GATE
    viewport(dict(gate=gate))
    item=dict(stage=stage,performance=performance,title=title,plan=plan,gate=gate,focus=focus,demo=demo)
    return dict(item,lock=block.sha(item))

def checked(item):
    require(item['lock']==block.sha({k:v for k,v in item.items() if k!='lock'}),'场景或表演记录已变化')
    return item

def camera(item,s):
    checked(item)
    require(set(s)=={'schema','lock','anchor','point','azimuth','elevation','radius','fov'} and
            s['schema']==VERSION and s['lock']==item['lock'],'机位与已定表演或场景不符')
    a,e,r,v=map(number,[s['azimuth'],s['elevation'],s['radius'],s['fov']])
    require(-180<=a<=180 and -90<=e<=90 and .03<=r<=1000 and 4<=v<=150,'机位参数越界')
    p=xyz(s['point'])
    if s['anchor'] is not None:
        marks,_,_=assemble(item['stage'])
        require(s['anchor'] in marks and math.dist(p,marks[s['anchor']])<1e-7,'锚点坐标不符')
    require(max(map(abs,p))<=1e5,'锚点过远')
    yaw,el=map(math.radians,(a,e))
    off=(math.sin(yaw)*math.cos(el),math.sin(el),math.cos(yaw)*math.cos(el))
    eye=add(p,mul(off,r))
    up=cross((math.cos(yaw),0,-math.sin(yaw)),mul(off,-1))
    gate=item['gate']
    cx,cy,zoom=viewport(dict(gate=gate))
    vfov=math.degrees(2*math.atan(zoom*math.tan(math.radians(v/2))))
    note=(f"光轴对准 {s['anchor'] or '自定点'}，落在画面左起 {cx:.1%}、上起 {cy:.1%}。"
          f"方位 {a:+.2f}°，镜头{'仰' if e<0 else '俯'}角 {abs(e):.2f}°，"
          f"机高 {eye[1]:.3f} m，锚距 {r:.3f} m，全幅垂直视场 {v:.2f}°。")
    return dict(eye=eye,target=p,up=up,fov=vfov,near=NEAR,gate=gate,note=note)

def scene_info(item):
    stage=item['stage']
    pts,tris,_=assemble(stage)
    vertices={}
    faces=[]
    for name,a,b,c,rgb,n in block.triangle_colors(tris):
        faces.append([name,*[vertices.setdefault(p,len(vertices)) for p in (a,b,c)],rgb,n])
    return dict(title=item['title'],lock=item['lock'],gate=item['gate'],aspect=stage['aspect'],
        marks=pts,focus=item['focus'],labels=stage.get('labels',{}),demo=item['demo'],
        performance=item['performance'],light=unit(xyz(stage['light'])),near=NEAR,
        vertices=list(vertices),faces=faces,version=VERSION)

def page(item=None):
    s=(ROOT/'assets/orbit.html').read_text('utf8')
    data=canonical(scene_info(item)).decode().replace('<','\\u003c') if item else 'null'
    return s.replace('/*APP*/',(ROOT/'assets/orbit.js').read_text('utf8')).replace('/*DATA*/',data)

def maps(out,layers,size,view):
    z=layers['z']
    labs=layers['labels']
    hi=max(z)
    lo=min(i for i in z if i>0)
    palette={name:tuple(bytes.fromhex(digest(name.encode())[:6])) for name in view['pixels']}
    colors={name:bytes(rgb) for name,rgb in palette.items()}
    colors[None]=bytes(3)
    levels=[bytes([i]*3) for i in range(256)]
    raw=b''.join(levels[0 if d<0 else 1+round(254*(d-lo)/(hi-lo)) if hi>lo else 255] for d in z)
    (out/'depth.png').write_bytes(block.png(*size,raw))
    (out/'parts.png').write_bytes(block.png(*size,b''.join(colors[x] for x in labs)))
    return dict(depth_m=[1/hi,1/lo],colors=palette)

def direct(item,s,cam,size,view,layers):
    w,h=size
    cx,cy,_=viewport(cam)
    x,y=math.floor(cx*w),math.floor(cy*h)
    idx=y*w+x
    first=layers['labels'][idx]
    front=1/layers['z'][idx] if first else None
    z=s['radius']
    axis=dict(pixel=[x,y],first=first,depth=front)
    lines=[cam['note'],'沿用定案的世界姿态、支撑与接触点、动作相位、表情、情绪和目光方向。只改变投影。']
    if first:
        lines.append(f'光轴最近表面为 {first}，轴深 {front:.3f} m。锚点可能在实体内部。')
    if cam['eye'][1]<0:
        lines.append('机位在世界零平面下方，核对地板是否实际建模及透视条件。')
    parts=[]
    for name,b in view['bounds_px'].items():
        i,j,k,l=b
        parts.append(dict(id=name,box=[i/w,j/h,k/w,l/h],area=view['pixels'][name]/(w*h)))
    parts.sort(key=lambda x:-x['area'])
    lines.append('可见轮廓包围框按左、上、右、下占全幅的百分比记录。')
    for part in parts:
        lines.append(part['id']+'  '+', '.join(f'{n:.1%}' for n in part['box'])+f"  可见面积 {part['area']:.2%}")
    marks={}
    for key,m in view['marks'].items():
        if m['x'] is None:
            marks[key]=dict(depth=m['depth'],xy=None)
            continue
        xy=[cx+(m['x']-(2*cx-1)*item['stage']['aspect'])*h/(2*w),.5-m['y']/2]
        marks[key]=dict(depth=m['depth'],xy=xy,scale=z/m['depth'])
    lines.append('标记位置为左起、上起。倍率指等长且平行画幅的线段相对锚点处的投影长度。标记可位于实体内部。')
    for key,m in marks.items():
        if m['xy'] is None:
            lines.append(f'{key}  近裁面后，无投影')
        else:
            x,y=m['xy']
            lines.append(f"{key}  {x:.1%}, {y:.1%}  轴深 {m['depth']:.3f} m  倍率 {m['scale']:.2f}×")
    return axis,parts,marks,'\n'.join(lines)+'\n'

def apply(item,s,out):
    cam=camera(item,s)
    scene=dict(item['stage'],cameras={'orbit':cam})
    layers={}
    manifest=block.build(scene,out,1008,layers=layers)
    size=manifest['size']
    view=load(out/'projection.json')['orbit']
    maps_info=maps(out,layers,size,view)
    axis,parts,marks,notes=direct(item,s,cam,size,view,layers)
    emit(item,out/'locked.json')
    emit(s,out/'selection.json')
    (out/'director.txt').write_bytes((item['performance']+'\n'+notes).encode())
    files={p.name:digest(p.read_bytes()) for p in out.iterdir() if p.is_file()}
    data=dict(schema='shotdig.orbit-result/1',lock=item['lock'],files=files,axis=axis,
              parts=parts,marks=marks,maps=maps_info,frame=size,mode='camera-only',
              plan_sha256=block.sha(item['plan']) if item['plan'] else None)
    emit(dict(data,sha256=block.sha(data)),out/'handoff.json')
    return cam['note']

def verify(folder,item=None):
    saved=checked(load(folder/'locked.json'))
    result=load(folder/'handoff.json')
    require(result.pop('sha256')==block.sha(result),'交接记录有改动')
    expected={'scene.json','selection.json','locked.json','director.txt','projection.json','manifest.json',
              'inspect.html','view-01.png','parts.png','depth.png'}
    require(set(result['files'])==expected and result['lock']==saved['lock'],'交接文件不完整')
    for k,v in result['files'].items():
        require(v==digest((folder/k).read_bytes()),'文件变更 '+k)
    if item is not None:
        require(saved['lock']==checked(item)['lock'],'不能把另一场表演的视角直接套用')
    block.verify(folder)
    cam=camera(saved,load(folder/'selection.json'))
    require(block.sha(load(folder/'scene.json'))==block.sha(dict(saved['stage'],cameras={'orbit':cam})),
            '原动作、场景或摄影机已变更')
    return cam['note']

@lru_cache(maxsize=1)
def demos():
    return {key:freeze(scene,title,text,demo=True) for key,scene,title,text in cases()}

def local_cases(store):
    result=dict(demos())
    for f in sorted((store/'cases').glob('*.json')):
        item=checked(load(f))
        require(f.stem==item['lock'],'题目编号不匹配')
        result[f.stem]=item
    return result

def saved_shots(store):
    return {p.parent.name:p.parent for p in sorted((store/'shots').glob('*/handoff.json'),reverse=True)}

def serve(store,port):
    mutex=threading.Lock()
    base='127.0.0.1:'+str(port)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def send(self,obj,status=200,mime='application/json'):
            b=obj if type(obj)==bytes else canonical(obj)
            self.send_response(status)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(b)))
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(b)
        def allowed(self):
            return self.headers.get('Host')==base and self.headers.get('Sec-Fetch-Site','none') in ['none','same-origin']
        def do_GET(self):
            path=urlsplit(self.path).path
            if path=='/health':
                return self.send(dict(ok=True,service='shotdig-orbit',version=VERSION))
            if path=='/' and self.headers.get('Host')==base:
                return self.send(page().encode(),200,'text/html; charset=utf-8')
            if not self.allowed():
                return self.send({},403)
            try:
                if path=='/cases':
                    return self.send([dict(id=k,title=v['title'],demo=v['demo']) for k,v in local_cases(store).items()])
                if path.startswith('/scene/'):
                    key=path[7:]
                    item=local_cases(store)[key]
                    info=scene_info(item)
                    info['saved']=[]
                    for name,folder in saved_shots(store).items():
                        shot=load(folder/'selection.json')
                        if shot['lock']==item['lock']:
                            info['saved'].append(dict(id=name,shot=shot))
                    return self.send(info)
                if path.startswith('/guide/'):
                    folder=saved_shots(store)[path[7:]]
                    return self.send((folder/'view-01.png').read_bytes(),200,'image/png')
                self.send({},404)
            except (KeyError,ValueError,OSError) as exc:
                self.send(dict(error=str(exc)),400)
        def do_POST(self):
            if not (self.allowed() and self.path=='/lock' and self.headers.get('Origin')=='http://'+base
                    and self.headers.get('Content-Type')=='application/json' and self.headers.get('X-Orbit')=='1'):
                return self.send({},403)
            if not mutex.acquire(False):
                return self.send(dict(error='另一镜正在保存，请稍后再试。'),409)
            try:
                n=int(self.headers.get('Content-Length','0'))
                require(0<n<=8192,'请求长度无效')
                data=json.loads(self.rfile.read(n))
                item=local_cases(store)[data['id']]
                sequence=max((int(k.split('-')[0]) for k in saved_shots(store) if k.split('-')[0].isdigit()),default=0)+1
                key=f'{sequence:010d}-'+secrets.token_hex(8)
                out=store/'shots'/key
                note=apply(item,data['shot'],out)
                verify(out,item)
                self.send(dict(id=key,note=note))
            except (KeyError,ValueError,TypeError,ArithmeticError,OSError,AttributeError,IndexError) as exc:
                msg='当前画面里没有可见物体，请调整机位或扩大视场。' if str(exc)=='empty frame orbit' else str(exc)
                self.send(dict(error=msg),400)
            finally:
                mutex.release()
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--store',type=Path,default=STORE)
    jobs=cli.add_subparsers(dest='task',required=True)
    jobs.add_parser('serve').add_argument('--port',type=int,default=8765)
    jobs.add_parser('latest').add_argument('--case')
    jobs.add_parser('sample').add_argument('-o',type=Path,required=True)
    for name in ['add','page','apply','verify']:
        p=jobs.add_parser(name)
        if name=='verify':
            p.add_argument('folder',type=Path)
            p.add_argument('--case')
            continue
        if name=='add':
            p.add_argument('scene',type=Path)
            p.add_argument('--title',required=True)
            p.add_argument('--performance',type=Path,required=True)
            p.add_argument('--plan',type=Path)
        else:
            p.add_argument('case')
            if name=='apply':
                p.add_argument('selection',type=Path)
            p.add_argument('-o',type=Path,required=True)
    a=cli.parse_args()
    if a.task=='serve':
        return serve(a.store,a.port)
    if a.task=='sample':
        return emit(demos()['walk']['stage'],a.o)
    if a.task=='add':
        item=freeze(load(a.scene),a.title,a.performance.read_text('utf-8-sig'),load(a.plan) if a.plan else None)
        scene_info(item)
        folder=a.store/'cases'
        folder.mkdir(parents=True,exist_ok=True)
        f=folder/(item['lock']+'.json')
        if not f.exists():
            emit(item,f)
        require(checked(load(f))==item,'题目已有同名文件')
        print(item['lock'])
        return
    item=local_cases(a.store)[a.case] if a.case else None
    if a.task=='page':
        with a.o.open('xb') as f:
            f.write(page(item).encode())
        return
    if a.task=='apply':
        print(apply(item,load(a.selection),a.o))
        return
    if a.task=='latest':
        a.folder=next((p for p in saved_shots(a.store).values()
                       if item is None or load(p/'selection.json')['lock']==item['lock']),None)
        require(a.folder,'本题还没有手动锁定的机位')
    if a.task in ['latest','verify']:
        print(verify(a.folder,item))
        print(a.folder.resolve())
        print('校准示例' if load(a.folder/'locked.json')['demo'] else '本题简模')

if __name__=='__main__':
    try:
        main()
    except (ValueError,TypeError,ArithmeticError,KeyError,AttributeError,OSError,IndexError) as exc:
        sys.exit('orbit: '+str(exc))
