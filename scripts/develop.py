"""SHOTDIG · draw one form, fix the cast, then stage one still. Python 3.10+."""
from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import shotdig as sd
import ground as bg
import subject as research
from shotdig import canonical, digest, emit, load, nonempty, position, require

BOOK = sd.ROOT / 'assets' / 'forms.json'
BOOK_SHA = 'b50d28e52b992add5d53139ecd587b72ef2079d577096cd4a51c8ba96c8c3575'
CAST = 'shotdig.cast/1'
LOCK = 'shotdig.characters/1'
PLAN = 'shotdig.plan/1'
PROFILE = ('id', 'name', 'source', 'principle', 'body', 'palette', 'swatches', 'accent', 'avoid')
CAMERA = ('view', 'move', 'beat')
BRUSH = ('render', 'style')
PERSON = ('name', 'identity', 'portrait', 'gesture')


def sha(obj):
    return digest(canonical(obj))


def seal(data):
    return {**data, 'sha256': sha(data)}


def texts(data, fields):
    return all(nonempty(data[x]) for x in fields)


def validate_form(deck, f):
    require(set(f) == set(PROFILE) | {'variants', 'staging', 'finish', 'transfer'},
            'unexpected form fields')
    require(texts(f, ('id', 'name', 'principle', 'body', 'palette', 'accent', 'avoid', 'transfer')),
            'form needs visible art direction')
    src = f['source']
    require(set(src) == {'title', 'note', 'url'} and texts(src, ('title', 'note')) and
            isinstance(src['url'], str), 'source needs a title, observation and URL or empty string')
    require(len(f['swatches']) == 3 and all(c[0] == '#' and len(c) == 7 and len(bytes.fromhex(c[1:])) == 3
                                           for c in f['swatches']), 'three hex swatches required')
    require(isinstance(f['variants'], list) and len(f['variants']) >= 1 and
            all(set(v) == {'name', 'cut'} and texts(v, v) for v in f['variants']), 'empty variant')
    require(isinstance(f['staging'], list) and f['staging'] and set(f['finish']) == set(sd.MEDIA),
            'missing camera route or rendition')
    for route, axes in [(r, CAMERA) for r in f['staging']] + [
            (f['finish'][m], (*BRUSH, m)) for m in sd.MEDIA]:
        valid = set(route)=={'cards'}
        require(valid and
                isinstance(route['cards'], list) and tuple(deck.locks(route['cards'])) == axes,
                'incorrect card axes or order in ' + f['id'])
    return f


def stage_notes(cards):
    view=cards['view']
    return (view['name']+' · '+view['cue']+' 运镜取“'+cards['move']['name']+
            '”在此刻的痕迹。戏眼“'+cards['beat']['name']+'”只在原动作中找，不另排情节。')


def finish_notes(cards):
    media='、'.join(cards[k]['name'] for k in sd.MEDIA if k in cards)
    return ('造型与明暗用“'+cards['render']['name']+'”，笔势与节奏参考“'+
            cards['style']['name']+'”，用'+media+'表现材质。沿用本手构图。')


class Studio:
    def __init__(self):
        self.book_sha=BOOK_SHA
        self.deck=sd.Deck(load(sd.DECK))
        self.data=load(BOOK)
        require(sha(self.data) == self.book_sha and self.data['schema'] == 'shotdig.forms/1',
                'form library changed, use the matching edition')
        self.forms = {}
        for f in self.data['forms']:
            validate_form(self.deck, f)
            require(f['id'] not in self.forms, 'duplicate form ID')
            self.forms[f['id']] = f

    def stats(self):
        fs = list(self.forms.values())
        codes = {code for f in fs for part in f['staging'] + list(f['finish'].values())
                 for code in part['cards']}
        coverage = {a: sum(code.partition('.')[0] == a for code in codes)
                    for a in (*CAMERA, *BRUSH, *sd.MEDIA)}
        coverage['mood'] = len(self.deck.pools['mood']['cards'])
        return {'version': self.data['version'], 'sha256': self.book_sha, 'forms': len(fs),
                'variants': sum(len(f['variants']) for f in fs),
                'staging': sum(len(f['staging']) for f in fs),
                'finish': sum(len(f['finish']) for f in fs),
                'reachable_ids': coverage, 'free_draw_ids': len(self.deck.index), 'composition_count': len(self.deck.pools[sd.EXTRA]['cards']),
                'default_ratio':sd.fr.DEFAULT,
                'rhetoric_count': len(self.deck.rhetoric['cards']), 'rhetoric_weights':self.deck.rhetoric['weights']}

    def resolve(self, seed, form):
        if form is None:
            return list(self.forms.values())[position(seed, CAST, 0, len(self.forms))]
        if isinstance(form, str):
            require(form in self.forms, 'unknown form ID')
            return self.forms[form]
        require(isinstance(form, dict), 'expected ID or local form')
        require(form['id'] not in self.forms, 'local form needs a distinct ID')
        return validate_form(self.deck, form)

    def cast(self, *, brief, seed, roles=1, origin='seed', form=None, study=None, lot=None):
        extra = {}
        if study is not None:
            research.check(study)
            require(study['brief']==brief and len(study['subjects'])==roles, 'study brief or count differs')
            extra = {'study':study}
        if lot is not None:
            from lot import verify_lot
            verify_lot(self, lot)
            require(study is not None and roles == 1 and form is None and origin == 'random' and
                    seed == lot['seed'] and brief == lot['brief'], 'cast contradicts the issued lot')
            extra['lot'] = lot
        require(nonempty(brief), 'empty brief')
        require(nonempty(seed) and origin in ('seed', 'random'), 'invalid seed or origin')
        require(type(roles) is int and 1 <= roles <= 1000, 'roles must be 1 to 1000')
        f = self.resolve(seed, form)
        bag, slots = [], []
        for i in range(roles):
            if not bag:
                bag = list(f['variants'])
            cut = bag.pop(position(seed, CAST + '/' + f['id'], i, len(bag)))
            slots.append({'number': i + 1, **cut})
        chosen = 'random' if form is None else ('specified' if isinstance(form, str) else 'local')
        return seal({'schema': CAST, 'version': self.data['version'], 'forms_sha256': self.book_sha,
                     'input': dict(brief=brief, seed=seed, roles=roles, origin=origin, form=form, **extra),
                     'form_origin': chosen, 'form': {k: f[k] for k in PROFILE}, 'slots': slots})

    def extend(self, cast, roles):
        self.verify(cast, CAST)
        require(type(roles) is int and roles >= len(cast['slots']), 'can only extend the cast')
        return self.cast(**{**cast['input'], 'roles': roles})

    def lock(self, cast, people):
        self.verify(cast, CAST)
        s=cast['input'].get('study')
        if s is not None:
            return seal({'schema': LOCK, 'kind': s['kind'], 'cast':cast,
                         'subjects':research.designs(s,people)})
        require(isinstance(people, list) and len(people) == len(cast['slots']),
                'one character per slot required')
        require(all(isinstance(x, dict) and set(x) == set(PERSON) and texts(x, PERSON)
                    for x in people), 'each character needs name, identity, portrait and gesture')
        return seal({'schema': LOCK, 'kind': 'person', 'cast': cast, 'people': people})

    @staticmethod
    def subject(lock, palette=None, layout=None):
        cast = lock['cast']
        f = cast['form']
        color = '本次用色　' + palette if palette is not None else '用色参考　' + f['palette']
        rows = [f['name'], f['principle'], color, f['accent']]
        if layout is not None:
            rows.append('本次版面　' + layout)
        if 'subjects' in lock:
            return '\n'.join(rows+research.visible(cast['input']['study'],lock['subjects']))
        for slot, p in zip(cast['slots'], lock['people']):
            rows += ['', str(slot['number']) + ' · ' + p['name'] + ' · ' + slot['name'],
                     p['identity'], p['portrait'], p['gesture']]
        return '\n'.join(rows)

    def stage(self, lock, *, take=1, mode='auto', ratio='', pins=(), custom=(), palette=None, layout=None, ground=None, camera=None, composition=None, rhetoric=None,
              size=None, framing=None, requested_composition=None):
        self.verify(lock, LOCK)
        require(type(take) is int and take > 0, 'take must be a positive integer')
        require(mode in sd.MODES and isinstance(ratio, str), 'invalid mode or ratio')
        require(layout is None or requested_composition is None,'supply only one composition')
        art = {k: v for k, v in [('palette', palette), ('layout', layout)] if v is not None}
        require(all(map(nonempty, art.values())), 'empty palette or layout override')
        replay = dict(art)
        lot = lock['cast']['input'].get('lot')
        require(framing is None or framing is True, 'a framed plan is required')
        framing=True
        if layout is not None:
            requested_composition=layout
            replay.pop('layout')
            art.pop('layout')
        if requested_composition is not None:
            require(framing and lot is None, 'only set composition before issuance')
            replay['requested_composition']=requested_composition
        if framing:
            replay['framing']=True
        if composition is None:
            composition = framing or 'subjects' in lock
        require(type(composition) is bool, 'expected boolean composition')
        if rhetoric is None:
            rhetoric = ('rhetoric_sha256' in lot) if lot is not None else composition
        require(type(rhetoric) is bool, 'expected boolean rhetoric')
        if lot is not None:
            require(rhetoric == ('rhetoric_sha256' in lot), 'strict rhetoric differs from issue')
            require(composition and take==1 and mode=='auto' and not pins and not custom and
                    not layout and not palette and ratio in ('',lot['ratio']), 'strict lots do not allow overrides')
            require(size is None and framing==('canvas' in lot),'strict frame differs from issue')
            ratio = lot['ratio']
        elif framing:
            target=sd.fr.canvas(ratio,size)
            if size is not None:
                replay['size']=size
            else:
                ratio=target['ratio']
        else:
            require(size is None,'pixel targets require a new frame')
        if composition:
            replay['composition'] = True
        if rhetoric:
            replay['rhetoric'] = True
        if ground is not None:
            require(palette is None, 'use either a ground decision or a palette override')
            code = bg.verify(ground)
            palette = '背景色 ' + code + '。' + ground['study']['intent']['areas']
            art['palette'] = palette
            replay['ground'] = ground
        cast = lock['cast']
        seed = cast['input']['seed']
        f = self.resolve(seed, cast['input']['form'])
        deck = self.deck
        extra = deck.locks(pins, custom)
        if lot is not None:
            # Add the visible subject while retaining the issued draw and composition position.
            from lot import issued_options
            shot = sd.draw(self.deck, seed=lot['seed'], origin='random', subject=self.subject(lock, **art),
                           brief=lot['brief'], kind=lock['kind'], **issued_options(self.deck,lot), composition=True, rhetoric=rhetoric)
            selected = shot['shots'][0]
            require(selected==lot['shot'], 'issued cards changed')
            cards=selected['cards']
            frame=sd.fr.compose(shot['canvas'],cards[sd.EXTRA])
            if camera is not None:
                from block import check_link
                check_link(camera,cards['view'],lock['sha256'],frame)
                replay['camera']=camera
            return seal({'schema': PLAN, 'characters':lock, 'lot_sha256':lot['sha256'],
                         'input':dict(take=1,mode='auto',ratio=ratio,pins=[],custom=[],**replay),
                         'changed_axes':[], 'staging_number':None,
                         'frame':frame,
                         **({'rhetoric':cards[sd.RHETORIC]} if rhetoric else {}),
                         **({'palette': palette} if palette is not None else {}),
                         'staging':stage_notes(cards), 'finish':finish_notes(cards),
                         'transfer':None, 'receipt':shot})
        if requested_composition is not None:
            require(sd.EXTRA not in extra,'two choices on composition')
            extra.update(self.deck.composition_lock(requested_composition))
        if sd.EXTRA in extra:
            composition=True
            replay['composition']=True
        if sd.RHETORIC in extra:
            rhetoric=True
            replay['rhetoric']=True
        pinned = [m for m in sd.MEDIA if m in extra]
        routes = f['staging']
        # One change at a time. With two routes the second take changes only the staging,
        # the third only the rendition. A new cycle gets a new mood stream.
        cycle, offset = divmod(take - 1, len(routes))
        index = (position(seed, PLAN + '/staging', 0, len(routes)) + offset) % len(routes)
        channel = mode
        if channel == 'auto' and pinned:
            channel = 'dual' if len(pinned) == 2 else pinned[0]
        if channel == 'auto':
            cycle, flip = divmod(cycle, 2)
            channel = sd.MEDIA[(position(seed, PLAN + '/finish', 0, 2) + flip) % 2]
        require(channel == 'dual' or not pinned or pinned == [channel], 'pinned medium conflicts with mode')
        base = 'physical' if channel == 'dual' else channel
        route, finish = routes[index], f['finish'][base]
        ids = route['cards'] + finish['cards']
        if channel == 'dual':
            ids += [f['finish']['digital']['cards'][2]]
        original = deck.locks(ids)
        changed = [axis for axis in original if axis in extra and extra[axis] != original[axis]]
        shot = sd.draw(self.deck, seed=sha([PLAN, seed, cycle]), mode=channel, fixed={**original, **extra},
                       composition=composition, rhetoric=rhetoric, subject=self.subject(lock, **art), kind=lock['kind'], brief=cast['input']['brief'], ratio=ratio,
                       framing=framing, size=size)

        cards=shot['shots'][0]['cards']
        frame=sd.fr.compose(shot['canvas'],cards[sd.EXTRA])
        if camera is not None:
            from block import check_link
            check_link(camera,shot['shots'][0]['cards']['view'],lock['sha256'],frame)
            replay['camera']=camera

        def apply(axes, guidance):
            if lock['kind']!='person':
                cards=shot['shots'][0]['cards']
                if axes==CAMERA:
                    purpose='从实体的正反和接触处说明视点、遮挡与先后。'
                elif axes==sd.MEDIA:
                    purpose='指出实体作品经屏幕呈现后，哪处比例或明暗改变。'
                else:
                    purpose='用边缘、接缝、反光与材质体现画法，保留物体原有结构。'
                return purpose+'　'+' / '.join(cards[a]['name'] for a in axes)+'　'+f['principle']
            if any(a in changed for a in axes):
                return '本组有指定牌。用本手实际牌义按下列原则重写可见做法。' + f['principle']
            return guidance
        return seal({'schema': PLAN, 'characters': lock,
                     'input': {'take': take, 'mode': mode, 'ratio': ratio,
                               'pins': list(pins), 'custom': [list(x) for x in custom], **replay},
                     'changed_axes': changed, 'staging_number': index + 1,
                     'frame':frame,
                     **({'palette': palette} if palette is not None else {}),
                     **({'rhetoric':shot['shots'][0]['cards'][sd.RHETORIC]} if rhetoric else {}),
                     'staging': stage_notes(cards),
                     'finish': finish_notes(cards),
                     'transfer': apply(sd.MEDIA, f['transfer']) if channel == 'dual' else None,
                     'receipt': shot})

    def verify(self, obj, expected=None):
        schema = obj['schema']
        require(not expected or schema == expected, 'expected ' + str(expected))
        if schema == CAST:
            same = self.cast(**obj['input'])
        elif schema == LOCK:
            same = self.lock(obj['cast'], obj['subjects'] if 'subjects' in obj else obj['people'])
        elif schema == PLAN:
            same = self.stage(obj['characters'], **{'composition':False, 'rhetoric':False, 'framing':False, **obj['input']})
            sd.verify(self.deck, obj['receipt'])
        else:
            raise ValueError('unknown record type')
        require(canonical(same) == canonical(obj), 'record differs from replay')
        return obj['sha256']


def main():
    cli = argparse.ArgumentParser(description='SHOTDIG · 先定主体，后入镜')
    subs = cli.add_subparsers(dest='cmd', required=True)
    subs.add_parser('check')
    ls = subs.add_parser('list')
    ls.add_argument('id', nargs='?')
    draw = subs.add_parser('cast')
    b = draw.add_mutually_exclusive_group(required=True)
    b.add_argument('--study',type=Path,help='researched subject decisions including original brief')
    b.add_argument('--brief')
    b.add_argument('--brief-file', type=Path)
    d = draw.add_mutually_exclusive_group()
    d.add_argument('--form')
    d.add_argument('--form-file', type=Path)
    draw.add_argument('--seed')
    d.add_argument('--lot',type=Path,help='one previously issued strict lot, requires --study')
    draw.add_argument('--roles', type=int)
    extend = subs.add_parser('extend')
    extend.add_argument('input', type=Path)
    extend.add_argument('--roles', type=int, required=True)
    lock = subs.add_parser('lock')
    lock.add_argument('input', type=Path)
    which = lock.add_mutually_exclusive_group(required=True)
    which.add_argument('--people',type=Path)
    which.add_argument('--subjects',type=Path)
    stage = subs.add_parser('stage')
    stage.add_argument('input', type=Path)
    stage.add_argument('--take', type=int, default=1)
    sd.fr.options(stage)
    stage.add_argument('--layout', help=argparse.SUPPRESS)
    stage.add_argument('--mode', choices=sd.MODES, default='auto')
    stage.add_argument('--pin', action='append', default=[])
    stage.add_argument('--custom', nargs=3, action='append', default=[], metavar=('AXIS', 'NAME', 'CUE'))
    stage.add_argument('--mood')
    stage.add_argument('--camera',type=Path,help='camera link from block.py')
    stage.add_argument('--ground', type=Path, help='verified pre-render ground decision JSON')
    stage.add_argument('--palette', help='working palette or tonal translation, overriding the reference colors')
    receipt = subs.add_parser('receipt')
    receipt.add_argument('input', type=Path)
    verify = subs.add_parser('verify')
    verify.add_argument('input', type=Path)
    verify.add_argument('--against', type=Path, help='check the preceding cast or character lock')
    for p in (draw, extend, lock, stage, ls, receipt):
        p.add_argument('-o', '--out', type=Path)
    a = cli.parse_args()
    s = Studio()
    if a.cmd == 'check':
        return emit(s.stats())
    if a.cmd == 'list':
        if a.id is not None:
            return emit(s.forms[a.id], a.out)
        return emit([{'id': f['id'], 'name': f['name'], 'principle': f['principle']}
                     for f in s.forms.values()], a.out)
    if a.cmd == 'cast':
        study=research.check(load(a.study)) if a.study else None
        brief=study['brief'] if study else (sd.read(a.brief_file) if a.brief_file else a.brief)
        count=(len(study['subjects']) if study else 1) if a.roles is None else a.roles
        lot=load(a.lot) if a.lot else None
        if a.lot:
            require(lot is not None and study is not None and a.seed is None and a.roles is None,
                    'use --lot with --study only')
        result = s.cast(brief=brief,study=study,lot=lot,
                        form=load(a.form_file) if a.form_file else a.form, roles=count,
                        seed=lot['seed'] if lot is not None else (a.seed if a.seed is not None else secrets.token_hex(16)),
                        origin='seed' if a.seed is not None else 'random')
    elif a.cmd == 'extend':
        result = s.extend(load(a.input), a.roles)
    elif a.cmd == 'lock':
        cast=load(a.input)
        require(bool(a.subjects)==('study' in cast['input']), 'use --subjects with --study and --people with legacy cast')
        result = s.lock(cast, load(a.subjects or a.people))
    elif a.cmd == 'stage':
        if a.mood is not None:
            a.custom.append(('mood', a.mood, ''))
        result = s.stage(load(a.input), take=a.take, mode=a.mode, ratio=a.ratio, size=a.size, pins=a.pin,
                         composition=True, custom=a.custom, palette=a.palette, layout=a.layout, requested_composition=a.requested_composition,
                         ground=load(a.ground) if a.ground else None, camera=load(a.camera) if a.camera else None)
    elif a.cmd == 'receipt':
        plan = load(a.input)
        s.verify(plan, PLAN)
        return emit(plan['receipt'], a.out)
    else:
        data = load(a.input)
        code = s.verify(data)
        if a.against:
            previous = load(a.against)
            field = {LOCK: 'cast', PLAN: 'characters'}.get(data['schema'])
            require(field and canonical(previous) == canonical(data[field]), 'preceding record mismatch')
        return emit({'schema': data['schema'], 'sha256': code,
                     'replayed': True, 'previous_verified': bool(a.against)})
    s.verify(result)
    emit(result, a.out)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
        sys.exit(f'SHOTDIG: {exc}')
