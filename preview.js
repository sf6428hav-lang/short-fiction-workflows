import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {loadRainwalk} from './adapter.js';
const $=x=>document.querySelector(x);
const scene=new T.Scene(),cam=new T.PerspectiveCamera(32,1,.02,40),r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});
r.setPixelRatio(Math.min(window.devicePixelRatio,2)); r.outputColorSpace=T.SRGBColorSpace;
r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1.04;
$('#stage').appendChild(r.domElement);
const resize=()=>{cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix();r.setSize(innerWidth,innerHeight)};
window.addEventListener('resize',resize);resize();
function sun(x,y,z,color,i){let l=new T.DirectionalLight(color,i);l.position.set(x,y,z);scene.add(l);return l}
const key=sun(-4,5,4,0xffe2be,2.5), blue=sun(3,1,2,0xaedaff,1.14),rim=sun(1,3,-3,0xf5dbaa,3.21),hemi=new T.HemisphereLight(0xe7efff,0xbca0a0,1.15);scene.add(hemi);
let mode='Idle',yaw=-.28,pitch=.10,zoom=1,face=false,spin=false,stop=false,drag;
const cn=document.createElement('canvas');cn.width=cn.height=256;
const ctx=cn.getContext('2d'),g=ctx.createRadialGradient(128,128,1,128,128,128);g.addColorStop(0,'#000c');g.addColorStop(.48,'#0006');g.addColorStop(1,'#0000');ctx.fillStyle=g;ctx.fillRect(0,0,256,256);
const shadow=new T.Mesh(new T.PlaneGeometry(1.44,.98),new T.MeshBasicMaterial({transparent:true,map:new T.CanvasTexture(cn),depthWrite:false,opacity:.82}));shadow.rotation.x=-Math.PI/2;scene.add(shadow)
const orbit=new T.Mesh(new T.RingGeometry(.81,.814,120),new T.MeshBasicMaterial({transparent:true,opacity:.45,color:0xdac89a,side:2}));orbit.rotation.x=-Math.PI/2;scene.add(orbit);
let puppet=await loadRainwalk(T,GLTFLoader,Uint8Array.from(atob(document.getElementById('mesh').textContent),x=>x.charCodeAt(0)).buffer);
scene.add(puppet.root);
function select(q,btn){document.querySelectorAll(q).forEach(b=>b.setAttribute('aria-pressed',String(b===btn)))}
document.querySelectorAll('[data-clip]').forEach(b=>b.onclick=()=>{mode=b.dataset.clip;select('[data-clip]',b);stop=false;$('#pause').setAttribute('aria-pressed','false')})
function view(name){spin=false;$('#spin').setAttribute('aria-pressed','false');zoom=1;face=name==='face';pitch=face?.018:.10;yaw={front:0,side:1.57,back:Math.PI,face:-.14,three:-.55}[name]??-.28;select('[data-view]',document.querySelector('[data-view="'+name+'"]'))}
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>view(b.dataset.view));
$('#spin').onclick=()=>{spin=!spin;$('#spin').setAttribute('aria-pressed',spin);select('[data-view]',null)}
$('#pause').onclick=()=>{stop=!stop;$('#pause').setAttribute('aria-pressed',stop)}
$('#light').onclick=()=>{const night=document.body.classList.toggle('night');$('#light').setAttribute('aria-pressed',night);key.color.set(night?0xadc9ff:0xffe2be);key.intensity=night?1:2.5;blue.intensity=night?.48:1.14;rim.color.set(night?0xffac55:0xf5dbaa);hemi.intensity=night?.52:1.15}
const el=r.domElement;
el.onpointerdown=e=>{drag=[e.clientX,e.clientY];el.setPointerCapture(e.pointerId);spin=false;$('#spin').setAttribute('aria-pressed','false');select('[data-view]',null)}
el.onpointermove=e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*.009;pitch=T.MathUtils.clamp(pitch+(e.clientY-drag[1])*.004,-.28,1.2);drag=[e.clientX,e.clientY]}
el.onpointerup=el.onpointercancel=()=>drag=null;
el.onwheel=e=>{zoom=T.MathUtils.clamp(zoom+e.deltaY*.001,.56,1.46)};
window.onkeydown=e=>{if(e.code==='Space'&&e.target===document.body){e.preventDefault();$('#pause').click()}};
const opt=new URLSearchParams(location.search);
if(opt.has('view'))view(opt.get('view'));
if(opt.has('clip'))mode=opt.get('clip');
if(opt.has('clean'))document.body.classList.add('clean');
if(opt.has('time')){for(let k=0;k<12;k++)puppet.tick(.05,mode);puppet.actions[mode].time=+opt.get('time');puppet.tick(0,mode);stop=true}
let then=performance.now();
function frame(t){
 const d=Math.max(0,Math.min(.075,(t-then)/1000));then=t;
 if(!stop)puppet.tick(d,mode);
 if(spin)yaw+=d*.58;
 const dist=(face?2.08:4.75)*zoom*Math.max(1,(face?.87:.46)/cam.aspect)*(innerWidth<=760&&!face?1.085:1);
 const y=face?1.64:(innerWidth<=760?.88:.94);
 cam.position.set(0,y+dist*Math.sin(pitch),dist*Math.cos(pitch));cam.lookAt(0,y,0);
 puppet.root.rotation.y=yaw;r.render(scene,cam);
 document.body.dataset.ready=mode;requestAnimationFrame(frame);
}
if(opt.has('plate')){
 orbit.visible=false;puppet.root.visible=false;shadow.visible=false;
 const lens=new T.OrthographicCamera(-2.06,2.06,1.23,-1.23,.001,30);lens.position.set(0,1.46,6);lens.lookAt(0,.97,0);
 for (const [x,angle,clip,time] of [[-1.30,.28,'Idle',.11],[.04,1.34,'Running',.012],[1.30,Math.PI-.34,'Walking',.018]]){
  const figure=await loadRainwalk(T,GLTFLoader,Uint8Array.from(atob(document.getElementById('mesh').textContent),x=>x.charCodeAt(0)).buffer);
  figure.root.rotation.y=angle;figure.root.position.x=x;
  figure.play(clip,0);figure.actions[clip].time=time;figure.tick(0,clip);scene.add(figure.root);
  let sh=shadow.clone();sh.position.x=x;sh.visible=true;scene.add(sh)
 }
 r.render(scene,lens);document.body.dataset.ready='plate'
} else requestAnimationFrame(frame);

