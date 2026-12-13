"""Independent calibration sets. No demo pose is used for a commissioned subject."""
from scaffold import sample
from solids import add, mul

def step():
    s=sample('figure')
    m=s['marks']
    m.update(face=[.06,1.585,.241],kneeL=[.14,.663,.30],ankleL=[.141,.265,.418])
    items=s['solids']
    items[:]=[i for i in items if i['id'] not in ('shoeL','shoeR')]
    def shape(name,at,rad,color,kind='oval',**kw):
        items.append(dict(id=name,shape=kind,at=at,radius=rad,color=color,**kw))
    for side in [-1,1]:
        shape('eye'+str(side),[.06+side*.04,1.593,.232],[.009,.011,.006],'#263745')
        shape('ear'+str(side),[.06+side*.102,1.565,.125],[.018,.026,.015],'#D99571')
    shape('hair',[.064,1.652,.099],[.114,.091,.117],'#543F38')
    shape('fringe',[.027,1.662,.176],[.085,.037,.052],'#543F38',axis=[-.3,1,.1])
    shape('tie',[.097,1.609,-.018],[.048,.062,.06],'#BE5A32')
    shape('tail',[.11,1.521,-.043],[.052,.101,.066],'#543F38',axis=[-.19,1,.15])
    for l in ('L','R'):
        up=[0,.8,-.6] if l=='L' else [0,1,0]
        fore=[0,-up[2],up[1]]
        def offset(y,z):return add(m['ankle'+l],mul(up,y),mul(fore,z))
        m['toe'+l]=list(offset(-.034,.187))
        m['sole'+l]=list(offset(-.085,.122))
        for key,y,z,rx,ry,rz,col in [
            ('collar',.003,.003,.052,.061,.065,'#944833'),
            ('shoe',-.025,.055,.058,.052,.115,'#B64D2F'),
            ('toe',-.036,.129,.06,.036,.06,'#F79753'),
            ('welt',-.061,.066,.065,.014,.13,'#FFE1AF'),
            ('sole',-.074,.072,.064,.011,.126,'#463E42'),
            ('pad',-.078,.125,.059,.008,.067,'#D37D4C'),
            ('heel',-.078,.0,.052,.008,.049,'#80675B')]:
            shape(key+l,offset(y,z),[rx,ry,rz],col,axis=up,right=[1,0,0])
        s['planes']['sole'+l]=dict(point='sole'+l,normal=list(mul(up,-1)))
    for x in (-1,1):
        shape('column'+str(x),[x*1.25,1.29,-.82],[.088,1.29,.106],'#98A8AB','box')
        shape('rail'+str(x),[x*1.3,.71,-.74],[.036,.039,1.15],'#97ACB1','box')
        shape('post'+str(x),[x*1.3,.35,.37],[.036,.35,.039],'#738D93','box')
        m['beam'+str(x)]=[x*1.25,2.58,-.82]
    shape('beam',[0,2.58,-.82],[1.34,.065,.106],'#779297','box')
    for i in range(3):
        shape('stair'+str(i),[0,.077*(i+1),-.58-.31*i],[1.1,.077*(i+1),.155],'#A1A4AD','box')
    s['focus']='face'
    return s

def cases():
    for name,s,title,text in [
        ('walk',step(),'台阶 · 跨步中','她刚迈出左脚，右脚承重，右手往前指，左手背在身后。'),
        ('room',sample('studio'),'窗边 · 手与桌面','她俯身指向桌上的苹果。手、苹果、桌边、椅子与窗框各在原位。'),
        ('desk',sample('still'),'静物 · 桌椅与苹果','苹果留在桌面，桌椅与果梗的位置不变。')]:
        s['aspect']=21/9
        s.setdefault('focus','head' if name=='room' else 'fruit')
        yield name,s,title,text
