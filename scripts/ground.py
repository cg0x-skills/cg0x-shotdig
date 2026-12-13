"""D65 sRGB swatch studies. Work only with named samples, never edit the artwork."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path

WHITE = (0.9504559270516716, 1.0, 1.0890577507598784)
XYZ = ((.4123907992659595, .357584339383878, .1804807884018343),
       (.2126390058715104, .715168678767756, .0721923153607337),
       (.0193308187155919, .119194779794626, .9505321522496606))
RGB = ((3.2409699419045226, -1.537383177570094, -.4986107602930034),
       (-.9692436362808796, 1.8759675015077202, .0415550574071756),
       (.0556300796969937, -.2039769588889765, 1.0569715142428786))
D = 6/29


def multiply(m, p):
    return [sum(a*b for a, b in zip(row, p)) for row in m]


def decode(c):
    return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4


def encode(c):
    return 12.92*c if c <= .0031308 else 1.055*c**(1/2.4)-.055


def checked_hex(s):
    if (not isinstance(s, str) or len(s) != 7 or s[0] != '#' or
            any(ch not in '0123456789abcdefABCDEF' for ch in s[1:])):
        raise ValueError('Use #RRGGBB for each sRGB swatch.')
    return s.upper()


def lch(s):
    c = bytes.fromhex(checked_hex(s)[1:])
    xyz = multiply(XYZ, [decode(t/255) for t in c])
    x, y, z = [q**(1/3) if q > D**3 else q/(3*D*D)+4/29
               for q in (v/w for v, w in zip(xyz, WHITE))]
    a, b = 500*(x-y), 200*(y-z)
    chroma = math.hypot(a,b)
    return 116*y-16, chroma, math.degrees(math.atan2(b,a)) % 360 if chroma > 1e-5 else None


def linear_rgb(light, chroma, hue):
    t = math.radians(hue)
    y = (light+16)/116
    xf = [y+chroma*math.cos(t)/500, y, y-chroma*math.sin(t)/200]
    return multiply(RGB, [(v**3 if v>D else 3*D*D*(v-4/29))*w
                          for v,w in zip(xf, WHITE)])


def render(light, chroma, hue):
    """Hold lightness and hue, reduce chroma only when outside the display gamut."""
    def inside(c):
        return all(-1e-9 <= v <= 1+1e-9 for v in linear_rgb(light,c,hue))
    used = chroma
    if not inside(chroma):
        lo, hi = 0., chroma
        for _ in range(32):
            mid = (lo+hi)/2
            if inside(mid):
                lo = mid
            else:
                hi = mid
        used = lo
    code = '#' + ''.join(f'{round(255*encode(max(0,min(1,v)))):02X}'
                         for v in linear_rgb(light,used,hue))
    return code, round(used,5)


def midgap(angles):
    """Midpoint of the largest circular gap. In a tie, take the first sorted arc."""
    points = sorted(angles)
    if not points:
        raise ValueError('Choose chromatic samples or supply explicit alternatives.')
    a,b = max(zip(points,points[1:]+[points[0]+360]),key=lambda p:p[1]-p[0])
    return ((a+b)/2) % 360


def require(obj, *keys):
    for key in keys:
        if not isinstance(obj.get(key),str) or not obj[key].strip():
            raise ValueError('Missing text field: '+key)


def record(color):
    L,C,H = lch(color)
    return dict(hex=checked_hex(color), L=round(L,5), C=round(C,5),
                h=None if H is None else round(H,5))


def study(brief):
    require(brief,'goal','scope','basis','areas','rule','method')
    samples = brief['samples']
    if not isinstance(samples, dict) or not samples:
        raise ValueError('Provide named subject samples.')
    for v in samples.values():
        require(v,'name','hex')
    values = {k:lch(v['hex']) for k,v in samples.items()}
    alternatives = {}
    if brief['method'] == 'gap':
        lo, hi = values[brief['dark']][0], values[brief['light']][0]
        keys = brief['hues']
        if lo >= hi or not isinstance(keys,list) or not keys:
            raise ValueError('Need ordered lightness anchors and a set of named hue anchors.')
        if any(values[key][2] is None for key in keys+[brief['dark']]):
            raise ValueError('Hue undefined for neutrals. Use explicit mode or colored anchors.')
        L, C = (lo+hi)/2, values[brief['chroma']][1]
        if C < 1e-5:
            raise ValueError('Use a chromatic reference or explicit mode.')
        H = values[brief['dark']][2]
        for name, hue, amount in [('gap',midgap([values[k][2] for k in keys]),C),
                                  ('opposite',(H+180)%360,C),('same',H,C),('neutral',0,0)]:
            code,used = render(L,amount,hue)
            alternatives[name] = {**record(code), 'requested':[round(L,5),round(amount,5),
                                  round(hue,5) if amount else None], 'gamut_C':used}
    elif brief['method'] in ('explicit','fixed'):
        options = brief['options']
        if not isinstance(options,dict) or not options:
            raise ValueError('Supply named colors.')
        if (brief['method']=='fixed') != (len(options)==1):
            raise ValueError('Use fixed for one prescribed ground and explicit for comparisons.')
        alternatives = {k:record(v) for k,v in options.items()}
    else:
        raise ValueError('method: gap, explicit, or fixed')
    for value in alternatives.values():
        ll, _, hh = lch(value['hex'])
        value['deltas'] = {k:dict(dL=round(abs(ll-l),4),dh=None if h is None or hh is None
                                  else round(abs((hh-h+180)%360-180),4))
                           for k,(l,_,h) in values.items()}
    return {'schema':'shotdig.ground-study/1','intent':brief,
            'samples':{k:record(v['hex']) for k,v in samples.items()},'options':alternatives}

def digest(item):
    return hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=False,
                                     separators=(',',':'),allow_nan=False).encode()).hexdigest()


def seal(data, pick, why, cost, source=None):
    if data != study(data['intent']) or pick not in data['options']:
        raise ValueError('Changed comparison or invalid choice. Rebuild the study.')
    lock = dict(schema='shotdig.ground/1', study=data, pick=pick, color=data['options'][pick]['hex'],
                why=why, cost=cost, source_sha256=source)
    require(lock,'why','cost')
    return {**lock,'sha256':digest(lock)}


def verify(data, source=None):
    obj = data.copy()
    if obj.pop('sha256') != digest(obj) or obj['schema'] != 'shotdig.ground/1':
        raise ValueError('Ground decision checksum failed.')
    st = study(obj['study']['intent'])
    if obj['study'] != st or st['options'][obj['pick']]['hex'] != obj['color']:
        raise ValueError('Inconsistent selection.')
    if source is not None and obj['source_sha256'] != source:
        raise ValueError('Wrong source image.')
    return obj['color']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='task', required=True)
    for command in ('study','lock','verify','audit'):
        p = sub.add_parser(command)
        p.add_argument('input', type=Path)
        if command != 'verify':
            p.add_argument('-o',type=Path,required=True)
        if command != 'study':
            p.add_argument('--source',type=Path)
        if command == 'lock':
            for name in ('pick','why','cost'):
                p.add_argument('--'+name,required=True)
        if command == 'audit':
            p.add_argument('--observed',required=True)
            p.add_argument('--note',required=True)
    a = parser.parse_args()
    data = json.loads(a.input.read_text(encoding='utf-8-sig'))
    src = getattr(a,'source',None)
    sha = hashlib.sha256(src.read_bytes()).hexdigest() if src else None
    if a.task == 'study':
        result = study(data)
    elif a.task == 'lock':
        result = seal(data,a.pick,a.why,a.cost,sha)
    else:
        target = verify(data,sha)
        if a.task == 'verify':
            print(target)
            return
        observed = checked_hex(a.observed)
        result = dict(schema='shotdig.ground-audit/1',lock=data['sha256'],target=record(target),
                      observed=record(observed),note=a.note,
                      signed_dL=round(lch(observed)[0]-lch(target)[0],4))
        require(result,'note')
    encoded = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
    with a.o.open('x',encoding='utf-8',newline='\n') as f:
        f.write(encoded+'\n')
    print(result.get('color', result['schema']))


if __name__ == '__main__':
    try:
        main()
    except (OSError,KeyError,ValueError,TypeError,AttributeError) as e:
        raise SystemExit(f'ground: {e}') from None
