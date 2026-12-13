"""Editable examples, in metres. Replace all design choices before commissioning art."""
def sample(template):
    room=template=='studio'
    figure=template!='still'
    obj=template!='figure'
    marks={}
    solids=[]
    hands={}
    planes={}
    segments={}
    def rod(name,a,b,r,c,end=None):
        solids.append(dict(shape='rod',id=name,a=a,b=b,r=r,end=end or r,color=c))
    def oval(name,at,radius,c,**kw):
        solids.append(dict(shape='oval',id=name,at=at,radius=radius,color=c,**kw))
    def box(name,at,radius,c):
        solids.append(dict(shape='box',id=name,at=at,radius=radius,color=c))
    if figure:
        marks.update(hips=[0,.908,-.046],chest=[.04,1.295,.047],head=[.06,1.589,.13],
            shoulderR=[-.153,1.36,.124],elbowR=[-.26,1.106,.167],wristR=[-.211,.898,.363],knuckleR=[-.214,.856,.458],
            indexBend=[-.188,.843,.5],indexTip=[-.187,.824,.54],
            shoulderL=[.208,1.398,-.042],elbowL=[.236,1.11,-.133],wristL=[.118,1.025,-.178],knuckleL=[.033,1.029,-.178],
            hipL=[.094,.904,-.046],hipR=[-.094,.904,-.046],kneeL=[.073,.485,.039],kneeR=[-.142,.499,.002],
            ankleL=[.063,.085,-.018],ankleR=[-.181,.085,-.097])
        oval('coat','chest',[.191,.224,.115],'#617296',axis=[.11,.98,.23],right=[1,.1,-.43])
        rod('trunk','hips','chest',.146,'#505E79',.127)
        oval('pelvis','hips',[.171,.135,.13],'#445070')
        rod('neck','chest','head',.057,'#E6C4AB')
        oval('head','head',[.103,.131,.111],'#E6C4AB',axis=[-.15,1,.21])
        oval('nose',[.056,1.564,.238],[.018,.016,.025],'#D9A888')
        for s,c in [('R','#F4A864'),('L','#58CABA')]:
            for a,b,r,t in [('shoulder','elbow',.056,.047),('elbow','wrist',.042,.027),('hip','knee',.083,.056),('knee','ankle',.057,.036)]:
                seg=a+s
                segments[seg]=[seg,b+s]
                rod('span-'+seg,seg,b+s,r,c if a in ('shoulder','elbow') else '#415676',t)
                oval('joint-'+seg,seg,[r,r,r],c if a in ('shoulder','elbow') else '#415676')
            x,y,z=marks['ankle'+s]
            oval('shoe'+s,[x,y-.029,z+.05],[.05,.056,.111],'#273441')
            hands[s]=dict(side=s,wrist='wrist'+s,knuckle='knuckle'+s,
                          palm=[0,-1,0] if s=='R' else [0,0,1],width=.081,color=c)
        hands['R']['fingers']={'index':['indexBend','indexTip']}
        segments['shoulders']=['shoulderR','shoulderL']
        segments['rightIndex']=['R.index','indexTip']
        segments['leftHand']=['wristL','knuckleL']
    if obj:
        marks.update(fruit=[-.18,.78,.54],stem=[-.16,.849,.54],tabletop=[.15,.74,.56],seat=[.73,.435,.46])
        oval('apple','fruit',[.046,.04,.043],'#B95447')
        rod('stem',[-.175,.814,.54],'stem',.005,'#613F2C')
        if not room:
            oval('leaf',[-.141,.842,.531],[.013,.03,.006],'#78A063',axis=[1,.35,-.1])
        box('table',[.035,.714,.57],[.443,.026,.302],'#AD815E')
        box('seat',[.73,.413,.46],[.191,.022,.197],'#5D9C93')
        box('chair-back',[.9,.745,.46],[.018,.124,.19],'#5D9C93')
        for i in (-1,1):
            for j in (-1,1):
                box('table-leg'+str(i)+'/'+str(j),[.035+i*.397,.344,.57+j*.257],[.021,.344,.021],'#795D52')
                box('chair-leg'+str(i)+'/'+str(j),[.73+i*.166,.2,.46+j*.168],[.016,.2,.016],'#346764')
            box('rail'+str(i),[.9,.627,.46+i*.162],[.013,.203,.013],'#346764')
        planes['table']={'point':'tabletop','normal':[0,1,0]}
        if room:
            box('sill',[-.92,.806,.092],[.115,.048,.59],'#9B989D')
            for i in (-1,1):
                box('jamb'+str(i),[-.94,1.29,.092+i*.555],[.041,.492,.031],'#B8B4AA')
            box('lintel',[-.94,1.81,.092],[.041,.032,.585],'#B8B4AA')
    aim=([0,.936,0] if not obj else ([.24,.5,.53] if not figure else [0,.928,.294]))
    h=2.12 if figure else 1.52
    cameras={}
    for key,off,up,desc in [
        ('front',[0,0,4],[0,1,0],'正面，先读轮廓与支撑'),
        ('left',[4,0,0],[0,1,0],'主体左侧，检查前后距离'),
        ('back',[0,0,-4],[0,1,0],'背面，复核被挡住的连接'),
        ('right',[-4,0,0],[0,1,0],'主体右侧，与另一面交叉确认'),
        ('top',[0,4,0],[0,0,-1],'垂直俯看，画面下方为主体前方'),
        ('bottom',[0,-4,0],[0,0,1],'垂直仰看，此例没有地面遮挡')]:
        cameras[key]=dict(eye=[a+b for a,b in zip(aim,off)],target=aim,up=up,height=(1.38 if template=="figure" and key in ("top","bottom") else h),note=desc)
    cameras['angle']=dict(eye=[2.55,2.17,3.45],target=aim,up=[0,1,0],fov=39 if room else (26 if figure else 23),note='侧前斜看，比较近远比例')
    return dict(marks=marks,hands=hands,solids=solids,planes=planes,segments=segments,cameras=cameras,
                light=[-.5,.82,.29],aspect=1.4)
