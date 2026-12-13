"""Issue blind draws in order, with one shared composition deck per batch. Python 3.10+."""
import argparse
import secrets
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import shotdig as sd
from shotdig import emit, load, require, nonempty, canonical
from develop import Studio, seal, PLAN

SCHEMA = 'shotdig.lot/3'
BATCH = 'shotdig.issue/3'
VERSIONS = {BATCH:SCHEMA}


def commission(deck, number, request):
    require(set(request)=={'ratio','size','requested_composition','batch'},'unexpected canvas request')
    batch=request['batch']
    require(isinstance(batch,str) and len(batch)==64 and bytes.fromhex(batch).hex()==batch,'bad composition seed')
    fixed=deck.composition_lock(request['requested_composition'])
    return dict(fixed=fixed,ratio=request['ratio'],size=request['size'],
                series=None if fixed else dict(seed=batch,number=number))


def issued_options(deck, lot):
    require(lot['schema']==SCHEMA,'unknown lot edition')
    return commission(deck,lot['number'],lot['request'])


def render_lot(studio, brief, seed, number, *, schema=SCHEMA, request=None):
    require(schema==SCHEMA, 'unknown lot edition')
    require(nonempty(brief) and type(number) is int and number > 0, 'invalid assignment')
    require(isinstance(seed, str) and len(seed)==64 and bytes.fromhex(seed).hex()==seed, 'expected 256-bit seed')
    deck=studio.deck
    cast=studio.cast(brief=brief, seed=seed, origin='random')
    if request is None:
        request=dict(ratio='',size=None,requested_composition=None,batch=seed)
    options=commission(deck,number,request)
    extra=dict(request=request,canvas=sd.fr.canvas(request['ratio'],request['size']),rhetoric_sha256=sd.RHETORIC_DIGEST)
    draw=sd.draw(deck,seed=seed,origin='random',brief=brief,**options,composition=True,rhetoric=True)
    return seal(dict(schema=schema, **extra, number=number, brief=brief, seed=seed, ratio=draw['ratio'],
                     deck_sha256=draw['deck_sha256'], forms_sha256=studio.book_sha, composition_sha256=draw['composition_sha256'],
                     form=cast['form'], slot=cast['slots'][0], shot=draw['shots'][0]))


def verify_lot(studio, lot):
    expected=render_lot(studio,lot['brief'],lot['seed'],lot['number'],schema=lot['schema'],request=lot.get('request'))
    require(canonical(expected)==canonical(lot),'lot does not replay')
    return expected['sha256']


def issue(studio, briefs, out, *, ratio='', size=None, requested_composition=None):
    require(briefs and all(nonempty(s) for s in briefs), 'supply the subjects in order')
    sd.fr.canvas(ratio,size)
    studio.deck.composition_lock(requested_composition)
    request=dict(ratio=ratio,size=size,requested_composition=requested_composition,batch=secrets.token_hex(32))
    out.mkdir(exist_ok=False,parents=True)
    # Write every assignment and every random seed before resolving ANY card.
    inputs=[dict(number=i,brief=s,seed=secrets.token_hex(32),request=request) for i,s in enumerate(briefs,1)]
    emit(seal(dict(schema=BATCH,inputs=inputs)),out/'issue.json')
    for row in inputs:
        emit(render_lot(studio,**row),out/('%03d.json'%row['number']))
    return verify_batch(studio,out)


def verify_batch(studio,folder):
    data=load(folder/'issue.json')
    rows=data['inputs']
    version=data['schema']
    require(version in VERSIONS, 'unknown issue edition')
    require(isinstance(rows,list) and rows and data==seal(dict(schema=version,inputs=rows)), 'bad issue record')
    ids=[]
    for i,row in enumerate(rows,1):
        require(row['number']==i,'subject order differs')
        fields={'number','brief','seed'}
        if version==BATCH:
            fields.add('request')
            require(row['request']==rows[0]['request'],'assignment differs from series')
        require(set(row)==fields, 'unexpected issue fields')
        expected=render_lot(studio,**row,schema=VERSIONS[version])
        lot=load(folder/('%03d.json'%i))
        require(canonical(lot)==canonical(expected),'changed lot number '+str(i))
        ids.append(lot['sha256'])
    return dict(issued=len(rows),issue_sha256=data['sha256'],lots=ids)


def match(studio,lot,plan=None,receipt=None,archive=None):
    key=verify_lot(studio,lot)
    if plan is not None:
        studio.verify(plan,PLAN)
        require(plan['characters']['cast']['input'].get('lot')==lot and plan.get('lot_sha256')==key,
                'wrong plan for issued lot')
    if archive is not None:
        require(plan is not None or receipt is not None,'compare archive with a plan or receipt')
        require(sd.unpack(archive.read_bytes())['receipt']==(receipt if receipt is not None else plan['receipt']),
                'image carries another receipt')
    if receipt is not None:
        sd.verify(studio.deck,receipt)
        require((plan is None or plan['receipt']==receipt) and receipt['seed']==lot['seed'] and
                receipt['mode']=='auto' and receipt['fixed']==issued_options(studio.deck,lot).get('fixed',{}) and
                receipt.get('canvas')==lot.get('canvas') and receipt.get('series')==issued_options(studio.deck,lot).get('series') and not receipt['parent'] and
                receipt['origin']=='random' and receipt['ratio']==lot['ratio'] and
                receipt['brief']==lot['brief'] and receipt['shots']==[lot['shot']], 'wrong receipt for issued lot')
    return dict(lot_sha256=key,replayed=True, plan_checked=plan is not None,
                receipt_checked=receipt is not None,archive_checked=archive is not None)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest='action',required=True)
    new=sub.add_parser('issue')
    new.add_argument('briefs',nargs='+')
    sd.fr.options(new)
    new.add_argument('-o','--out',type=Path,required=True)
    check=sub.add_parser('verify')
    check.add_argument('source',type=Path)
    for name in ('plan','receipt','archive'):
        check.add_argument('--'+name,type=Path)
    a=cli.parse_args()
    studio=Studio()
    if a.action=='issue':
        emit(issue(studio,a.briefs,a.out,ratio=a.ratio,size=a.size,requested_composition=a.requested_composition))
    elif a.source.is_dir():
        require(not (a.plan or a.receipt or a.archive),'specify a single numbered lot for matching')
        emit(verify_batch(studio,a.source))
    else:
        emit(match(studio,load(a.source),load(a.plan) if a.plan else None,
                   load(a.receipt) if a.receipt else None,a.archive))


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
        sys.exit(f'SHOTDIG: {exc}')
