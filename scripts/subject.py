"""An agent writes the evidence. This module checks structure, not truth or taste."""
from urllib.parse import urlsplit
from shotdig import require, nonempty, KINDS

def record(x, fields):
    require(isinstance(x, dict) and set(x)==set(fields), 'expected fields: '+', '.join(fields))

def lines(x, keys):
    require(all(nonempty(x[k]) for k in keys), 'write out '+', '.join(keys))

def check(s):
    record(s, ('brief','kind','must','research','sources','subjects','action','fresh'))
    lines(s, ('brief','must'))
    require(s['kind'] in KINDS, 'unknown subject kind')
    r=s['research']
    record(r, ('status','scope'))
    lines(r, ('scope',))
    require(r['status'] in ('web','partial','unavailable','private','user_only'), 'unknown evidence status')
    refs=s['sources']
    require(isinstance(refs,dict) and all(nonempty(k) for k in refs),'sources must be an object')
    web=set()
    for key,ref in refs.items():
        record(ref, ('type','title','url','observed'))
        lines(ref, ('type','title','observed'))
        require(isinstance(ref['url'],str),'source URL must be text')
        if ref['url']:
            u=urlsplit(ref['url'])
            require(u.scheme in ('http','https') and u.hostname and not u.username and not u.password,
                    'direct public source URL required')
            web.add(key)
        else:
            require(ref['type'] in ('user','inference'), 'only user material or explicit inference may omit URL')
    require(bool(web)==(r['status'] in ('web','partial')), 'research status disagrees with URL evidence')
    require(isinstance(s['subjects'],list) and s['subjects'],'name each subject in order')
    kinds=set()
    used=set()
    for subject in s['subjects']:
        record(subject, ('name','kind','anchors','convention','decision'))
        lines(subject, ('name','convention','decision'))
        require(subject['kind'] in ('object','person','scene'),'invalid individual kind')
        kinds.add(subject['kind'])
        require(isinstance(subject['anchors'],list) and subject['anchors'],'missing identity anchors')
        for a in subject['anchors']:
            record(a,('form','why','via'))
            lines(a,('form','why'))
            require(isinstance(a['via'],list) and a['via'] and all(k in refs for k in a['via']),
                    'identity anchor must point to known sources')
            used.update(a['via'])
    require(s['kind']=='mixed' and len(kinds)>1 or kinds=={s['kind']} or
            s['kind']=='scene' and kinds<={'object','scene'},'subject kinds disagree')
    if web:
        require(web & used, 'relate the research to a visible anchor')
    a=s['action']
    record(a,('origin','given','visible'))
    require(a['origin'] in ('user','director','mixed') and isinstance(a['given'],str) and
            nonempty(a['visible']),'describe the action or physical state')
    require((a['given']=='') if a['origin']=='director' else nonempty(a['given']),
            'separate user action from invention')
    record(s['fresh'],('change','consequence','recognition'))
    lines(s['fresh'],s['fresh'])
    return s

def designs(s,rows):
    require(isinstance(rows,list) and len(rows)==len(s['subjects']), 'one design per subject')
    for ref,row in zip(s['subjects'],rows):
        record(row,('name','structure','state'))
        lines(row,row)
        require(ref['name']==row['name'], 'preserve subject identity and order')
    return rows

def visible(s,rows):
    out=['动作或状态　'+s['action']['visible']]
    for item,row in zip(s['subjects'],rows):
        out.extend(['',row['name'],*[a['form'] for a in item['anchors']],row['structure'],row['state']])
    return out+[s['fresh']['consequence']]
