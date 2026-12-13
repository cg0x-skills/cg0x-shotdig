"""SHOTDIG · optional lettering. No inferred text, font matching or changes to a draw."""
import argparse
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True
import develop as dev
import shotdig as sd
from shotdig import require, nonempty, load, emit

BRIEF = 'shotdig.copy/1'
LOCK = 'shotdig.letter/1'
ART = ('first', 'protect', 'rhythm', 'medium', 'contrast', 'rejected', 'proof')
STYLE = ('font', 'size', 'weight', 'italic', 'tracking', 'x', 'y', 'anchor', 'rotate', 'color')


def context(plan=None, draw=None, number=None, image=None):
    require(plan or draw or image, 'provide a plan, numbered draw or original image')
    require(not (plan and draw), 'use one drawing record')
    require(bool(draw) == (number is not None), '--number is required only for --draw')
    result = {}
    if image:
        blob = Path(image).read_bytes()
        require(blob, 'empty source')
        result['image_sha256'] = sd.digest(blob)
        if blob.startswith(sd.PNG):
            _, _, tag, info = next(sd.png_chunks(blob))
            require(tag==b'IHDR' and len(info)==13,'invalid PNG header')
            result['pixels'] = [int.from_bytes(info[j:j+4],'big') for j in (0,4)]
    if plan or draw:
        studio = dev.Studio()
        if plan:
            src = load(plan)
            result['plan_sha256'] = studio.verify(src, dev.PLAN)
            result['form'] = src['characters']['cast']['form']
            for key in ('palette', 'frame', 'layout', 'staging', 'finish', 'transfer'):
                if key in src:
                    result[key] = src[key]
            receipt, number = src['receipt'], 1
        else:
            receipt = load(draw)
        result['receipt_sha256'] = sd.verify(studio.deck, receipt)
        result['ratio'] = receipt['ratio']
        result['shot'] = sd.getshot(receipt, number)
    return result


def brief(request, lines, src, explicit=False):
    require(explicit is True and nonempty(request), 'explicit user request for visible text required')
    require(isinstance(lines, list) and lines, 'supply an ordered list of text lines')
    for line in lines:
        require(set(line) == {'text', 'role', 'origin'} and
                line['origin'] in ('literal', 'commissioned') and nonempty(line['role']) and
                nonempty(line['text']) and line['text'].splitlines() == [line['text']] and
                all(c.isprintable() or ord(c) >= 160 for c in line['text']),
                'one printable line per entry, preserve the original text')
    return dev.seal(dict(schema=BRIEF, explicit=True, request=request, lines=lines, source=src))


def num(x, lo, hi):
    return type(x) in (int, float) and lo <= x <= hi


def lock(b, design):
    require(b == brief(b['request'], b['lines'], b['source'], b['explicit']), 'copy has changed')
    require(set(design) == {*ART, 'canvas', 'settings'} and dev.texts(design, ART),
            'incomplete art direction')
    w, h = design['canvas']
    require(all(type(i) is int and i > 0 for i in (w, h)), 'positive pixel dimensions required')
    if 'pixels' in b['source']:
        require(b['source']['pixels']==design['canvas'], 'layer must match the original pixel grid')
    settings = design['settings']
    require(isinstance(settings, list) and len(settings) == len(b['lines']), 'one setting per line')
    for item in settings:
        how = item['route']
        require(how in ('paint', 'layer') and dev.texts(item, ('place', 'hand', 'ink')),
                'specify route, position, letterforms and material')
        require(set(item) == {'route', 'place', 'hand', 'ink'} | ({'style'} if how == 'layer' else set()),
                'copy lives in the brief only, style is for separate layers')
        if how == 'paint':
            continue
        v = item['style']
        if 'paper' in v:
            paper = v['paper']
            require(set(paper) == {'grain_px', 'loss'} and num(paper['grain_px'], 1, 64)
                    and num(paper['loss'], 0, 1), 'invalid paper texture')
        require(set(v) - {'paper'} == set(STYLE) and nonempty(v['font']) and num(v['size'], .01, max(w,h)*2)
                and num(v['weight'], 1, 1000) and type(v['italic']) is bool
                and num(v['tracking'], -1, 3) and num(v['rotate'], -360, 360)
                and v['anchor'] in ('start', 'middle', 'end') and num(v['x'], 0, w) and num(v['y'], 0, h),
                'invalid type or baseline settings')
        if v['rotate']==0:
            require(not (v['x']==w and v['anchor']=='start' or v['x']==0 and v['anchor']=='end'),
                    'baseline begins outside the canvas')
        c = v['color']
        require(isinstance(c, str) and len(c)==7 and c[0]=='#' and
                all(k in '0123456789abcdefABCDEF' for k in c[1:]), 'expected #RRGGBB')
    return dev.seal(dict(schema=LOCK, brief=b, design=design))


def documents(record):
    d = record['design']
    w, h = d['canvas']
    svg = ET.Element('svg', xmlns='http://www.w3.org/2000/svg', width=str(w), height=str(h),
                     viewBox=f'0 0 {w} {h}')
    handoff = []
    layer = []
    for line, item in zip(record['brief']['lines'], d['settings']):
        position = item['place']
        notes = '　'.join((position, item['hand'], item['ink']))
        if item['route'] == 'paint':
            handoff.append('按下述位置与笔触写下一行原文。'+notes+'\n'+line['text'])
            continue
        v = item['style']
        anchor = {'start':'起点','middle':'中点','end':'终点'}[v['anchor']]
        handoff.append(f"为后期排字留净面，此处不写字、不做占位符。以 {w} × {h} 画布为准，"
                       f"基线{anchor}在 ({v['x']}, {v['y']})，字号 {v['size']} px，顺时针 {v['rotate']}°。")
        layer.append(notes+'\n'+line['text'])
        x, y = v['x'], v['y']
        attr = {'x':x, 'y':y, 'text-anchor':v['anchor'], 'font-family':v['font'],
                'letter-spacing':str(v['tracking'])+'em', 'font-size':v['size'],
                'font-weight':v['weight'], 'font-style':'italic' if v['italic'] else 'normal',
                'fill':v['color'], 'transform':f"rotate({v['rotate']} {x} {y})",
                'xml:space':'preserve', 'style':'white-space:pre'}
        if 'paper' in v:
            paper = v['paper']
            ident = 'paper'+str(len(layer))
            grain = ET.SubElement(svg, 'filter', id=ident, x='-20%', y='-40%', width='140%', height='180%')
            ET.SubElement(grain,'feTurbulence',type='fractalNoise', numOctaves='3', seed='17',
                          baseFrequency=str(1/paper['grain_px']), result='pulp')
            # Only vary alpha within the glyph. Leave the colour and surrounding art untouched.
            loss = paper['loss']
            ET.SubElement(grain,'feColorMatrix',type='matrix', result='tooth',
                          values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  '+str(3*loss)+' 0 0 0 '+str(1-1.7*loss))
            ET.SubElement(grain,'feComposite',{'in':'SourceGraphic','in2':'tooth','operator':'in'})
            attr['filter'] = 'url(#'+ident+')'
        ET.SubElement(svg, 'text', {k:str(a) for k,a in attr.items()}).text = line['text']
    handoff.append('其余位置不添加文字、签名与水印。')
    files = {'painter.txt':'\n'.join(handoff)+'\n'}
    if len(layer)==len(d['settings']) and 'image_sha256' in record['brief']['source']:
        del files['painter.txt']
    if layer:
        files['layer.svg'] = ET.tostring(svg, encoding='unicode')+'\n'
        ET.fromstring(files['layer.svg'])
        files['finish.txt'] = '\n'.join(layer)+'\n'
    return files


def save(directory, record):
    bodies = documents(record)
    directory.mkdir(parents=True, exist_ok=False)
    emit(record, directory/'letter.json')
    for name, body in bodies.items():
        with (directory/name).open('x', encoding='utf8', newline='\n') as f:
            f.write(body)


def verify(directory, src, b, transcript=None):
    record = load(directory/'letter.json')
    require(b['source'] == src, 'different plan, shot or original')
    require(sd.canonical(record) == sd.canonical(lock(b,record['design'])), 'different copy or design')
    files = documents(record)
    for name, body in files.items():
        require((directory/name).read_bytes() == body.encode(), name+' changed')
    for name in ('layer.svg','finish.txt','painter.txt'):
        require((directory/name).exists() == (name in files), 'unexpected '+name)
    if transcript is not None:
        require(transcript == [row['text'] for row in b['lines']], 'readback differs from intended text')
    return dict(sha256=record['sha256'], lines=len(b['lines']), files=list(files),
                transcript_checked=transcript is not None)


def main():
    cli = argparse.ArgumentParser(description='SHOTDIG · 按委托排字')
    sub = cli.add_subparsers(dest='cmd', required=True)
    start = sub.add_parser('brief')
    start.add_argument('--explicit', action='store_true', required=True)
    start.add_argument('--request', type=Path, required=True)
    start.add_argument('--copy', type=Path, required=True)
    make = sub.add_parser('lock')
    make.add_argument('--design', type=Path, required=True)
    check = sub.add_parser('verify')
    check.add_argument('folder', type=Path)
    check.add_argument('--transcript', type=Path)
    for p in (make, check):
        p.add_argument('--brief', type=Path, required=True)
    for p in (start, make):
        p.add_argument('-o', '--out', type=Path, required=True)
    for p in (start, check):
        p.add_argument('--plan', type=Path)
        p.add_argument('--draw', type=Path)
        p.add_argument('--number', type=int)
        p.add_argument('--image', type=Path)
    a = cli.parse_args()
    if a.cmd == 'lock':
        return save(a.out, lock(load(a.brief), load(a.design)))
    src = context(a.plan, a.draw, a.number, a.image)
    if a.cmd == 'brief':
        return emit(brief(sd.read(a.request),load(a.copy),src,a.explicit),a.out)
    transcript = load(a.transcript) if a.transcript else None
    require(not a.transcript or isinstance(transcript, list), 'expected an array of transcribed lines')
    emit(verify(a.folder,src,load(a.brief),transcript))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as e:
        sys.exit(f'SHOTDIG lettering: {e}')
