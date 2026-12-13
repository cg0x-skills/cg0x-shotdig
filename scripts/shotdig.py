from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import struct
import sys
import zlib
from pathlib import Path

sys.dont_write_bytecode = True
import frame as fr

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / 'assets' / 'deck.json'
BASE = ('view', 'move', 'beat', 'render', 'style', 'mood')
MEDIA = ('physical', 'digital')
MODES = ('auto', *MEDIA, 'dual')
KINDS = ('person','object','scene','mixed')
SCHEMA = 'shotdig/1'
DECK_DIGEST = '9e7db17ad6075111ab22003ba1ba3b1293d6e8f98be8a8b84843f9f2cd9006dd'
COMPOSITION_DIGEST = '58e323c61715deda25b1abc9bef1dd85b9cf8ffc64462d6e69c9e99f6ab953b2'
EXTRA = 'composition'
RHETORIC = 'rhetoric'
RHETORIC_DIGEST = 'fc2f5502b440a2b19b79c28ec8d5c3e2ce62dca0a1efd5a5a349f5fa69306662'
ALL_AXES = (*BASE, EXTRA, RHETORIC, *MEDIA)
PNG = b'\x89PNG\r\n\x1a\n'
KEY = b'SHOTDIG\x00\x00\x00\x00\x00'


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def canonical(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def read(path):
    return Path(path).read_text(encoding='utf-8-sig')


def load(path):
    return json.loads(read(path))


def emit(data, path=None):
    s = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8', newline='\n') as out:
            out.write(s)
    else:
        sys.stdout.write(s)


class Deck:
    def __init__(self, data):
        self.comp_hash=COMPOSITION_DIGEST
        self.data = data
        self.sha = digest(canonical(data))
        require(self.sha == DECK_DIGEST, 'deck does not match this edition')
        self.pools = data['pools']
        require(set(self.pools) == set((*BASE, *MEDIA)), 'unexpected pool keys')
        self.supplement = load(DECK.parent / 'composition.json')
        require(digest(canonical(self.supplement)) == self.comp_hash, 'composition library differs')
        self.rhetoric = load(ROOT / 'assets' / 'rhetoric.json')
        require(digest(canonical(self.rhetoric)) == RHETORIC_DIGEST, 'visual rhetoric library differs')
        self.pools = {**self.pools, EXTRA:self.supplement['pool'], RHETORIC:self.rhetoric}
        self.tiers = [[] for _ in self.rhetoric['weights']]
        require(sum(self.rhetoric['weights']) == 100, 'invalid rhetoric weights')
        self.index = {}
        for axis, pool in self.pools.items():
            require(nonempty(pool['title']) and nonempty(pool['rule']) and pool['cards'],
                    'empty pool ' + axis)
            for row in pool['cards']:
                fields = {'id', 'name'} if axis == 'mood' else {'id', 'name', 'cue'}
                if axis == EXTRA:
                    fr.validate(row['box'])
                    fields.add('box')
                if axis == RHETORIC:
                    fields.update(('family','level'))
                    level = row['level']
                    require(type(level) is int and 0 <= level < len(self.tiers), 'invalid rhetoric level')
                    self.tiers[level].append(row)
                require(set(row) == fields and all(nonempty(row[k]) for k in fields - {'level','box'}),
                        'invalid card in ' + axis)
                key = row['id']
                require(key.partition('.')[0] == axis and key.partition('.')[2] and key not in self.index,
                        'invalid or duplicate card ID ' + key)
                self.index[key] = row
        require(all(self.tiers), 'empty rhetoric level')

    def composition_lock(self, text):
        if text is None:
            return {}
        require(nonempty(text),'empty composition')
        if text.partition('.')[0]==EXTRA and '.' in text:
            return self.locks([text])
        return self.locks([],[(EXTRA,'指定构图',text)])

    def locks(self, ids, custom=()):
        fixed = {}
        for key in ids:
            require(key in self.index, 'unknown id ' + key)
            axis = key.partition('.')[0]
            require(axis not in fixed, 'two choices on ' + axis)
            fixed[axis] = self.index[key]
        for axis, name, cue in custom:
            require(axis in self.pools and axis not in fixed and nonempty(name), 'invalid manual axis ' + axis)
            card = {'id': 'manual.' + axis, 'name': name}
            if axis != 'mood':
                require(nonempty(cue), 'manual cards need a visible cue')
                card['cue'] = cue
            else:
                require(cue == '', 'a mood is only a word')
            fixed[axis] = card
        return fixed


def position(seed, stream, counter, length):
    """One independent stream per pool. Rejection sampling avoids modulo bias."""
    limit = 2**32 - 2**32 % length
    retry = 0
    while True:
        msg = canonical([SCHEMA, seed, stream, counter, retry])
        n = int.from_bytes(hashlib.sha256(msg).digest()[:4], 'big')
        if n < limit:
            return n % length
        retry += 1


def rhetoric_card(deck, seed, index, bags):
    # Repeated intensities are allowed. Only the within-tier deck cycles.
    x = position(seed, RHETORIC + '/level', index, 100)
    for level, weight in enumerate(deck.rhetoric['weights']):
        if x < weight:
            if not bags[level]:
                bags[level] = deck.tiers[level].copy()
            i = position(seed, RHETORIC + '/card/' + str(level), index, len(bags[level]))
            return bags[level].pop(i)
        x -= weight
    raise ValueError('invalid rhetoric weights')


def draw(deck, *, seed, count=1, mode='auto', fixed=None, subject='', brief='', ratio='',
         origin='seed', parent=None, kind='person', composition=True, rhetoric=True,
         framing=True, size=None, series=None):
    require(framing is True, 'a framed draw is required')
    require(kind in KINDS, 'unexpected subject kind')
    require(type(count) is int and 1 <= count <= 1000, 'count must be 1 to 1000')
    require(mode in MODES, 'invalid mode')
    require(all(isinstance(x, str) for x in (subject, brief, ratio)), 'expected text in subject, brief and ratio')
    fixed = dict(fixed or {})
    # A fixed medium selects its own channel. Two fixed media imply a two-step transfer.
    selected = [a for a in MEDIA if a in fixed]
    channel = mode
    if mode == 'auto' and selected:
        channel = selected[0] if len(selected) == 1 else 'dual'
    require(channel == 'dual' or not selected or selected == [channel], 'medium conflicts with mode')
    if parent is not None:
        require(set(parent) == {'number', 'sha256', 'inherited'} and
                type(parent['number']) is int and parent['number'] >= 1 and
                isinstance(parent['sha256'], str) and len(parent['sha256']) == 64 and
                isinstance(parent['inherited'], list) and
                sorted(set(parent['inherited'])) == parent['inherited'] and
                set(parent['inherited']) <= set(fixed), 'invalid parent receipt')
    require(type(composition) is bool, 'invalid composition setting')
    use_composition = composition or EXTRA in fixed
    base = (*BASE, EXTRA) if use_composition else BASE
    require(type(rhetoric) is bool, 'invalid rhetoric setting')
    use_rhetoric = rhetoric or RHETORIC in fixed
    if use_rhetoric:
        base = (*base, RHETORIC)
    require(type(framing) is bool, 'invalid frame setting')
    meta = {}
    if framing:
        target = fr.canvas(ratio,size)
        ratio = target['ratio']
        require(use_composition, 'artwork needs one composition')
        meta = dict(canvas=target)
        if series is not None:
            require(set(series)=={'seed','number'} and type(series['number']) is int
                    and series['number']>0 and nonempty(series['seed']) and
                    count==1 and EXTRA not in fixed, 'invalid composition series')
            meta['series']=series
    tier_bags = [[] for _ in deck.tiers]
    if len(fixed) == len(base) + (2 if channel == 'dual' else 1):
        origin, seed = 'fixed', ''
    else:
        require(nonempty(seed) and origin in ('random', 'seed'), 'invalid seed or origin')
    first = position(seed, 'channel', 0, 2) if channel == 'auto' else 0
    bags = {a: [] for a in deck.pools}
    cursors = dict.fromkeys(deck.pools, 0)

    def deal(axis):
        if axis in fixed:
            return fixed[axis]
        if axis == EXTRA and series is not None:
            # A numbered assignment can replay its place in the common bag in isolation.
            bag=list(deck.pools[axis]['cards'])
            i=series['number']-1
            for j in range(i-i%len(bag),i+1):
                chosen=bag.pop(position(series['seed'],axis,j,len(bag)))
            return chosen
        if axis == RHETORIC:
            cursors[axis] += 1
            return rhetoric_card(deck, seed, cursors[axis]-1, tier_bags)
        if not bags[axis]:
            bags[axis] = list(deck.pools[axis]['cards'])
        idx = position(seed, axis, cursors[axis], len(bags[axis]))
        cursors[axis] += 1
        return bags[axis].pop(idx)

    shots = []
    for i in range(count):
        m = MEDIA[(first + i) % 2] if channel == 'auto' else channel
        axes = (*base, *MEDIA) if m == 'dual' else (*base, m)
        cards={k:deal(k) for k in axes}
        shot={'number': i + 1, 'channel': m, 'cards':cards}
        shots.append(shot)
    return {'schema': SCHEMA, 'version': deck.data['version'], 'deck_sha256': deck.sha,
            **({'composition_sha256': deck.comp_hash} if use_composition else {}),
            **({'rhetoric_sha256': RHETORIC_DIGEST} if use_rhetoric else {}),
            'seed': seed, 'origin': origin, 'mode': mode, 'fixed': fixed, 'parent': parent,
            'subject': {'kind': kind, 'text': subject}, 'brief': brief, 'ratio': ratio,
            **meta, 'shots': shots}


def verify(deck, slip):
    require('canvas' in slip, 'missing canvas')
    require(slip['schema'] == SCHEMA and slip['deck_sha256'] == deck.sha,
            'deck mismatch; keep the original receipt and use the matching deck')
    ids, custom = [], []
    for axis, card in slip['fixed'].items():
        if card['id'] == 'manual.' + axis:
            custom.append((axis, card['name'], card.get('cue', '')))
        else:
            ids.append(card['id'])
    replay = draw(deck, count=len(slip['shots']), seed=slip['seed'], mode=slip['mode'],
                  rhetoric='rhetoric_sha256' in slip, composition='composition_sha256' in slip, fixed=deck.locks(ids, custom), subject=slip['subject']['text'], kind=slip['subject']['kind'],
                  brief=slip['brief'], **fr.repeat(slip), series=slip.get('series'), origin=slip['origin'], parent=slip['parent'])
    require(canonical(replay) == canonical(slip), 'receipt does not replay exactly')
    return digest(canonical(slip))


def getshot(slip, number):
    require(type(number) is int and 1 <= number <= len(slip['shots']), 'shot number is out of range')
    return slip['shots'][number - 1]


def ticket(deck, slip, number):
    """Carry the original draw parameters and chosen position without copying all shots."""
    sha = verify(deck, slip)
    selected = getshot(slip, number)
    return {'schema': 'shotdig.ticket/1', 'number': number, 'count': len(slip['shots']),
            'input': {k: v for k, v in slip.items() if k != 'shots'}, 'receipt_sha256': sha,
            'shot_sha256': digest(canonical(selected))}


def replay(deck, transfer):
    require(transfer['schema'] == 'shotdig.ticket/1', 'expected a SHOTDIG ticket')
    require('shot_sha256' in transfer, 'missing selected hand checksum; use the original batch or export the ticket again')
    d = transfer['input']
    s = draw(deck, seed=d['seed'], origin=d['origin'], count=transfer['count'],
             subject=d['subject']['text'], kind=d['subject']['kind'], brief=d['brief'], **fr.repeat(d), series=d.get('series'),
             mode=d['mode'], fixed=d['fixed'], parent=d['parent'], composition='composition_sha256' in d, rhetoric='rhetoric_sha256' in d)
    require(canonical(ticket(deck, s, transfer['number'])) == canonical(transfer),
            'ticket and receipt differ; keep the original')
    return s


def change(deck, slip, number, axes, seed, origin='seed', ids=(), mode='auto', custom=()):
    parent = verify(deck, slip)
    shot = getshot(slip, number)
    replaced = deck.locks(ids, custom)
    free = set(axes) | set(replaced)
    require(free <= set(deck.pools) | {'medium'}, 'unknown axis')
    require(free or mode != 'auto', 'declare which cards to change')
    switching = ('medium' in free or mode != 'auto' or
                 any(k in MEDIA and k not in shot['cards'] for k in free))
    if switching:
        if mode == 'auto' and 'medium' not in free and not any(k in replaced for k in MEDIA):
            wanted = [k for k in MEDIA if k in free]
            mode = 'dual' if len(wanted) == 2 else wanted[0]
        free.update(MEDIA)
    else:
        mode = shot['channel']
    fixed = {k: c for k, c in shot['cards'].items() if k not in free}
    inherited = sorted(fixed)
    fixed.update(replaced)
    return draw(deck, seed=seed, origin=origin, mode=mode, fixed=fixed,
                subject=slip['subject']['text'], kind=slip['subject']['kind'], brief=slip['brief'], **fr.repeat(slip),
                composition=EXTRA in shot['cards'] or EXTRA in free,
                rhetoric=RHETORIC in shot['cards'] or RHETORIC in free,
                parent={'sha256': parent, 'number': number, 'inherited': inherited})


def verify_parent(deck, slip, original):
    parent = slip['parent']
    require(parent and parent['sha256'] == verify(deck, original), 'wrong parent receipt')
    source = getshot(original, parent['number'])['cards']
    require(slip.get('canvas')==original.get('canvas'), 'changed canvas')
    for field in ('subject', 'brief', 'ratio'):
        require(slip[field] == original[field], 'changed brief: ' + field)
    for axis in parent['inherited']:
        require(slip['fixed'][axis] == source.get(axis), 'changed inherited card: ' + axis)


def png_chunks(blob):
    require(blob.startswith(PNG), 'an original PNG is required; retain other formats with a JSON sidecar')
    offset = len(PNG)
    while offset < len(blob):
        n, tag = struct.unpack_from('>I4s', blob, offset)
        end = offset + 12 + n
        require(end <= len(blob), 'short PNG')
        payload = blob[offset+8:end-4]
        require(struct.unpack_from('>I', blob, end-4)[0] == zlib.crc32(tag + payload), 'bad PNG checksum')
        yield offset, end, tag, payload
        offset = end
        if tag == b'IEND':
            require(offset == len(blob) and n == 0, 'trailing PNG data')
            return
    raise ValueError('missing end of PNG')


def unpack(blob):
    records = [(a, b, p) for a, b, tag, p in png_chunks(blob)
               if tag == b'iTXt' and p.startswith(KEY)]
    require(len(records) == 1, 'expected one SHOTDIG record')
    start, end, data = records[0]
    record = json.loads(data[len(KEY):])
    return validate_record(record, blob[:start]+blob[end:])


def validate_record(record, original):
    require(record['schema'] == 'shotdig.art/1', 'unknown art format')
    require(record['source_sha256'] == digest(original), 'source image hash mismatch')
    require(record['receipt_sha256'] == digest(canonical(record['receipt'])), 'receipt hash mismatch')
    require(record['prompt_sha256'] == digest(record['prompt'].encode()), 'prompt hash mismatch')
    getshot(record['receipt'], record['number'])
    if 'record_sha256' in record:
        fields = {k: v for k, v in record.items() if k != 'record_sha256'}
        require(record['record_sha256'] == digest(canonical(fields)), 'metadata hash mismatch')
    return record


def envelope(deck, slip, number, direction, card, prompt, blob, references=()):
    sha = verify(deck, slip)
    getshot(slip, number)
    require(all(map(nonempty, (card, direction, prompt))), 'direction, card and exact prompt are required')
    record = {'schema': 'shotdig.art/1', 'source_sha256': digest(blob), 'number': number,
              'receipt_sha256': sha, 'receipt': slip, 'direction': direction,
              'card': card, 'prompt': prompt, 'prompt_sha256': digest(prompt.encode()),
              'reference_sha256': [digest(b) for b in references]}
    record['record_sha256'] = digest(canonical(record))
    return record


def pack(blob, record):
    chunks = list(png_chunks(blob))
    require(chunks[0][2] == b'IHDR' and any(t == b'IDAT' for _, _, t, _ in chunks), 'invalid PNG')
    require(not any(t == b'iTXt' and p.startswith(KEY) for _, _, t, p in chunks),
            'use the original file, not a packed copy')
    body = KEY + canonical(record)
    chunk = struct.pack('>I', len(body)) + b'iTXt' + body + struct.pack('>I', zlib.crc32(b'iTXt' + body))
    start = chunks[-1][0]
    result = blob[:start] + chunk + blob[start:]
    require(unpack(result) == record, 'packed metadata mismatch')
    return result


def main():
    cli = argparse.ArgumentParser(description='SHOTDIG · 镜签')
    subs = cli.add_subparsers(dest='cmd', required=True)
    subs.add_parser('check')
    catalog = subs.add_parser('list')
    catalog.add_argument('axis', choices=ALL_AXES)
    for cmd in ('draw', 'change', 'verify', 'ticket', 'replay', 'pack', 'read', 'frame'):
        p = subs.add_parser(cmd)
        if cmd != 'draw':
            p.add_argument('input', type=Path)
        if cmd in ('draw', 'change'):
            p.add_argument('--seed')
            p.add_argument('--mode', choices=MODES, default='auto')
            p.add_argument('--pin', action='append', default=[], metavar='ID')
            p.add_argument('--custom', nargs=3, action='append', default=[], metavar=('AXIS', 'NAME', 'CUE'))
            p.add_argument('--mood', metavar='WORD', help='a custom mood, passed on unchanged')
        if cmd == 'draw':
            p.add_argument('--count', type=int, default=1)
            p.add_argument('--kind',choices=KINDS,default='person')
            subject = p.add_mutually_exclusive_group()
            subject.add_argument('--subject', default='')
            subject.add_argument('--subject-file', type=Path)
            p.add_argument('--brief', default='')
            fr.options(p)
        if cmd == 'frame':
            p.add_argument('--image', type=Path)
            p.add_argument('--bounds', nargs=4, type=int, metavar=('L','T','R','B'))
        if cmd in ('change', 'pack', 'ticket', 'frame'):
            p.add_argument('--number', type=int, default=1)
        if cmd == 'change':
            p.add_argument('--axis', choices=(*ALL_AXES, 'medium'), action='append', default=[])
        if cmd == 'verify':
            p.add_argument('--against', type=Path)
        if cmd == 'read':
            p.add_argument('--image', type=Path, help='original image for a JSON sidecar')
        if cmd == 'pack':
            for name in ('image', 'direction', 'card', 'prompt'):
                p.add_argument('--' + name, type=Path, required=True)
            p.add_argument('--sidecar', action='store_true')
            p.add_argument('--reference', type=Path, action='append', default=[])
        if cmd != 'verify':
            p.add_argument('-o', '--out', type=Path, required=cmd == 'pack')
    args = cli.parse_args()
    if args.cmd == 'read':
        if args.image:
            emit(validate_record(load(args.input), args.image.read_bytes()), args.out)
        else:
            emit(unpack(args.input.read_bytes()), args.out)
        return
    deck = Deck(load(DECK))
    if args.cmd == 'check':
        emit({'sha256': deck.sha, 'version': deck.data['version'], 'total': len(deck.index),
              'pools': {k: len(p['cards']) for k, p in deck.pools.items()},
              'composition_sha256': COMPOSITION_DIGEST, 'default_ratio':fr.DEFAULT,
              'rhetoric_sha256':RHETORIC_DIGEST,'rhetoric_weights':deck.rhetoric['weights'],
              'rhetoric_tiers':list(map(len,deck.tiers))})
    elif args.cmd == 'list':
        emit(deck.pools[args.axis])
    elif args.cmd == 'ticket':
        emit(ticket(deck, load(args.input), args.number), args.out)
    elif args.cmd == 'replay':
        emit(replay(deck, load(args.input)), args.out)
    elif args.cmd in ('draw', 'change'):
        if args.mood is not None:
            args.custom.append(('mood', args.mood, ''))
        seed = args.seed if args.seed is not None else secrets.token_hex(16)
        origin = 'seed' if args.seed is not None else 'random'
        if args.cmd == 'draw':
            subject = read(args.subject_file) if args.subject_file else args.subject
            fixed=deck.locks(args.pin,args.custom)
            require(args.requested_composition is None or EXTRA not in fixed,'two choices on composition')
            fixed.update(deck.composition_lock(args.requested_composition))
            slip = draw(deck, seed=seed, count=args.count, origin=origin, mode=args.mode,
                        composition=True, fixed=fixed, subject=subject, kind=args.kind,
                        brief=args.brief, ratio=args.ratio, size=args.size)
        else:
            slip = change(deck, load(args.input), args.number, args.axis, seed, origin,
                          args.pin, args.mode, args.custom)
        verify(deck, slip)
        emit(slip, args.out)
    elif args.cmd == 'verify':
        slip = load(args.input)
        sha = verify(deck, slip)
        if args.against:
            verify_parent(deck, slip, load(args.against))
        emit({'receipt_sha256': sha, 'replayed': True, 'parent_verified': bool(args.against)})
    elif args.cmd == 'frame':
        slip=load(args.input)
        verify(deck,slip)
        shot=getshot(slip,args.number)
        require('canvas' in slip,'legacy receipt, keep original composition and dimensions')
        result=fr.compose(slip['canvas'],shot['cards'][EXTRA])
        result['continuity']=fr.continuity(result)
        require(not args.bounds or args.image,'--bounds needs --image')
        if args.image:
            raw=args.image.read_bytes()
            chunks=list(png_chunks(raw))
            require(chunks and chunks[0][2]==b'IHDR' and len(chunks[0][3])==13 and any(t==b'IDAT' for _,_,t,_ in chunks),
                    'invalid PNG header or missing image data')
            w,h=struct.unpack('>II',chunks[0][3][:8])
            require(w and h,'invalid image dimensions')
            measured=fr.measure(result,w,h,args.bounds)
            result.update(image_sha256=digest(raw),measurement=measured)
        emit(result,args.out)
        if args.image:
            require(measured['ratio_ok'] and measured['size_ok'] and measured['box_ok'] is not False,
                    'canvas or reported subject bounds differ from frame, keep the original and review')
    elif args.cmd == 'pack':
        raw = args.image.read_bytes()
        record = envelope(deck, load(args.input), args.number, read(args.direction),
                          read(args.card), args.prompt.read_bytes().decode('utf-8-sig'), raw,
                          references=(p.read_bytes() for p in args.reference))
        if args.sidecar:
            require(args.out.suffix.lower() == '.json', 'a sidecar needs a .json path')
            emit(record, args.out)
        else:
            require(args.out.suffix.lower() == '.png', 'a packed file needs a .png path')
            data = pack(raw, record)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open('xb') as f:
                f.write(data)
            require(unpack(args.out.read_bytes()) == record, 'roundtrip failed')
        emit({'source_sha256': digest(raw), 'output_sha256': digest(args.out.read_bytes()),
              'prompt_sha256': record['prompt_sha256']})


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError, struct.error) as exc:
        sys.exit(f'SHOTDIG: {exc}')
