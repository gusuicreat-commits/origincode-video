import * as T from 'three';
import {bindMotion} from './follow.js';
import {cut,bounds,edgeHints} from './visibility.js';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {ShaderPass} from 'three/addons/postprocessing/ShaderPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {loadPeople,people} from './人物.js';await loadPeople(['站','抬头','低头','靠','走','走二']);
const W=1350,H=760,V=(x,y,z)=>new T.Vector3(x,y,z),c01=x=>Math.max(0,Math.min(1,x)),io=x=>{x=c01(x);return x*x*x*(x*(6*x-15)+10)},out=x=>1-Math.pow(1-c01(x),4),mix=(a,b,k)=>a+(b-a)*k,rnd=(i,s=0)=>{const v=Math.sin(i*127.1+s*311.7+13.7)*43758.5453;return v-Math.floor(v)};
const R=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance'});R.setSize(W,H,false);R.toneMapping=T.ACESFilmicToneMapping;R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;
// Report the actual device backing the production scene (also checked before each batch).
const gl=R.getContext(), debug=gl.getExtension('WEBGL_debug_renderer_info');
window.stageGPU=gl.getParameter(debug ? debug.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
R.domElement.addEventListener('webglcontextlost',()=>{window.stageLost=true});
const env=new T.PMREMGenerator(R).fromScene(new RoomEnvironment(),.04).texture;
const cam=new T.PerspectiveCamera(35,W/H,.05,200),blank=new T.Scene();
const rt=new T.WebGLRenderTarget(W,H,{type:T.HalfFloatType,samples:2}),comp=new EffectComposer(R,rt),rp=new RenderPass(blank,cam),bloom=new UnrealBloomPass(new T.Vector2(W/2,H/2),.4,.45,1.1);
const grade=new ShaderPass({uniforms:{tDiffuse:{value:null},t:{value:0},ca:{value:0},flash:{value:0},fade:{value:1}},vertexShader:'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}',fragmentShader:`uniform sampler2D tDiffuse;uniform float t,ca,flash,fade;varying vec2 u;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+t*3.7)*43758.5453);}
void main(){vec2 d=u-.5;float q=dot(d,d);vec2 o=d*(.0025+ca)*q*4.;vec3 c=vec3(texture2D(tDiffuse,u+o).r,texture2D(tDiffuse,u).g,texture2D(tDiffuse,u-o).b);c*=1.-.75*q;c=mix(c,vec3(1.,.93,.86),flash);c+=(h(u*vec2(1620.,912.))-.5)*.028;gl_FragColor=vec4(c*fade,1.);}`});
comp.addPass(rp);comp.addPass(bloom);comp.addPass(new OutputPass());comp.addPass(grade);
const floorT=(()=>{const c=document.createElement('canvas');c.width=c.height=1024;const g=c.getContext('2d');g.fillStyle='#8a8a8a';g.fillRect(0,0,1024,1024);for(let i=0;i<2600;i++){const r=20+rnd(i,3)*120,x=rnd(i,1)*1024,y=rnd(i,2)*1024,q=g.createRadialGradient(x,y,0,x,y,r),v=rnd(i,4)>.5?255:0;q.addColorStop(0,`rgba(${v},${v},${v},.045)`);q.addColorStop(1,`rgba(${v},${v},${v},0)`);g.fillStyle=q;g.fillRect(x-r,y-r,r*2,r*2)}g.strokeStyle='#0005';g.lineWidth=2;for(let i=0;i<=1024;i+=256){g.strokeRect(i,-2,256,1028);g.strokeRect(-2,i,1028,256)}const x=new T.CanvasTexture(c);x.wrapS=x.wrapT=T.RepeatWrapping;x.repeat.set(9,9);x.anisotropy=16;return x})();
const M=(c,o={})=>new T.MeshStandardMaterial({color:c,roughness:.5,metalness:.05,...o});
const show=new T.Scene();show.background=new T.Color('#050306');show.fog=new T.FogExp2('#050306',.045);show.environment=env;show.environmentIntensity=.07;
const sf=new T.Mesh(new T.PlaneGeometry(60,60),new T.MeshStandardMaterial({color:'#25262b',map:floorT,roughnessMap:floorT,roughness:.5,metalness:.55}));sf.rotation.x=-Math.PI/2;sf.receiveShadow=true;show.add(sf);
const sk=new T.SpotLight('#ffe9d8',95,30,.55,.8,1.7);sk.position.set(4,8,5);sk.castShadow=true;sk.shadow.mapSize.set(2048,2048);sk.shadow.bias=-.0004;sk.shadow.radius=6;const sr=new T.SpotLight('#ff2030',55,30,.9,.9,1.7);sr.position.set(-7,3,-6);const sb=new T.SpotLight('#5b7cff',45,30,.9,.9,1.7);sb.position.set(7,3,-6);show.add(sk,sk.target,sr,sr.target,sb,sb.target,new T.HemisphereLight('#99a','#200',.25));for(const x of [-3.2,3.6]){const l=new T.Mesh(new T.BoxGeometry(.035,9,.035),new T.MeshBasicMaterial({color:new T.Color(3.4,.25,.2)}));l.position.set(x,4.5,-5);show.add(l)}
export const proj=(x,y,z)=>{const v=V(x,y,z).project(cam);return[(v.x+1)*540,(1-v.y)*304]};
const chrome=opts=>M('#252a32',{metalness:.6,roughness:.28,...opts});
const stageRoot=new T.Group(); show.add(stageRoot);
function panel(w,h,d,x,y,z,material,parent=stageRoot){
 const o=new T.Mesh(new RoundedBoxGeometry(w,h,d,3,Math.min(.04,w/3,h/3,d/3)),material);o.position.set(x,y,z);
 o.receiveShadow=o.castShadow=true;parent.add(o);return o;
}
const scr=new T.Scene();scr.background=new T.Color('#0b0306');scr.fog=new T.FogExp2('#0b0306',.05);scr.environment=env;scr.environmentIntensity=.28;
{const w=new T.Mesh(new T.PlaneGeometry(60,30),M('#4a0a12',{roughness:.9}));w.position.z=-5;const f=new T.Mesh(new T.PlaneGeometry(60,30),M('#160407',{roughness:.28,metalness:.6}));f.rotation.x=-Math.PI/2;f.position.y=-2.7;scr.add(w,f);
const a=new T.PointLight('#ff2030',85,24,2),b=new T.PointLight('#4b73ef',32,20,2);a.position.set(-3,0,-2.7);b.position.set(5,2,-3.5);scr.add(a,b)}
const display=new T.Group();scr.add(display);
const page=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({toneMapped:false,fog:false}));
const bezel=panel(1,1,.085,0,0,-.05,chrome({}),display);
display.add(page);
let tex=new T.Texture();tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=8;page.material.map=tex;
const timing=x=>.55*io(x)+.45*c01(x);
// Time is a pure function of the frame. Each render worker can start on any frame.
function sample(keys,t,curve='smooth'){
 if(!Array.isArray(keys[0]))return keys;
 const n=keys.length;
 if(t<=keys[0][0])return keys[0].slice(1);
 if(t>=keys[n-1][0])return keys[n-1].slice(1);
 let i=0;while(keys[i+1][0]<t)i++;
 const a=keys[i],b=keys[i+1],dt=b[0]-a[0],p=(t-a[0])/dt;
 const s=curve==='linear'?p:p*p*(3-2*p);
 function slope(k,j){
   if(k<=0||k>=n-1)return 0;
   const x=keys[k-1],y=keys[k],z=keys[k+1],u=(y[j]-x[j])/(y[0]-x[0]),v=(z[j]-y[j])/(z[0]-y[0]);
   return u*v>0?2*u*v/(u+v):0;
 }
 return a.slice(1).map((x,k)=>{
   const j=k+1;
   return x+(b[j]-x)*s+(curve==='smooth'?dt*p*(1-p)*((1-p)*slope(i,j)-p*slope(i+1,j)):0);
 });
}
const rad=Math.PI/180;
const palette={
 red:['#d0121e',{roughness:.32,metalness:.24}],ivory:['#e6e8ec',{roughness:.36,metalness:.13}],
 steel:['#88929f',{roughness:.31,metalness:.74}],dark:['#252a32',{roughness:.28,metalness:.6}],
 gold:['#cda768',{roughness:.34,metalness:.51}],
 signal:['#ec1520',{emissive:'#ff1420',emissiveIntensity:2.15}],
 light:['#efe5da',{emissive:'#fff4e0',emissiveIntensity:1.1}],
 blue:['#385495',{emissive:'#547dff',emissiveIntensity:1.4}]
};
function faceText(m,p){
 const [w,h,d]=p.size;
 const c=document.createElement('canvas');c.width=1024;c.height=Math.max(96,Math.min(1024,Math.round(1024*h/w)));
 const g=c.getContext('2d');
 g.fillStyle=['light','ivory','gold'].includes(p.mat||'ivory')?'#11161b':'#fff6ed';
 const fontSize=Math.floor(Math.min(.68*c.height,880/[...p.text].length));
 g.font='600 '+fontSize+'px '+(window.seriesFont||'"PingFang SC"');
 m.userData.ink={w:w*Math.min(905,g.measureText(p.text).width)/c.width,h:h*fontSize/c.height,z:d*.5+.002};
 g.textAlign='center';g.textBaseline='middle';g.fillText(p.text,512,c.height*.52,905);
 // Sample actual filled glyphs, not the gaps between characters.
 const {ink}=m.userData,pixels=g.getImageData(0,0,c.width,c.height).data;
 ink.dots=[];
 const cols=Math.min(22,Math.max(9,[...p.text].length*2)),low=Math.floor(c.height*.52-fontSize/2);
 const width=ink.w*c.width/w;
 for(let col=0;col<cols;col++)for(let row=0;row<3;row++){
   const x0=512+width*(col/cols-.5),y0=low+row*fontSize/3;
   let best=Infinity,xy;
   for(let y=Math.ceil(y0);y<y0+fontSize/3;y++)for(let x=Math.ceil(x0);x<x0+width/cols;x++){
      if(pixels[4*(y*c.width+x)+3]<90)continue;
      const score=(x-x0-width/cols/2)**2+(y-y0-fontSize/6)**2;
      if(score<best){best=score;xy=[w*(x/c.width-.5),h*(.5-y/c.height)]}
   }
   if(xy)ink.dots.push(xy);
 }
 const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace;map.anisotropy=8;
 const f=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map,transparent:true,depthWrite:false,toneMapped:false}));
 f.position.z=d*.5+.002;m.add(f);
}
function make(p){
 const s=p.shape,[a,b,c]=p.size||[],[color,options]=palette[p.mat||'ivory'];
 if(s==='group')return new T.Group();
 if(s==='person')return people(p.pose||'站',color);
 let geo;
 switch(s){
 case 'box':geo=new RoundedBoxGeometry(a,b,c,3,Math.min(.045,a/4,b/4,c/4));break;
 case 'cylinder':geo=new T.CylinderGeometry(a,b,c,48);break;
 case 'sphere':geo=new T.SphereGeometry(a,36,24);break;
 case 'torus':geo=new T.TorusGeometry(a,b,14,72);break;
 case 'tube':{
   const pts=p.points.map(x=>V(...x));
   const path=pts.length===2?new T.LineCurve3(...pts):new T.CatmullRomCurve3(pts,false,'centripetal');
   geo=new T.TubeGeometry(path,Math.max(48,Math.min(200,pts.length*9)),a,10,false);break;}
 case 'lathe':geo=new T.LatheGeometry(p.points.map(q=>new T.Vector2(...q)),64);break;
 case 'extrude':{
   const sh=new T.Shape(p.points.map(q=>new T.Vector2(...q)));
   sh.closePath();geo=new T.ExtrudeGeometry(sh,{depth:a,steps:1,bevelEnabled:false});geo.translate(0,0,-a/2);break;}
 case 'mesh':geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(p.points.flat(),3));geo.setIndex(p.faces.flat());geo.computeVertexNormals();break;
 default:throw Error('未知几何体 '+s);
 }
 const m=new T.Mesh(geo,M(color,{...options,side:['mesh','lathe'].includes(s)?T.DoubleSide:T.FrontSide}));
 m.castShadow=m.receiveShadow=true;
 if(p.text)faceText(m,p);
 return m;
}
const models=new WeakMap();
function build(shot){
 if(models.has(shot))return models.get(shot);
 const root=new T.Group(),ids=new Map(),parts=[];
 for(const p of shot.objects){
   const obj=make(p);if(p.id)ids.set(p.id,obj);
   obj.userData.part=parts.length;(p.parent?ids.get(p.parent):root).add(obj);parts.push([p,obj]);
 }
 models.set(shot,{root,parts,follow:bindMotion(parts,ids)});return models.get(shot);
}
function aim(x,y,z,fov){
 cam.fov=fov;cam.updateProjectionMatrix();cam.lookAt(x,y,z);cam.updateMatrixWorld();
}
function modelFrame(o,t,api,opening=false){
 const {root,parts,follow}=build(o);
 if(stageRoot.children[0]!==root){stageRoot.clear();stageRoot.add(root)}
 for(const [p,obj] of parts){
   obj.position.set(...sample(p.at||[0,0,0],t));
   obj.rotation.set(...sample(p.rot||[0,0,0],t).map(x=>x*rad));
   if(Array.isArray(p.scale))obj.scale.set(...sample(p.scale,t));else obj.scale.setScalar(p.scale??1);
   obj.visible=(!p.window||(t>=p.window[0]&&t<=p.window[1]))&&Math.min(...obj.scale.toArray())>.0001;
   if(p.draw){
     const n=obj.geometry.index.count,k=c01((t-p.draw[0])/(p.draw[1]-p.draw[0]));
     obj.geometry.setDrawRange(0,Math.floor(n*k/60)*60);
   }
 }
 follow(t);
 const [a,b,c,x,y,z,f]=sample(o.camera,t,o.curve);
 cam.position.set(a,b,c);aim(x,y,z,f);
 root.updateMatrixWorld(true);
 api.captions=[];
 const occupied=[];
 for(const [p,obj] of parts){
   if(!p.caption || api.captions.length>=4)continue;
   let visible=true;for(let q=obj;q;q=q.parent)if(!q.visible)visible=false;
   if(!visible)continue;
   const v=obj.getWorldPosition(V(0,0,0)).project(cam);
   if(v.z>1||v.z< -1||Math.abs(v.x)>.99||Math.abs(v.y)>.98)continue;
   const w=38*[...p.caption].length+34,px=540*(v.x+1),py=304*(1-v.y);
   const left=Math.max(20,Math.min(1060-w,px-w/2));
   const top=[py+45,py-99,py+104,py-158].find(y=>y>82&&y<(opening?392:540)&&occupied.every(b=>left>b[0]+b[2]+8||left+w+8<b[0]||Math.abs(y-b[1])>56));
   if(top!==undefined){occupied.push([left,top,w]);api.captions.push([left,top,w,p.caption,px,py]);}
 }
}
function screenFrame(o,t,image,api,measure=false){
 const aspect=image.naturalWidth/image.naturalHeight,w=aspect<1?2:6.4,h=w/aspect;
 page.scale.set(w,h,1);bezel.scale.set(w+.12,h+.12,1);
 if(!measure&&tex.image!==image){
   if(tex.image&&(tex.image.naturalWidth!==image.naturalWidth||tex.image.naturalHeight!==image.naturalHeight)){
     tex.dispose();tex=new T.Texture();tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=8;page.material.map=tex;
   }
   tex.image=image;tex.needsUpdate=true;
 }
 const [u,v,portion,yaw,pitch]=sample(o.camera,t,o.curve);
 const x=w*(u-.5),y=h*(.5-v),r=w*portion/(2*Math.tan(16.5*rad)*cam.aspect);
 const a=yaw*rad,b=pitch*rad;
 cam.position.set(x+r*Math.sin(a)*Math.cos(b),y+r*Math.sin(b),r*Math.cos(a)*Math.cos(b));
 aim(x,y,0,33);
 if(o.tap)api.point=proj((o.tap[0]-.5)*w,(.5-o.tap[1])*h,0);
}
export function render(g,o,image,u,d,index,last){
 const t=c01(u/d),k=timing(t),api={};
 sk.target.position.set(0,.85,0);sk.intensity=116;
 if(o.kind==='model')modelFrame(o,t,api,index===0);
 else if(o.kind==='screen')screenFrame(o,t,image,api);
 else throw Error('缺少建模或镜头数据，检查第 '+(index+1)+' 镜');
 rp.scene=o.kind==='model'?show:scr;
 bloom.strength=(o.kind==='model'?.55:.22)*.42;bloom.threshold=1.17;
 grade.uniforms.t.value=u%7;grade.uniforms.ca.value=.005*(1-k);grade.uniforms.flash.value=.22*Math.exp(-u*9);
 grade.uniforms.fade.value=last?c01((d-u)*5):1;
 comp.render();g.drawImage(R.domElement,0,0,1080,608);
 return api;
}


// Preview-only observations use the production meshes, animated parent transforms,
// actual perspective, and canvas font metrics. Never change the artist's framing.
const pixel=v=>{
 const p=v.clone().project(cam);
 return p.z>=-1&&p.z<=1?[540*(1+p.x),304*(1-p.y)]:null;
};
function obstruction(target,meshes,ray,masks,skip){
 const pt=pixel(target);
 if(!pt||pt[0]<0||pt[0]>1080||pt[1]<0||pt[1]>608)return '边缘';
 for(const [l,t,r,b,name] of masks)if(pt[0]>=l&&pt[0]<=r&&pt[1]>=t&&pt[1]<=b)return name;
 if(target.y<0)return '地面';
 const d=target.clone().sub(cam.position);
 ray.far=d.length()-.0004;ray.set(cam.position,d.normalize());
 for(const hit of ray.intersectObjects(meshes,false)){
   let o=hit.object;
   while(o&&o.userData.part===undefined)o=o.parent;
   if(o&&!skip.has(o.userData.part))return o.userData.part;
 }
 return null;
}
function coverage(points,meshes,ray,masks,skip){
 const hits=new Map();
 for(const target of points){
   const k=obstruction(target,meshes,ray,masks,skip);
   if(k!==null)hits.set(k,1+(hits.get(k)||0));
 }
 let dominant='',total=0,peak=0;
 for(const [k,n] of hits){
   if(n>peak){dominant=k;peak=n}
   total+=n;
 }
 return [Math.round(100*total/Math.max(1,points.length)),dominant];
}
function inkSample(obj,meshes,ray,masks){
 const {w,h,z,dots}=obj.userData.ink;
 const point=(x,y)=>V(x,y,z).applyMatrix4(obj.matrixWorld);
 if(V(0,0,1).transformDirection(obj.matrixWorld).dot(cam.position.clone().sub(point(0,0)))<=0)return [0,100,'背向'];
 const corners=[[-1,1],[1,1],[1,-1],[-1,-1]].map(([x,y])=>pixel(point(x*w/2,h*(y/2-.03))));
 if(!corners.every(Boolean))return [0,100,'出画'];
 const rect=bounds(corners),[side,loss]=cut(rect);
 const [blocked,by]=coverage(dots.map(([x,y])=>point(x,y)),meshes,ray,masks,new Set([obj.userData.part]));
 const height=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
 const size=Math.round(Math.min(height(corners[0],corners[3]),height(corners[1],corners[2])));
 return [side||blocked>38?0:size,Math.max(loss,blocked),loss>blocked?side:by,rect];
}
function targetFrame(obj,meshes,ray,masks,previous){
 const skip=new Set(),points=[],landmarks=[];
 obj.traverseVisible(o=>{
   if(o.userData.part!==undefined)skip.add(o.userData.part);
   if(!o.isMesh||o.material.transparent||o.geometry.drawRange.count===0)return;
   const geo=o.geometry,pos=geo.attributes.position,ix=geo.index;
   const n=Math.min(geo.drawRange.count,ix?ix.count:pos.count);
   if(!n)return;
   for(let i=0;i<32;i++){
     const j=Math.floor((n-1)*i/31);
     points.push(V(0,0,0).fromBufferAttribute(pos,ix?ix.getX(j):j).applyMatrix4(o.matrixWorld));
   }
   // Compare geometry across time in one camera, so a camera move alone cannot trigger movement.
   const box=geo.boundingBox,mid=box.getCenter(V(0,0,0));
   landmarks.push(mid.clone().applyMatrix4(o.matrixWorld));
   for(const axis of ['x','y','z']){
     const edge=mid.clone();edge[axis]=box.max[axis];
     landmarks.push(edge.applyMatrix4(o.matrixWorld));
   }
   if(n<(ix?ix.count:pos.count))landmarks.push(points[points.length-1]);
 });
 if(!points.length)return null;
 const projected=points.map(pixel).filter(Boolean);
 if(!projected.length)return null;
 const rect=bounds(projected),[side,loss]=cut(rect);
 const sub=points.filter((_,i)=>i%Math.ceil(points.length/17)===0);
 const [occ,by]=coverage(sub,meshes,ray,masks,skip);
 let motion=0;
 if(previous&&previous.length===landmarks.length){
   for(let i=0;i<landmarks.length;i++){
     const a=pixel(previous[i]),b=pixel(landmarks[i]);
     if(a&&b)motion=Math.max(motion,Math.hypot(b[0]-a[0],b[1]-a[1]));
   }
 }else if(previous)motion=100;
 return {landmarks,rect,info:[loss,side,occ,by,Math.round(Math.min(2000,motion)*10)/10,Math.round(Math.max(rect[2]-rect[0],rect[3]-rect[1]))]};
}
function tracked(o){
 const ids=new Map(o.objects.map((p,i)=>[p.id,i])),selected=new Set();
 for(const f of o.focus||[]){
   selected.add(ids.get(f.id));if(f.result)selected.add(ids.get(f.result));
 }
 // Unannotated old projects still get motion probes in addition to every text face.
 for(const [i,p] of o.objects.entries()){
   if(selected.size>=24)break;
   if(p.follow||p.draw||p.window||['at','rot','scale'].some(k=>Array.isArray(p[k]?.[0])))selected.add(i);
 }
 return {ids,selected};
}
export function inspect(o,last,opening=false,maskAt=()=>[],maps=new Map()){
 if(o.kind==='film')return null;
 const data=[],ray=new T.Raycaster(),frustum=new T.Frustum();
 const tracks=o.kind==='model'?tracked(o):null,previous=new Map();
 for(let j=0;j<=30;j++){
  const t=j/30,api={};
  if(o.kind==='screen'){
   screenFrame(o,t,{naturalWidth:o.screenAspect,naturalHeight:1},api,true);
   const w=page.scale.x,h=page.scale.y;
   const corners=[[0,h/2],[0,-h/2],[-w/2,0],[w/2,0]].map(([x,y])=>V(x,y,0).project(cam));
   const [,,portion,yaw,pitch]=sample(o.camera,t,o.curve);
   const gap=Math.max(0,304*(1-corners[0].y),304*(1+corners[1].y),
                       540*(1+corners[2].x),540*(1-corners[3].x));
   const project=([x,y,u,v])=>{
      const pts=[[x,y],[u,y],[x,v],[u,v]].map(([a,b])=>pixel(V(w*(a-.5),h*(.5-b),0)));
      return pts.every(Boolean)?bounds(pts):null;
   };
   const masks=maskAt(t,api);
   const focus=(o.focus||[]).map(({box:[x,y,w,h]})=>{
     const rect=project([x,y,x+w,y+h]);return rect?cut(rect,masks):['出画',100];
   });
   const edges=edgeHints(maps.get(-1)||maps.get(j)||[],project,masks);
   data.push({gap:portion<.99&&Math.abs(yaw)<8&&Math.abs(pitch)<8?Math.round(gap):0,focus,edges});
   continue;
  }
  modelFrame(o,t,api,opening);
  const {root,parts}=build(o),masks=maskAt(t,api);
  frustum.setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse));
  let visible=false,buried=0;
  const meshes=[],ink={},loss={},motion={},frames={},contacts={},live=new Set();
  root.traverseVisible(child=>{
   live.add(child);
   if(!child.isMesh||child.material.transparent||child.geometry.drawRange.count===0)return;
   if(!child.geometry.boundingBox)child.geometry.computeBoundingBox();
   const box=child.geometry.boundingBox.clone().applyMatrix4(child.matrixWorld);
   if(box.max.y<0){buried++;return}
   if(frustum.intersectsBox(box)){visible=true;meshes.push(child)}
  });
  for(const [i,[p,obj]] of parts.entries()){
   if(!live.has(obj))continue;
   if(p.text){
     const [size,pct,by,rect]=inkSample(obj,meshes,ray,masks);ink['t'+i]=size;
     if(pct){loss[i]=[pct,by];if(rect)frames['t'+i]=rect.map(Math.round)}
   }
   if(p.caption)ink['c'+i]=!last&&api.captions.some(a=>a[3]===p.caption)?34:0;
  }
  const rects=new Map();
  for(const i of tracks.selected){
    const obj=parts[i][1];
    const snap=live.has(obj)&&targetFrame(obj,meshes,ray,masks,previous.get(i));
    if(!snap){previous.delete(i);continue}
    previous.set(i,snap.landmarks);
    motion[i]=snap.info;rects.set(i,snap.rect);frames[i]=snap.rect.map(Math.round);
  }
  for(const [n,f] of (o.focus||[]).entries())if(f.touch){
    const a=rects.get(tracks.ids.get(f.id)),b=rects.get(tracks.ids.get(f.result));
    if(a&&b)contacts[n]=Math.round(Math.hypot(Math.max(0,a[0]-b[2],b[0]-a[2]),Math.max(0,a[1]-b[3],b[1]-a[3])));
  }
  data.push({visible,buried,ink,loss,motion,contacts,frames});
 }
 return data;
}
