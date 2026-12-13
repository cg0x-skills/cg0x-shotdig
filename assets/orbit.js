'use strict';
const $=id=>document.getElementById(id),rad=Math.PI/180;
const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
const mul=(a,s)=>[a[0]*s,a[1]*s,a[2]*s], dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n)),wrap=a=>Math.abs(a)<=180?a:((a+180)%360+360)%360-180;
const fmt=(n,d=2)=>Number(n.toFixed(d)),coords=p=>p.map(n=>fmt(n,3)).join('  /  ');
const size=p=>Math.hypot(...p),world=$('world'),film=$('film');
let data,s,view,output,observer,inspect=false,drag=null,loading=0,remember=[],revision=0;
const names={face:'面部',head:'头部',chest:'胸廓',hips:'骨盆',indexTip:'指尖',indexBend:'指节',tabletop:'桌面',fruit:'苹果',stem:'果梗',seat:'椅面',hair:'头发',trunk:'躯干',nose:'鼻尖',coat:'外衣',beam:'横梁',neck:'颈部',pelvis:'骨盆',apple:'苹果',table:'桌板'};
for(const [k,v] of Object.entries({knee:'膝',ankle:'踝',hip:'髋',shoulder:'肩',elbow:'肘',wrist:'腕',knuckle:'指根',sole:'鞋底',toe:'鞋头',pad:'前掌',heel:'鞋跟',shoe:'鞋面',welt:'鞋沿',collar:'鞋口'})){
  names[k+'L']='左'+v;names[k+'R']='右'+v;
}
function label(k){return k===null?'自定点':data.labels?.[k]??names[k]??k}
function msg(text,error=false){
 $('message').textContent=text;$('message').classList.toggle('error',error);
}
function axes(a,e){
 const u=a*rad,t=e*rad, f=[-Math.sin(u)*Math.cos(t),-Math.sin(t),-Math.cos(u)*Math.cos(t)],r=[Math.cos(u),0,-Math.sin(u)];
 return {f,r,u:cross(r,f)};
}
function camera(){
 const ax=axes(s.azimuth,s.elevation),[l,t,r,b]=data.gate;
 return {...ax,eye:sub(s.point,mul(ax.f,s.radius)),cx:(l+r)/24,cy:(t+b)/24};
}
// Pixel-centre samples, reciprocal depth and two-sided Lambert shading match block.paint.
function even(n){return n%1===.5&&Math.floor(n)%2===0?Math.floor(n):Math.round(n)}
function raster(w,h,ax,scale,ortho=false){
 const rgba=new ImageData(w,h),buf=rgba.data,z=new Float64Array(w*h),ids=new Int32Array(w*h);
 z.fill(-Infinity);
 if(!ortho)new Uint32Array(buf.buffer).fill(0xffe7eff0);
 const ox=w*ax.cx,oy=h*ax.cy,near=data.near;
 const points=data.vertices.map(p=>{
   const q=sub(p,ax.eye);return [dot(q,ax.r),dot(q,ax.u),dot(q,ax.f)];
 });
 function proj(p){const k=ortho?scale:scale/p[2];return [ox+p[0]*k,oy-p[1]*k,ortho?-p[2]:1/p[2]]}
 const px=points.map(p=>ortho||p[2]>=near?proj(p):null);
 function tri(a,b,c,v,col,i){
   const dx=b[0]-a[0],dy=b[1]-a[1],ex=c[0]-a[0],ey=c[1]-a[1],det=dx*ey-dy*ex;
   if(Math.abs(det)<1e-8)return;
   const minx=Math.max(0,Math.floor(Math.min(a[0],b[0],c[0]))),maxx=Math.min(w,Math.ceil(Math.max(a[0],b[0],c[0])));
   if(minx>=maxx)return;
   const miny=Math.max(0,Math.floor(Math.min(a[1],b[1],c[1]))),maxy=Math.min(h,Math.ceil(Math.max(a[1],b[1],c[1])));
   const r=even(col[0]*v),g=even(col[1]*v),b0=even(col[2]*v);
   for(let j=miny;j<maxy;j++){
     const yy=j+.5-a[1];
     for(let x=minx;x<maxx;x++){
       const xx=x+.5-a[0],t=(xx*ey-yy*ex)/det,u=(dx*yy-dy*xx)/det;
       if(Math.min(t,u,1-t-u)<-1e-8)continue;
       const d=a[2]+(b[2]-a[2])*t+(c[2]-a[2])*u,p=j*w+x;
       if(d>z[p]+1e-10){
         z[p]=d;ids[p]=i+1;const off=p*4;buf[off]=r;buf[off+1]=g;buf[off+2]=b0;buf[off+3]=255;
       }
     }
   }
 }
 for(let i=0;i<data.faces.length;i++){
   const [,a,b,c,col,n]=data.faces[i],side=ortho?-dot(n,ax.f):dot(n,sub(ax.eye,data.vertices[a]));
   const v=.58+.42*Math.max(0,dot(n,data.light)*(side>=0?1:-1));
   if(px[a]&&px[b]&&px[c])tri(px[a],px[b],px[c],v,col,i);
   else if(px[a]||px[b]||px[c]){
     const poly=[];let prev=points[c],dp=prev[2]-near;
     for(const k of [a,b,c]){
       const cur=points[k],dc=cur[2]-near;
       if((dp<0)!=(dc<0))poly.push(proj(add(prev,mul(sub(cur,prev),dp/(dp-dc)))));
       if(dc>=0)poly.push(px[k]);
       prev=cur;dp=dc;
     }
     for(let j=2;j<poly.length;j++)tri(poly[0],poly[j-1],poly[j],v,col,i);
   }
 }
 return {rgba,ids,z,w,h,scale,ax};
}
const scratch=document.createElement('canvas');
function sand(){
 const {width:ww,height:hh}=world.getBoundingClientRect(),dpr=Math.min(1.6,devicePixelRatio);
 const w=world.width=Math.max(1,Math.round(ww*dpr)),h=world.height=Math.max(1,Math.round(hh*dpr));
 const g=world.getContext('2d'),ax=axes(observer[0],observer[1]),p=s.point;
 const R=s.radius,extent=Math.max(R,.11);
 // Include the locked set in the overview without changing the taking lens.
 const bounds=[-extent,-extent,extent,extent];
 for(const m of Object.values(data.marks)){
   const dist=sub(m,p),x=dot(dist,ax.r),y=-dot(dist,ax.u);
   bounds[0]=Math.min(bounds[0],x-.1);bounds[2]=Math.max(bounds[2],x+.1);
   bounds[1]=Math.min(bounds[1],y-.1);bounds[3]=Math.max(bounds[3],y+.1);
 }
 const k=Math.min(.81*w/(bounds[2]-bounds[0]),.79*h/(bounds[3]-bounds[1]));
 ax.eye=p;ax.cx=.5-(bounds[0]+bounds[2])*.5*k/w;ax.cy=.5-(bounds[1]+bounds[3])*.5*k/h;
 const project=q=>{const v=sub(q,p);return [w*ax.cx+k*dot(v,ax.r),h*ax.cy-k*dot(v,ax.u)]};
 function line(arr,style,width=1,dash=[]){
   g.beginPath();arr.forEach((q,i)=>{const xy=project(q);i?g.lineTo(...xy):g.moveTo(...xy)});
   g.strokeStyle=style;g.lineWidth=dpr*width;g.setLineDash(dash);g.stroke();g.setLineDash([]);
 }
 function ring(q,r,col,fill='transparent'){
   g.beginPath();g.arc(...project(q),r,0,Math.PI*2);g.fillStyle=fill;g.fill();g.strokeStyle=col;g.lineWidth=dpr*1.2;g.stroke();
 }
 const step=Math.max(.05,Math.pow(10,Math.floor(Math.log10(extent)))/2);
 const span=Math.min(20,Math.max(5,Math.ceil(Math.max(w,h)/(step*k))));
 for(let i=-span;i<=span;i++){
   const x=(i+Math.round(p[0]/step))*step,b=(i+Math.round(p[2]/step))*step,L=span*step;
   line([[x,0,p[2]-L],[x,0,p[2]+L]],'#a6babc32',.8,[2,3]);
   line([[p[0]-L,0,b],[p[0]+L,0,b]],'#a6babc32',.8,[2,3]);
 }
 ring(p,R*k,'#83d6cf7a','#5adbc40b');
 for(let i=0;i<6;i++){
   const a=i*Math.PI/6,mer=[];
   for(let t=0;t<=72;t++){
     const b=t*Math.PI/36;
     mer.push(add(p,mul([Math.sin(a)*Math.cos(b),Math.sin(b),Math.cos(a)*Math.cos(b)],R)));
   }
   line(mer,'#88dbcc26',.8);
 }
 for(let i=-2;i<=2;i++){
   const lat=i*Math.PI/6,par=[];
   for(let j=0;j<=72;j++){const u=j*Math.PI/36;par.push(add(p,mul([Math.cos(u)*Math.cos(lat),Math.sin(lat),Math.sin(u)*Math.cos(lat)],R)))}
   line(par,i?'#8eead13d':'#8eead182',i?.8:1.2);
 }
 scratch.width=w;scratch.height=h;
 scratch.getContext('2d').putImageData(raster(w,h,ax,k,true).rgba,0,0);
 g.drawImage(scratch,0,0);
 const amber='#ffc07a',mint='#8eebd2',e=view.eye;
 line([e,[e[0],0,e[2]]],'#ffc07a99',1,[4,4]);line([e,p],amber,1.5,[6,4]);
 const tan=Math.tan(rad*s.fov/2),d=R*Math.min(.26,.21/(tan*data.aspect)),corners=[];
 for(const [x,y] of [[0,0],[1,0],[1,1],[0,1]]){
    const v=add(view.f,add(mul(view.r,(x-view.cx)*2*tan*data.aspect),mul(view.u,(view.cy-y)*2*tan)));
    const q=add(e,mul(v,d));corners.push(q);line([e,q],'#ffc07ac2',1);
 }
 line([...corners,corners[0]],amber,1);
 g.fillStyle='#ffa55420';g.fill();
 ring(p,dpr*8,mint,'#133d3eaa');ring(p,dpr*2.5,mint,mint);
 ring(e,dpr*10,amber,'#2c261e');ring(e,dpr*5.5,amber,amber);
}
function screen(){
 const w=1008,h=Math.round(w/data.aspect);
 if(film.width!==w||film.height!==h){film.width=w;film.height=h}
 $('screen').style.setProperty('--cap',(39*w/h)+'svh');
 $('screen').style.maxWidth=Math.round(Math.max(336,innerHeight*.61)*w/h)+'px';
 output=raster(w,h,view,h/(2*Math.tan(rad*s.fov/2)));
 film.getContext('2d').putImageData(output.rgba,0,0);
 const idx=Math.round(view.cy*h-.5)*w+Math.round(view.cx*w-.5),id=output.ids[idx];
 const delta=s.radius-1/output.z[idx],obstruct=id&&delta>Math.max(.12,.15*s.radius);
 $('axis').style.color=obstruct?'var(--gold)':'';
 $('axis').textContent=obstruct?'对准'+label(s.anchor)+' · 提前 '+delta.toFixed(2)+' m 碰到'+label(data.faces[id-1][0]):id?'光轴先遇到 '+label(data.faces[id-1][0])+' · 轴深 '+(1/output.z[idx]).toFixed(3)+' m':'光轴没有碰到实体';
 $('angle').textContent=(view.eye[1]<0?'零平面下 · ':'')+(s.elevation===0?'平视':(s.elevation<0?'仰拍 ':'俯拍 ')+fmt(Math.abs(s.elevation),1)+'°');
 $('height').textContent='机高 '+view.eye[1].toFixed(3)+' m';
 $('place').textContent='相机 XYZ   '+coords(view.eye);
 $('eyeY').value=fmt(view.eye[1],4);
 for(const [i,id] of ['tx','ty','tz'].entries())$(id).value=fmt(s.point[i],5);
 $('reticle').style.left=view.cx*100+'%';$('reticle').style.top=view.cy*100+'%';
 const [l,t,r,b]=data.gate;
 Object.assign($('gate').style,{display:r-l===12&&b-t===12?'none':'block',left:l/12*100+'%',top:t/12*100+'%',width:(r-l)/12*100+'%',height:(b-t)/12*100+'%'});
}

const controls=[
 ['azimuth','方位角','°',-180,180,1,'正前 0° · 左侧 +90°'],
 ['elevation','机位高低','°',-90,90,1,'负值仰拍 · 正值俯拍'],
 ['radius','镜头距离','m',.03,1000,.01,'沿光轴前进或后退'],
 ['fov','垂直视场','°',4,150,1,'原地变焦，透视关系不变']
];
for(const [key,title,unit,min,max,step,help] of controls){
 const el=document.createElement('section');el.className='ctrl';
 el.innerHTML='<label>'+title+'<span class="num"><input id="'+key+'" type="number" min="'+min+'" max="'+max+'" step="'+step+'">'+unit+'</span></label><input id="'+key+'Range" type="range" aria-label="'+title+'滑杆"><small>'+help+'</small>';
 $('controls').appendChild(el);
 const slider=$(key+'Range'),dist=key==='radius';
 Object.assign(slider,dist?{min:-3507,max:6908,step:1}:{min,max,step});
 slider.oninput=()=>{s[key]=clamp(dist?fmt(Math.exp(+slider.value/1000),3):+slider.value,min,max);change()};
 $(key).onchange=()=>{if($(key).value!=='')s[key]=clamp(+$(key).value,min,max);change()};
}
function sync(){
 for(const [key] of controls){
   $(key).value=fmt(s[key],3);
   $(key+'Range').value=key==='radius'?Math.log(s[key])*1000:s[key];
 }
 $('anchor').value=s.anchor===null?'':s.anchor;
 for(const b of $('pins').children)b.classList.toggle('active',b.dataset.key===s.anchor);
 for(const b of document.querySelectorAll('[data-view]'))b.classList.toggle('active',b.dataset.view===[s.azimuth,s.elevation].join(','));
}
function render(){

 if(!data)return;
 view=camera();sync();screen();sand();
}
function change(){
 revision++;
 $('history').value='';
 msg('当前取景尚未锁定。保存前可以自由试镜。');
 render()
}
function reset(){
 const key=data.focus;
 s={schema:data.version,lock:data.lock,point:data.marks[key],anchor:key,azimuth:0,elevation:5,radius:2.35,fov:46};
 observer=[-40,19];
 const scale=Object.values(data.marks).reduce((v,m)=>Math.max(v,size(sub(m,s.point))),0);
 s.radius=clamp(fmt(scale>0?scale*2.05:1.2,3),.1,1000);
 if(data.demo&&key==='face'){s.radius=3.55;s.fov=53}
 if(data.demo&&key==='head'){s.radius=3.45;s.fov=54}
 if(data.demo&&key==='fruit'){s.radius=1.35;s.elevation=18}
 change();
}
function orient(eye,p,key){
 const v=sub(eye,p),r=size(v);
 if(!v.every(Number.isFinite)||r<.03||r>1000){sync();return msg('镜头与锚点的距离须在 0.03 至 1000 米之间。',true)}
 const a=Math.hypot(v[0],v[2])<1e-9?s.azimuth:Math.atan2(v[0],v[2])/rad;
 Object.assign(s,{anchor:key,point:p,radius:r,azimuth:a,elevation:Math.asin(clamp(v[1]/r,-1,1))/rad});
 change();
}
function selectPoint(k){if(k)orient(camera().eye,data.marks[k],k)}
function pick(ev){
 const r=film.getBoundingClientRect(),{w,h,scale,z,ax}=output,x=Math.floor((ev.clientX-r.left)*w/r.width),y=Math.floor((ev.clientY-r.top)*h/r.height),i=y*w+x;
 if(x<0||x>=w||y<0||y>=h||!output.ids[i])return msg('这里是空处。请点选模型表面，或输入空间坐标。',true);
 const dir=add(ax.f,add(mul(ax.r,(x+.5-w*ax.cx)/scale),mul(ax.u,(h*ax.cy-y-.5)/scale)));
 orient(ax.eye,add(ax.eye,mul(dir,1/z[i])),null);
}
function turn(dx,dy,survey){
 if(survey){
   observer=[wrap(observer[0]+dx),clamp(observer[1]+dy,-89,89)];sand();return;
 }
 s.azimuth=wrap(s.azimuth+dx);s.elevation=clamp(s.elevation+dy,-90,90);change();
}
for(const c of [world,film]){
 c.onpointerdown=e=>{
   if(!data||e.button!==0||drag)return;
   c.setPointerCapture(e.pointerId);
   drag={id:e.pointerId,x:e.clientX,y:e.clientY,moved:false,survey:c===world&&(inspect||e.shiftKey)};
 };
 c.onpointermove=e=>{
   if(!drag||e.pointerId!==drag.id)return;
   const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
   if(!drag.moved&&Math.hypot(dx,dy)<3)return;
   drag.moved=true;drag.x=e.clientX;drag.y=e.clientY;
   turn(dx*.55,-dy*.5,drag.survey);
 };
 c.onpointerup=e=>{
   if(drag&&e.pointerId===drag.id){
     if(!drag.moved&&c===film)pick(e);
     drag=null;
   }
 };
 c.onlostpointercapture=c.onpointercancel=()=>drag=null;
 c.onwheel=e=>{if(!s||e.ctrlKey)return;e.preventDefault();s.radius=clamp(s.radius*Math.exp(clamp(e.deltaY,-150,150)*.0015),.03,1000);change()};
 c.onkeydown=e=>{
   const d={ArrowLeft:[-2,0],ArrowRight:[2,0],ArrowDown:[0,-2],ArrowUp:[0,2]}[e.key];
   if(d){e.preventDefault();turn(...d,c===world&&(inspect||e.shiftKey))}
 };
}
$('orbitMode').onclick=$('inspectMode').onclick=e=>{
 inspect=e.target.id==='inspectMode';$('orbitMode').setAttribute('aria-pressed',!inspect);$('inspectMode').setAttribute('aria-pressed',inspect);
};
$('cross').onclick=()=>{$('cross').setAttribute('aria-pressed',!$('overlay').classList.toggle('off'))};
$('reset').onclick=reset;
$('target').onclick=()=>orient(camera().eye,['tx','ty','tz'].map(k=>$(k).valueAsNumber),null);
$('setY').onclick=()=>{const eye=camera().eye;eye[1]=$('eyeY').valueAsNumber;orient(eye,s.point,s.anchor)};
$('anchor').onchange=e=>selectPoint(e.target.value);
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>{
 [s.azimuth,s.elevation]=b.dataset.view.split(',').map(Number);change();
};
$('ground').onclick=()=>{
 const dy=s.point[1]-.03;
 if(dy<=0)return msg('锚点低于或等于 3 厘米，换一个较高的锚点才会仰拍。',true);
 if(dy>1000)return msg('锚点过高，超出可调整距离。',true);
 s.elevation=-78;s.radius=clamp(dy/Math.sin(78*rad),.03,1000);
 if(s.radius===.03||s.radius===1000){const t=dy/s.radius;s.elevation=-Math.asin(t)/rad}
 s.fov=76;change();
};
function down(blob,path){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=path;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
function exported(){down(new Blob([JSON.stringify(s,null,2)],{type:'application/json'}),'shotdig-'+data.lock.slice(0,10)+'-'+crypto.getRandomValues(new Uint32Array(1))[0].toString(16)+'.json')}
$('json').onclick=exported;
$('png').onclick=()=>{film.toBlob(b=>down(b,'shotdig-view-'+crypto.getRandomValues(new Uint32Array(1))[0].toString(16)+'.png'))};
function historyList(id=''){
 $('history').replaceChildren(new Option(remember.length?'调回已锁定机位（'+remember.length+'）':'尚无锁定记录',''));
 remember.forEach(x=>$('history').add(new Option(x.id+' · '+label(x.shot.anchor)+' · '+fmt(x.shot.radius)+' m',x.id)));
 $('history').value=id;
 $('history').disabled=!remember.length;
}
$('history').onchange=e=>{
 const x=remember.find(x=>x.id===e.target.value);
 if(x){s=structuredClone(x.shot);revision++;render();saved(x.id)}
};
function saved(id){
 msg('已锁定 '+id+'。可以告诉画师「用这个机位画」。 ');
 if(!embedded){
   const a=document.createElement('a');a.href='/guide/'+id;a.textContent='查看参考图';a.target='_blank';a.rel='noopener';$('message').appendChild(a);
 }
}
async function query(url,opt){
 const r=await fetch(url,opt),body=await r.json();
 if(!r.ok)throw Error(body.error||'无法读取场景');return body;
}
$('lock').onclick=async()=>{
 const id=data.key,shot=structuredClone(s),rev=revision;
 if(embedded){exported();msg('已导出当前机位，请将参数文件交给画师。');return}
 $('lock').disabled=true;$('lock').textContent='生成参考中';msg('正在按此刻的机位计算遮挡、景深顺序和参考图。');
 try{
   const result=await query('/lock',{method:'POST',headers:{'Content-Type':'application/json','X-Orbit':'1'},body:JSON.stringify({id,shot})});
   if(data.lock===shot.lock){remember.unshift({id:result.id,shot});historyList(rev===revision?result.id:'')}
   if(rev===revision)saved(result.id);else msg('已保存先前取景 '+result.id+'。当前新取景尚未锁定。');
 }catch(e){msg('保存失败。'+e.message,true)}
 finally{$('lock').disabled=false;$('lock').textContent='锁定机位'}
};
async function loadCase(){
 const ticket=++loading;
 const id=$('case').value,scene=embedded||await query('/scene/'+id);
 if(loading!==ticket)return;
 data=scene;data.key=id;remember=data.saved||[];historyList();
 $('acting').textContent=data.performance;
 $('ratio').textContent=Math.abs(data.aspect-21/9)<.0001?'21 : 9':fmt(data.aspect,3)+' : 1';
 $('anchor').replaceChildren();
 const free=new Option('自定点 · 点画面选择','');free.disabled=true;$('anchor').add(free);
 $('pins').replaceChildren();
 const keys=Object.keys(data.marks);
 const pinned=new Set([data.focus]);
 if(data.marks.chest)pinned.add('chest');
 if(data.marks.indexTip)pinned.add('indexTip');
 if(data.marks.toeL)pinned.add('toeL');
 if(data.marks.fruit)pinned.add('fruit');
 if(pinned.size<2)keys.slice(0,3).forEach(k=>pinned.add(k));
 for(const key of keys)$('anchor').add(new Option(label(key)+'   /   '+key,key));
 for(const key of pinned){
   const b=document.createElement('button');b.dataset.key=key;b.textContent=label(key);b.onclick=()=>selectPoint(key);$('pins').appendChild(b);
 }
 reset();render();msg(data.demo?'校准场景 · 只移动镜头，人物和物件保持原位。':'按本题简模取景。锁定后，画师可以读取参考图。');
}
async function start(){
 $('fold').onclick=()=>{
   const on=$('sphere').classList.toggle('hidden');
   $('fold').textContent=on?'展开':'收起';
   $('sphere').parentElement.classList.toggle('folded',on);
 };
 const list=embedded?[{title:embedded.title,id:'local'}]:await query('/cases');
 for(const opt of list)$('case').add(new Option((opt.demo?'示例 / ':'')+opt.title,opt.id));
 const requested=embedded?null:new URLSearchParams(location.search).get('case');
 if(requested&&!list.some(x=>x.id===requested))throw Error('没有这个场景，请检查链接。');
 if(requested)$('case').value=requested;
 $('case').disabled=!!embedded;
 $('case').onchange=()=>{history.replaceState({},'','?case='+$('case').value);loadCase().catch(e=>{if(data)$('case').value=data.key;msg(e.message,true)})};
 await loadCase();
 new ResizeObserver(()=>data&&sand()).observe($('sphere'));
 window.addEventListener('resize',()=>data&&render());
}
start().catch(e=>msg(e.message,true));
