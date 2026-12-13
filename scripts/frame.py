"""Canvas geometry and checks for new SHOTDIG drawings. No image resampling."""
from fractions import Fraction

DEFAULT = '21:9'


def options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--ratio', default='', metavar='W:H', help='new artwork defaults to 21:9')
    group.add_argument('--size', metavar='WIDTHxHEIGHT', help='exact pixel dimensions instead of a ratio')
    parser.add_argument('--composition', dest='requested_composition', help='explicit composition ID or user instructions')


def aspect(ratio):
    try:
        a, b = ratio.split(':')
        for x in (a,b):
            if not x.replace('.', '', 1).isdecimal() or Fraction(x) <= 0:
                raise ValueError
        return Fraction(a) / Fraction(b)
    except (ValueError, ZeroDivisionError, AttributeError):
        raise ValueError('ratio must be two positive numbers, e.g. 21:9 or 2.35:1') from None


def canvas(ratio='', size=None):
    if size is not None:
        if ratio or not isinstance(size, str):
            raise ValueError('supply a ratio or a pixel size, never both')
        parts = size.lower().replace('×','x').split('x')
        if len(parts) != 2 or not all(x.isdecimal() and int(x)>0 for x in parts):
            raise ValueError('size must be positive WIDTHxHEIGHT pixels')
        w,h = map(int,parts)
        r = Fraction(w,h)
        ratio = DEFAULT if r == aspect(DEFAULT) else f'{r.numerator}:{r.denominator}'
        return dict(ratio=ratio,pixels=[w,h])
    if ratio == '':
        ratio = DEFAULT
    aspect(ratio)
    return dict(ratio=ratio,pixels=None)


def repeat(receipt):
    if 'canvas' not in receipt:
        return dict(framing=False,ratio=receipt['ratio'])
    pixels = receipt['canvas']['pixels']
    if pixels is None:
        return dict(ratio=receipt['ratio'])
    return dict(size='{}x{}'.format(*pixels))


def validate(box):
    if not (isinstance(box,list) and len(box)==4 and all(type(n) is int for n in box)
            and 0<=box[0]<box[2]<=12 and 0<=box[1]<box[3]<=12):
        raise ValueError('invalid composition box')


def pct(n):
    return f'{100*n/12:.2f}'.rstrip('0').rstrip('.') + '%'


def compose(target, card):
    ratio = target['ratio']
    pixels = target['pixels']
    spec = ratio + ('，{}×{} px'.format(*pixels) if pixels else '')
    text = f"画幅 {spec}。{card['cue']}"
    box = card.get('box')
    if box is not None:
        x,y,r,b = box
        text += f'从画面左上量，主体限于横向 {pct(x)}–{pct(r)}、纵向 {pct(y)}–{pct(b)}。'
    return dict(canvas=target,composition=card['id'],box=box,prompt=text)


def continuity(frame):
    """Separate placement guides from visible edges, without mutating sealed plans."""
    box = frame.get('box')
    edges = {}
    if box is not None:
        validate(box)
        for side, value, outer in zip(('left','top','right','bottom'),box,(0,0,12,12)):
            if value != outer:
                edges[side] = pct(value)
    return dict(
        interior_limits=edges,
        ground='先说明整幅共用的底色、材料或环境，再说明它怎样从安静处延伸到主体周围与轮廓间隙。纯色可完全均匀。',
        placement=('上述内限只用于放置主形。让轮廓自然收住，背景跨过内限。不要沿内限齐切主体、结束纹理或起一整条画带。'
                   if edges else '按原构图确定空处与遮挡，不额外制造边框或留空带。'),
        review='独立看缩图和原幅。哪里像底图断开或没有加载完？硬边有什么遮挡、材料或设计依据？单独记录所见，位置合格不能代替目验。')


def measure(frame, width, height, bounds=None):
    target = frame['canvas']
    actual = [width,height]
    report = dict(target=target,actual=actual,ratio_ok=Fraction(width,height)==aspect(target['ratio']),
                  size_ok=target['pixels'] in (None,actual),box_ok=None)
    box=frame['box']
    if box:
        left,top,right,bottom = limits = [round(n*d/12) for n,d in zip(box,actual*2)]
        report['allowed_px']=limits
    if bounds is not None:
        x,y,r,b=bounds
        if not 0<=x<r<=width or not 0<=y<b<=height:
            raise ValueError('supply a valid subject rectangle in image pixels')
        report['observed_px']=list(bounds)
        if box:
            report['box_ok']=left<=x and top<=y and r<=right and b<=bottom
            report['span_fraction'] = [(r-x)/max(1,right-left),(b-y)/max(1,bottom-top)]
    return report
